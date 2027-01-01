#include "valtoryn_diff_drive/drive_daemon_client.hpp"

#include <arpa/inet.h>
#include <cerrno>
#include <charconv>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <netdb.h>
#include <stdexcept>

#include <sys/socket.h>
#include <sys/time.h>
#include <unistd.h>

#include <fcntl.h>
#include <poll.h>

#include "valtoryn_diff_drive/json_minimal.hpp"

namespace valtoryn_diff_drive
{

namespace
{

std::pair<std::string, int> parse_url(const std::string & url)
{
  std::string u = url;
  const std::string prefix = "tcp://";
  if (u.rfind(prefix, 0) == 0) u = u.substr(prefix.size());

  std::string host;
  size_t port_separator = std::string::npos;
  if (!u.empty() && u.front() == '[')
  {
    const size_t close = u.find(']');
    if (close == std::string::npos || close == 1 ||
      (close + 1 < u.size() && u[close + 1] != ':'))
    {
      throw std::runtime_error("invalid drive daemon address: " + url);
    }
    host = u.substr(1, close - 1);
    in6_addr ipv6{};
    if (host.find('\0') != std::string::npos || ::inet_pton(AF_INET6, host.c_str(), &ipv6) != 1)
    {
      throw std::runtime_error("invalid IPv6 drive daemon address: " + url);
    }
    if (close + 1 < u.size()) port_separator = close + 1;
  }
  else
  {
    port_separator = u.rfind(':');
    host = u.substr(0, port_separator);
    if (host.find(':') != std::string::npos)
    {
      throw std::runtime_error("IPv6 drive daemon addresses must use brackets: " + url);
    }
  }

  if (host.empty() || host.find_first_of("[]") != std::string::npos ||
    host.find('\0') != std::string::npos)
  {
    throw std::runtime_error("invalid drive daemon address: " + url);
  }
  if (port_separator == std::string::npos) return {host, 7700};

  unsigned int port = 0;
  const char * end = u.data() + u.size();
  const auto parsed = std::from_chars(u.data() + port_separator + 1, end, port);
  if (parsed.ec != std::errc{} || parsed.ptr != end ||
    port == 0 || port > 65535)
  {
    throw std::runtime_error("invalid drive daemon port in address: " + url);
  }
  return {host, static_cast<int>(port)};
}

void set_timeout(int fd, int timeout_ms)
{
  timeval tv{};
  tv.tv_sec = timeout_ms / 1000;
  tv.tv_usec = (timeout_ms % 1000) * 1000;
  setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
  setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &tv, sizeof(tv));
}

std::string escape_json_string(const std::string & input)
{
  std::string out;
  out.reserve(input.size());
  for (unsigned char c : input)
  {
    switch (c)
    {
      case '"': out += "\\\""; break;
      case '\\': out += "\\\\"; break;
      case '\b': out += "\\b"; break;
      case '\f': out += "\\f"; break;
      case '\n': out += "\\n"; break;
      case '\r': out += "\\r"; break;
      case '\t': out += "\\t"; break;
      default:
        if (c < 0x20)
        {
          char buf[8];
          std::snprintf(buf, sizeof(buf), "\\u%04x", c);
          out += buf;
        }
        else
        {
          out += static_cast<char>(c);
        }
    }
  }
  return out;
}

}  // namespace

DriveDaemonClient::~DriveDaemonClient()
{
  disconnect();
}

void DriveDaemonClient::connect(const std::string & url, int timeout_ms)
{
  disconnect();
  timeout_ms_ = timeout_ms;
  auto [host, port] = parse_url(url);

  addrinfo hints{};
  hints.ai_family = AF_UNSPEC;
  hints.ai_socktype = SOCK_STREAM;
  addrinfo * res = nullptr;
  std::string port_str = std::to_string(port);
  int gai = getaddrinfo(host.c_str(), port_str.c_str(), &hints, &res);
  if (gai != 0)
  {
    throw std::runtime_error(
      "drive daemon address lookup failed for " + url + ": " + gai_strerror(gai));
  }

  int fd = -1;
  // Keep all address attempts within one shared connection deadline.
  const auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(timeout_ms);
  for (addrinfo * ai = res; ai != nullptr; ai = ai->ai_next)
  {
    // Allow one immediate attempt even when the timeout is zero.
    if (ai != res && std::chrono::steady_clock::now() >= deadline)
    {
      break;
    }
    fd = ::socket(ai->ai_family, ai->ai_socktype, ai->ai_protocol);
    if (fd < 0) continue;

    const int flags = ::fcntl(fd, F_GETFL);
    if (flags == -1 || ::fcntl(fd, F_SETFL, flags | O_NONBLOCK) == -1)
    {
      ::close(fd);
      fd = -1;
      continue;
    }

    const int result = ::connect(fd, ai->ai_addr, ai->ai_addrlen);
    bool connected = result == 0;
    if (!connected && errno == EINPROGRESS)
    {
      pollfd pending{fd, POLLOUT, 0};

      int ready;
      int wait_ms;
      // Recompute the remaining budget after an interrupted poll.
      do
      {
        const auto remaining = deadline - std::chrono::steady_clock::now();
        const auto remaining_ms =
          std::chrono::duration_cast<std::chrono::milliseconds>(remaining).count();
        wait_ms = remaining_ms > 0 ? static_cast<int>(remaining_ms) : 0;
        ready = ::poll(&pending, 1, wait_ms);
      } while (ready == -1 && errno == EINTR && wait_ms > 0);

      if (ready > 0)
      {
        int socket_error = 0;
        socklen_t length = sizeof(socket_error);
        // A writable socket can also signal a failed connection.
        connected = ::getsockopt(fd, SOL_SOCKET, SO_ERROR, &socket_error, &length) == 0 &&
          socket_error == 0;
      }
    }

    // The existing socket timeouts apply to blocking request and reply I/O.
    if (connected && ::fcntl(fd, F_SETFL, flags) == 0) break;

    ::close(fd);
    fd = -1;
  }
  freeaddrinfo(res);
  if (fd < 0)
  {
    throw std::runtime_error("drive daemon connect failed for " + url);
  }
  set_timeout(fd, timeout_ms);
  fd_ = fd;
}

void DriveDaemonClient::disconnect() noexcept
{
  if (fd_ >= 0)
  {
    ::close(fd_);
    fd_ = -1;
  }
}

std::string DriveDaemonClient::exchange(const std::string & request_json)
{
  if (fd_ < 0) throw std::runtime_error("drive daemon not connected");

  std::string payload = request_json;
  if (payload.empty() || payload.back() != '\n') payload += '\n';

  size_t sent = 0;
  while (sent < payload.size())
  {
    ssize_t n = ::send(fd_, payload.data() + sent, payload.size() - sent, 0);
    if (n < 0 && errno == EINTR) continue;
    if (n <= 0) throw std::runtime_error("drive daemon send failed");
    sent += static_cast<size_t>(n);
  }

  std::string reply;
  char buf[4096];
  while (reply.find('\n') == std::string::npos)
  {
    ssize_t n = ::recv(fd_, buf, sizeof(buf), 0);
    if (n < 0 && errno == EINTR) continue;
    if (n <= 0) throw std::runtime_error("drive daemon recv failed/timeout");
    reply.append(buf, static_cast<size_t>(n));
    if (reply.size() > 1 << 20) throw std::runtime_error("drive daemon reply too large");
  }
  auto nl = reply.find('\n');
  return reply.substr(0, nl);
}

bool DriveDaemonClient::parse_feedback(
  const std::string & reply_json,
  const std::vector<std::string> & joint_names,
  std::vector<JointFeedback> & feedback) const
{
  json::Value root;
  try
  {
    root = json::parse(reply_json);
  }
  catch (const std::exception &)
  {
    return false;
  }
  if (root.find("type") == nullptr || root.find("type")->as_string() != "state")
  {
    return false;
  }
  const json::Value * drives = root.find("drives");
  if (drives == nullptr || !drives->is_object()) return false;

  const json::Value * control_fault = root.find("control_fault");
  const bool daemon_fault =
    control_fault != nullptr && !control_fault->is_null() &&
    (!control_fault->is_string() || !control_fault->as_string().empty());
  const json::Value * bus_state = root.find("bus_state");
  const bool bus_off =
    bus_state != nullptr && bus_state->is_string() && bus_state->as_string() == "bus_off";

  feedback.assign(joint_names.size(), JointFeedback{});
  for (size_t i = 0; i < joint_names.size(); ++i)
  {
    const json::Value * j = drives->find(joint_names[i]);
    if (j == nullptr || !j->is_object()) return false;
    const json::Value * pos = j->find("position");
    const json::Value * vel = j->find("velocity");
    const json::Value * state = j->find("state");
    const json::Value * fault = j->find("fault");
    if (pos == nullptr || !pos->as_number_strict(feedback[i].position)) return false;
    if (vel == nullptr || !vel->as_number_strict(feedback[i].velocity)) return false;
    if (state != nullptr && !state->is_string()) return false;
    feedback[i].state = state != nullptr ? state->as_string() : "";
    bool joint_fault = false;
    if (fault == nullptr || !fault->as_bool_strict(joint_fault)) return false;
    const json::Value * hb_ok = j->find("heartbeat_ok");
    const bool heartbeat_lost = hb_ok != nullptr && hb_ok->is_bool() && !hb_ok->as_bool();
    feedback[i].fault = joint_fault || daemon_fault || bus_off || heartbeat_lost;
    if (!std::isfinite(feedback[i].position) || !std::isfinite(feedback[i].velocity))
    {
      return false;
    }
  }
  return true;
}

bool DriveDaemonClient::enable()
{
  try
  {
    std::string reply = exchange("{\"type\":\"enable\"}");
    json::Value root = json::parse(reply);
    const json::Value * en = root.find("enabled");
    return en != nullptr && en->as_bool();
  }
  catch (const std::exception &)
  {
    return false;
  }
}

bool DriveDaemonClient::disable()
{
  try
  {
    std::string reply = exchange("{\"type\":\"disable\"}");
    json::Value root = json::parse(reply);
    const json::Value * type = root.find("type");
    if (type == nullptr || !type->is_string() || type->as_string() == "error")
    {
      return false;
    }
    return true;
  }
  catch (const std::exception &)
  {
    return false;
  }
}

bool DriveDaemonClient::command(
  const std::vector<std::string> & joint_names,
  const std::vector<double> & velocities_rad_s,
  std::vector<JointFeedback> & feedback)
{
  if (joint_names.size() != velocities_rad_s.size()) return false;
  // Build the command JSON manually (fixed schema, values are finite doubles).
  std::string req = "{\"type\":\"command\",\"commands\":{";
  bool first = true;
  char num[64];
  for (size_t i = 0; i < joint_names.size(); ++i)
  {
    double v = velocities_rad_s[i];
    if (!std::isfinite(v)) v = 0.0;
    if (!first) req += ',';
    first = false;
    req += '"' + escape_json_string(joint_names[i]) + "\":";
    std::snprintf(num, sizeof(num), "%.6f", v);
    req += num;
  }
  req += "}}";
  try
  {
    return parse_feedback(exchange(req), joint_names, feedback);
  }
  catch (const std::exception &)
  {
    return false;
  }
}

bool DriveDaemonClient::read_state(
  const std::vector<std::string> & joint_names,
  std::vector<JointFeedback> & feedback)
{
  try
  {
    return parse_feedback(exchange("{\"type\":\"state\"}"), joint_names, feedback);
  }
  catch (const std::exception &)
  {
    return false;
  }
}

}  // namespace valtoryn_diff_drive
