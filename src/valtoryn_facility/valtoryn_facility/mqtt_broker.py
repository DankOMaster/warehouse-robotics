#!/usr/bin/env python3
"""Minimal pure-stdlib MQTT 3.1.1 TCP broker for local VDA 5050 testing.

Supports CONNECT/CONNACK (including Will and optional username/password),
PUBLISH (QoS 0/1 with PUBACK and retained messages), SUBSCRIBE/SUBACK (with
``+`` and ``#`` topic wildcards and retained replay), UNSUBSCRIBE/UNSUBACK,
PINGREQ/PINGRESP, DISCONNECT, and Last-Will-and-Testament publication on
ungraceful socket drops.

Intended for local development, interactive demos and loopback integration
tests when an external broker such as Mosquitto is not running.
"""
from __future__ import annotations

import socket
import socketserver
import struct
import threading
from dataclasses import dataclass, field
from typing import Any


def _encode_remaining_length(length: int) -> bytes:
    out = bytearray()
    while True:
        byte = length % 128
        length //= 128
        if length > 0:
            byte |= 0x80
        out.append(byte)
        if length == 0:
            break
    return bytes(out)


def _decode_remaining_length(sock: socket.socket) -> int | None:
    multiplier = 1
    value = 0
    for _ in range(4):
        raw = sock.recv(1)
        if not raw:
            return None
        byte = raw[0]
        value += (byte & 127) * multiplier
        if (byte & 128) == 0:
            return value
        multiplier *= 128
    raise ValueError("malformed MQTT remaining length")


def _recv_exact(sock: socket.socket, count: int) -> bytes:
    buf = bytearray()
    while len(buf) < count:
        chunk = sock.recv(count - len(buf))
        if not chunk:
            raise EOFError("unexpected EOF on MQTT socket")
        buf.extend(chunk)
    return bytes(buf)


def _read_utf8(data: bytes, offset: int) -> tuple[str, int]:
    if offset + 2 > len(data):
        raise ValueError("truncated MQTT UTF-8 string")
    (size,) = struct.unpack("!H", data[offset : offset + 2])
    offset += 2
    if offset + size > len(data):
        raise ValueError("truncated MQTT UTF-8 payload")
    return data[offset : offset + size].decode("utf-8"), offset + size


def _encode_utf8(text: str) -> bytes:
    encoded = text.encode("utf-8")
    return struct.pack("!H", len(encoded)) + encoded


def topic_matches(topic_filter: str, topic: str) -> bool:
    """MQTT 3.1.1 section 4.7 wildcard matching (``+`` and ``#``)."""
    filter_parts = topic_filter.split("/")
    topic_parts = topic.split("/")
    for idx, fpart in enumerate(filter_parts):
        if fpart == "#":
            return idx == len(filter_parts) - 1
        if idx >= len(topic_parts):
            return False
        if fpart != "+" and fpart != topic_parts[idx]:
            return False
    return len(filter_parts) == len(topic_parts)


@dataclass(eq=False)
class _ClientSession:
    conn: socket.socket
    send_lock: threading.Lock = field(default_factory=threading.Lock)
    subscriptions: dict[str, int] = field(default_factory=dict)
    client_id: str = ""
    will: tuple[str, bytes, int, bool] | None = None
    clean_disconnect: bool = False
    next_packet_id: int = 1

    def send_packet(self, packet_type: int, flags: int, body: bytes) -> None:
        header = bytes([((packet_type & 0x0F) << 4) | (flags & 0x0F)])
        frame = header + _encode_remaining_length(len(body)) + body
        with self.send_lock:
            self.conn.sendall(frame)


class _BrokerTcpServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, server_address: tuple[str, int], broker: "LocalMqttBroker") -> None:
        self.broker = broker
        super().__init__(server_address, _MqttConnHandler)


class _MqttConnHandler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        broker: LocalMqttBroker = self.server.broker  # type: ignore[attr-defined]
        session = _ClientSession(conn=self.request)
        broker._register(session)
        try:
            while True:
                first = self.request.recv(1)
                if not first:
                    break
                pkt_type = (first[0] >> 4) & 0x0F
                flags = first[0] & 0x0F
                rem_len = _decode_remaining_length(self.request)
                if rem_len is None:
                    break
                body = _recv_exact(self.request, rem_len) if rem_len > 0 else b""
                if not self._dispatch(broker, session, pkt_type, flags, body):
                    break
        except (OSError, EOFError, ValueError):
            pass
        finally:
            broker._unregister(session)

    def _dispatch(
        self,
        broker: "LocalMqttBroker",
        session: _ClientSession,
        pkt_type: int,
        flags: int,
        body: bytes,
    ) -> bool:
        if pkt_type == 1:  # CONNECT
            proto, idx = _read_utf8(body, 0)
            if idx + 4 > len(body):
                return False
            _level = body[idx]
            conn_flags = body[idx + 1]
            idx += 4  # level + flags + keepalive(2)
            client_id, idx = _read_utf8(body, idx)
            session.client_id = client_id
            if conn_flags & 0x04:  # Will flag
                will_topic, idx = _read_utf8(body, idx)
                (wlen,) = struct.unpack("!H", body[idx : idx + 2])
                idx += 2
                will_payload = body[idx : idx + wlen]
                idx += wlen
                will_qos = (conn_flags >> 3) & 0x03
                will_retain = bool(conn_flags & 0x20)
                session.will = (will_topic, will_payload, will_qos, will_retain)
            session.send_packet(2, 0, b"\x00\x00")  # CONNACK accepted
            return True

        if pkt_type == 3:  # PUBLISH
            qos = (flags >> 1) & 0x03
            retain = bool(flags & 0x01)
            topic, idx = _read_utf8(body, 0)
            packet_id = None
            if qos > 0:
                (packet_id,) = struct.unpack("!H", body[idx : idx + 2])
                idx += 2
            payload = body[idx:]
            if qos == 1 and packet_id is not None:
                session.send_packet(4, 0, struct.pack("!H", packet_id))  # PUBACK
            broker.publish(topic, payload, qos=qos, retain=retain)
            return True

        if pkt_type == 8:  # SUBSCRIBE
            (packet_id,) = struct.unpack("!H", body[:2])
            idx = 2
            granted = bytearray()
            new_filters: list[tuple[str, int]] = []
            while idx < len(body):
                tfilter, idx = _read_utf8(body, idx)
                req_qos = min(1, body[idx])
                idx += 1
                new_filters.append((tfilter, req_qos))
                granted.append(req_qos)
            broker.subscribe(session, new_filters)
            session.send_packet(9, 0, struct.pack("!H", packet_id) + bytes(granted))
            broker.replay_retained(session, new_filters)
            return True

        if pkt_type == 10:  # UNSUBSCRIBE
            (packet_id,) = struct.unpack("!H", body[:2])
            idx = 2
            filters = []
            while idx < len(body):
                tfilter, idx = _read_utf8(body, idx)
                filters.append(tfilter)
            broker.unsubscribe(session, filters)
            session.send_packet(11, 0, struct.pack("!H", packet_id))
            return True

        if pkt_type == 12:  # PINGREQ
            session.send_packet(13, 0, b"")  # PINGRESP
            return True

        if pkt_type == 14:  # DISCONNECT
            session.clean_disconnect = True
            return False

        return True


class LocalMqttBroker:
    """Thread-safe local MQTT 3.1.1 broker over TCP loopback."""

    def __init__(self, host: str = "127.0.0.1", port: int = 0) -> None:
        self._server = _BrokerTcpServer((host, port), self)
        self._lock = threading.Lock()
        self._sessions: set[_ClientSession] = set()
        self._retained: dict[str, bytes] = {}
        self._thread: threading.Thread | None = None

    @property
    def address(self) -> tuple[str, int]:
        host, port = self._server.server_address[:2]
        return str(host), int(port)

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        with self._lock:
            sessions = list(self._sessions)
        for s in sessions:
            try:
                s.conn.close()
            except OSError:
                pass
        self._server.shutdown()
        self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=2.0)

    def _register(self, session: _ClientSession) -> None:
        with self._lock:
            self._sessions.add(session)

    def _unregister(self, session: _ClientSession) -> None:
        with self._lock:
            self._sessions.discard(session)
        if not session.clean_disconnect and session.will is not None:
            wtopic, wpayload, wqos, wretain = session.will
            self.publish(wtopic, wpayload, qos=wqos, retain=wretain)

    def subscribe(self, session: _ClientSession, filters: list[tuple[str, int]]) -> None:
        with self._lock:
            for tfilter, qos in filters:
                session.subscriptions[tfilter] = qos

    def unsubscribe(self, session: _ClientSession, filters: list[str]) -> None:
        with self._lock:
            for tfilter in filters:
                session.subscriptions.pop(tfilter, None)

    def replay_retained(
        self, session: _ClientSession, filters: list[tuple[str, int]]
    ) -> None:
        with self._lock:
            retained = list(self._retained.items())
        for topic, payload in retained:
            for tfilter, req_qos in filters:
                if topic_matches(tfilter, topic):
                    self._deliver(session, topic, payload, qos=req_qos, retain=True)
                    break

    def publish(
        self, topic: str, payload: bytes, qos: int = 0, retain: bool = False
    ) -> None:
        with self._lock:
            if retain:
                if payload:
                    self._retained[topic] = payload
                else:
                    self._retained.pop(topic, None)
            sessions = list(self._sessions)
        for session in sessions:
            matched_qos: int | None = None
            with self._lock:
                for tfilter, sub_qos in session.subscriptions.items():
                    if topic_matches(tfilter, topic):
                        matched_qos = min(qos, sub_qos)
                        break
            if matched_qos is not None:
                self._deliver(session, topic, payload, qos=matched_qos, retain=False)

    @staticmethod
    def _deliver(
        session: _ClientSession,
        topic: str,
        payload: bytes,
        qos: int = 0,
        retain: bool = False,
    ) -> None:
        body = bytearray(_encode_utf8(topic))
        if qos > 0:
            pid = session.next_packet_id
            session.next_packet_id = (pid % 65535) + 1
            body.extend(struct.pack("!H", pid))
        body.extend(payload)
        flags = ((qos & 0x03) << 1) | (1 if retain else 0)
        try:
            session.send_packet(3, flags, bytes(body))
        except OSError:
            pass

    def retained_snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {k: v.decode("utf-8", "replace") for k, v in self._retained.items()}
