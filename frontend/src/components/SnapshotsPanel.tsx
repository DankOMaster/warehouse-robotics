import { useCallback, useEffect, useState } from 'react';
import { Camera, CircleDot, Download, History, Pause, Play, RotateCcw, Square, Trash2 } from 'lucide-react';
import { api } from '../api';
import { useTwinStore } from '../store';
import type { ReplayFrame, ReplaySessionMeta, SnapshotMeta } from '../types';
import { dataMode } from '../format';

const REPLAY_SPEEDS = [0.5, 1, 2, 4];

export function SnapshotsPanel() {
  const replayMode = useTwinStore((s) => s.replayMode);
  const simEnabled = useTwinStore((s) => s.state?.sim?.enabled);
  const setReplay = useTwinStore((s) => s.setReplay);
  const showToast = useTwinStore((s) => s.showToast);

  const [name, setName] = useState('');
  const [snapshots, setSnapshots] = useState<SnapshotMeta[]>([]);
  const [frames, setFrames] = useState<ReplayFrame[]>([]);
  const [sessions, setSessions] = useState<ReplaySessionMeta[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [playbackSpeed, setPlaybackSpeed] = useState(1);
  const [cursor, setCursor] = useState(0);
  const [playing, setPlaying] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const [sn, fr, ses, sync] = await Promise.all([
        api.getSnapshots(),
        api.getReplayFrames(180),
        api.getPlatformSessions(),
        api.getPlatformSync(),
      ]);
      setSnapshots(sn.snapshots);
      setFrames(fr.frames);
      setSessions(ses.sessions);
      setActiveSessionId(sync.active_session_id);
      if (!replayMode && fr.frames.length > 0) setCursor(fr.frames.length - 1);
    } catch {
      /* ignore transient */
    }
  }, [replayMode]);

  useEffect(() => {
    refresh();
    const id = window.setInterval(refresh, 2500);
    return () => window.clearInterval(id);
  }, [refresh]);

  useEffect(() => {
    if (!playing || !replayMode || frames.length === 0) return;
    const intervalMs = Math.max(60, Math.round(300 / playbackSpeed));
    const id = window.setInterval(() => {
      setCursor((c) => {
        const next = c + 1;
        if (next >= frames.length) {
          setPlaying(false);
          return frames.length - 1;
        }
        setReplay(true, frames[next]);
        return next;
      });
    }, intervalMs);
    return () => window.clearInterval(id);
  }, [playing, replayMode, frames, playbackSpeed, setReplay]);

  const toggleRecording = async () => {
    try {
      if (activeSessionId) {
        await api.stopPlatformSession(activeSessionId);
        showToast('Stopped replay session recording');
      } else {
        const res = await api.startPlatformSession({ name: name.trim() || undefined });
        showToast(`Recording session ${res.session.session_id}`);
      }
      refresh();
    } catch (e) {
      showToast(`Error: ${e instanceof Error ? e.message : String(e)}`);
    }
  };

  const exportSession = async (sid: string) => {
    try {
      const data = await api.getPlatformSessionExport(sid);
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${sid}.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      showToast(`Export error: ${e instanceof Error ? e.message : String(e)}`);
    }
  };

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await api.saveSnapshot(name);
    setName('');
    showToast(`Saved snapshot '${res.snapshot.name}'`);
    refresh();
  };

  const restore = async (sid: string) => {
    setPlaying(false);
    setReplay(false, null);
    await api.restoreSnapshot(sid);
    showToast('Restored warehouse snapshot');
    refresh();
  };

  const scrub = (idx: number) => {
    setCursor(idx);
    if (frames[idx]) setReplay(true, frames[idx]);
  };

  return (
    <div className="space-y-3 text-xs">
      {/* Live vs Historical Replay */}
      <div className="rounded-lg border border-slate-800/90 bg-[#080d16] p-3">
        <div className="mb-2 flex items-center justify-between">
          <span className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-cyan-300">
            <History className="h-3.5 w-3.5" /> Historical Replay
          </span>
          <button
            type="button"
            onClick={() => {
              setPlaying(false);
              setReplay(false, null);
            }}
            className={`rounded px-2 py-0.5 font-mono text-[10px] ${
              replayMode ? 'bg-amber-500/20 text-amber-300' : 'bg-emerald-500/20 text-emerald-300'
            }`}
          >
            {replayMode ? `REPLAY → ${dataMode(simEnabled)}` : dataMode(simEnabled)}
          </button>
        </div>

        {replayMode && (
          <div className="mb-2 rounded border border-amber-500/40 bg-amber-500/10 px-2 py-1 font-mono text-[10px] font-semibold text-amber-300">
            REPLAY MODE — NOT LIVE TELEMETRY
          </div>
        )}

        {frames.length > 0 ? (
          <>
            <input
              type="range"
              min={0}
              max={Math.max(0, frames.length - 1)}
              value={Math.min(cursor, Math.max(0, frames.length - 1))}
              onChange={(e) => scrub(Number(e.target.value))}
              className="w-full accent-cyan-400"
            />
            <div className="mt-1.5 flex items-center justify-between gap-1 font-mono text-[10px] text-slate-400">
              <span>{frames[cursor] ? `t=${frames[cursor].sim_time}s` : '—'}</span>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={() => {
                    if (!replayMode && frames.length > 0) setReplay(true, frames[0]);
                    if (!replayMode) setCursor(0);
                    setPlaying((p) => !p);
                  }}
                  className="flex items-center gap-1 rounded bg-cyan-500/20 px-2 py-0.5 text-cyan-200"
                >
                  {playing ? <Pause className="h-3 w-3" /> : <Play className="h-3 w-3" />}
                  {playing ? 'Pause' : 'Play'}
                </button>
                {REPLAY_SPEEDS.map((sp) => (
                  <button
                    key={sp}
                    type="button"
                    onClick={() => setPlaybackSpeed(sp)}
                    className={`rounded px-1 py-0.5 text-[9px] ${
                      playbackSpeed === sp ? 'bg-amber-500/25 text-amber-200' : 'text-slate-500 hover:text-slate-200'
                    }`}
                  >
                    {sp}x
                  </button>
                ))}
              </div>
              <span>{frames.length}f</span>
            </div>
          </>
        ) : (
          <div className="text-[11px] text-slate-500">Recording frames as simulation runs…</div>
        )}

        <div className="mt-2.5 flex items-center justify-between border-t border-slate-800/80 pt-2">
          <button
            type="button"
            onClick={toggleRecording}
            className={`flex items-center gap-1 rounded border px-2 py-1 text-[10px] font-semibold ${
              activeSessionId
                ? 'border-rose-500/40 bg-rose-500/15 text-rose-300'
                : 'border-cyan-500/35 bg-cyan-500/15 text-cyan-200'
            }`}
          >
            {activeSessionId ? <Square className="h-3 w-3" /> : <CircleDot className="h-3 w-3" />}
            {activeSessionId ? 'Stop Recording' : 'Record Session'}
          </button>
          <span className="font-mono text-[10px] text-slate-500">{sessions.length} saved</span>
        </div>

        {sessions.length > 0 && (
          <div className="mt-2 max-h-28 space-y-1 overflow-y-auto pr-1">
            {sessions.slice(0, 6).map((ses) => (
              <div key={ses.session_id} className="flex items-center justify-between rounded border border-slate-800/70 bg-slate-900/40 px-2 py-1 text-[10px]">
                <div className="truncate pr-2">
                  <div className="truncate text-slate-200">{ses.name}</div>
                  <div className="font-mono text-[9px] text-slate-500">
                    {ses.status} · {ses.frame_count}f · {ses.recorded_origin}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => exportSession(ses.session_id)}
                  className="rounded p-1 text-slate-400 hover:text-cyan-300"
                  title="Export session JSON"
                >
                  <Download className="h-3 w-3" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Save Snapshot */}
      <form onSubmit={save} className="space-y-2 rounded-lg border border-slate-800/90 bg-[#080d16] p-3">
        <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-300">
          <Camera className="h-3.5 w-3.5 text-cyan-400" /> Save Simulation Snapshot
        </div>
        <div className="flex gap-1.5">
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Peak Shift Checkpoint"
            className="flex-1 rounded border border-slate-700 bg-slate-900 px-2 py-1 text-xs"
          />
          <button type="submit" className="rounded bg-cyan-500/25 px-3 py-1 font-semibold text-cyan-200 hover:bg-cyan-500/35">
            Save
          </button>
        </div>
      </form>

      {/* Saved Snapshots */}
      <div className="scrollbar-thin max-h-[340px] space-y-1.5 overflow-y-auto pr-1">
        {snapshots.map((s) => (
          <div key={s.snapshot_id} className="rounded-lg border border-slate-800/90 bg-[#080d16] p-2.5">
            <div className="flex items-center justify-between gap-2">
              <div>
                <div className="font-semibold text-slate-100">{s.name}</div>
                <div className="font-mono text-[10px] text-slate-400">
                  t={s.sim_time}s · {s.robot_count} AMRs · {s.order_count} orders · {s.algorithm}
                </div>
              </div>
              <div className="flex gap-1">
                <button
                  type="button"
                  onClick={() => restore(s.snapshot_id)}
                  className="flex items-center gap-1 rounded border border-emerald-500/40 bg-emerald-500/15 px-2 py-1 text-[10px] text-emerald-300 hover:bg-emerald-500/25"
                >
                  <RotateCcw className="h-3 w-3" /> Restore
                </button>
                <button
                  type="button"
                  onClick={() => api.deleteSnapshot(s.snapshot_id).then(refresh)}
                  className="rounded p-1 text-slate-500 hover:text-rose-400"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          </div>
        ))}
        {snapshots.length === 0 && (
          <div className="rounded border border-dashed border-slate-800 p-4 text-center text-[11px] text-slate-500">
            No snapshots saved yet. Capture a checkpoint to test restoration.
          </div>
        )}
      </div>
    </div>
  );
}
