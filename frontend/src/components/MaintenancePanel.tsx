import { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, Wrench } from 'lucide-react';
import { api } from '../api';
import { useTwinStore } from '../store';
import type { MaintenanceSnapshot } from '../types';

export function MaintenancePanel() {
  const showToast = useTwinStore((s) => s.showToast);
  const [data, setData] = useState<MaintenanceSnapshot | null>(null);
  const [faultKind, setFaultKind] = useState('motor_overtemp');

  const refresh = useCallback(async () => {
    try {
      setData(await api.getMaintenance());
    } catch {
      /* ignore transient */
    }
  }, []);

  useEffect(() => {
    refresh();
    const id = window.setInterval(refresh, 2500);
    return () => window.clearInterval(id);
  }, [refresh]);

  const handleFault = async (robotId: string) => {
    try {
      await api.simulateFault(robotId, faultKind);
      showToast(`Injected ${faultKind} on ${robotId}`);
      refresh();
    } catch (err) {
      showToast(`Error: ${err instanceof Error ? err.message : String(err)}`);
      refresh();
    }
  };

  const handleStart = async (robotId: string) => {
    try {
      await api.startMaintenance(robotId);
      showToast(`${robotId} in maintenance`);
      refresh();
    } catch (err) {
      showToast(`Error: ${err instanceof Error ? err.message : String(err)}`);
      refresh();
    }
  };

  const handleComplete = async (robotId: string) => {
    try {
      await api.completeMaintenance(robotId);
      showToast(`${robotId} restored`);
      refresh();
    } catch (err) {
      showToast(`Error: ${err instanceof Error ? err.message : String(err)}`);
      refresh();
    }
  };

  if (!data) return <div className="p-3 text-xs text-slate-400">Loading health telemetry…</div>;

  const badge = (st: string) =>
    st === 'HEALTHY'
      ? 'bg-emerald-500/20 text-emerald-300'
      : st === 'MONITOR'
        ? 'bg-amber-500/20 text-amber-300'
        : st === 'IN_MAINTENANCE'
          ? 'bg-blue-500/20 text-blue-300'
          : 'bg-rose-500/20 text-rose-300';

  return (
    <div className="space-y-3 text-xs">
      <div className="rounded border border-amber-500/30 bg-amber-500/5 px-2.5 py-1.5 text-[10px] text-amber-200/90">
        {data.disclaimer}
      </div>

      <div className="grid grid-cols-3 gap-1.5 font-mono text-center">
        <div className="rounded border border-slate-800 bg-[#080d16] p-2">
          <div className="text-[9px] text-slate-400">AVG HEALTH</div>
          <div className="text-sm font-bold text-emerald-300">{data.summary.avg_health_score}%</div>
        </div>
        <div className="rounded border border-slate-800 bg-[#080d16] p-2">
          <div className="text-[9px] text-slate-400">SERVICE DUE</div>
          <div className="text-sm font-bold text-rose-300">{data.summary.service_due_count}</div>
        </div>
        <div className="rounded border border-slate-800 bg-[#080d16] p-2">
          <div className="text-[9px] text-slate-400">DOWNTIME</div>
          <div className="text-sm font-bold text-amber-300">{data.summary.total_downtime_s}s</div>
        </div>
      </div>

      <div className="flex items-center gap-1.5">
        <span className="text-[10px] text-slate-400">Simulate Fault:</span>
        <select
          value={faultKind}
          onChange={(e) => setFaultKind(e.target.value)}
          className="flex-1 rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[10px]"
        >
          <option value="motor_overtemp">motor_overtemp</option>
          <option value="battery_cell_drift">battery_cell_drift</option>
          <option value="lidar_degradation">lidar_degradation</option>
          <option value="wheel_slip">wheel_slip</option>
        </select>
      </div>

      <div className="scrollbar-thin max-h-[300px] space-y-1.5 overflow-y-auto pr-1">
        {data.profiles.map((p) => (
          <div key={p.robot_id} className="rounded-lg border border-slate-800/90 bg-[#080d16] p-2.5">
            <div className="flex items-center justify-between">
              <span className="font-mono font-bold text-slate-100">{p.robot_id}</span>
              <span className={`rounded px-1.5 py-0.5 font-mono text-[9px] ${badge(p.maintenance_status)}`}>
                {p.maintenance_status}
              </span>
            </div>
            <div className="mt-1.5 grid grid-cols-2 gap-x-2 gap-y-0.5 font-mono text-[10px] text-slate-400">
              <span>Health: <strong className="text-cyan-300">{p.health_score}%</strong></span>
              <span>SoH: <strong className="text-emerald-300">{p.battery_soh.toFixed(1)}%</strong></span>
              <span>Motor: <strong className="text-slate-200">{p.motor_health.toFixed(1)}%</strong></span>
              <span>Temp: <strong className={p.motor_temp_c > 55 ? 'text-rose-400' : 'text-amber-300'}>{p.motor_temp_c.toFixed(1)}°C</strong></span>
              <span>Wear: <strong className="text-slate-200">{p.wheel_wear_pct.toFixed(1)}%</strong></span>
              <span>RUL (est): <strong className="text-blue-300">{p.predicted_rul_hours}h</strong></span>
            </div>
            {p.active_faults.length > 0 && (
              <div className="mt-1 flex items-center gap-1 text-[10px] text-rose-300">
                <AlertTriangle className="h-3 w-3" /> {p.active_faults.join(', ')}
              </div>
            )}
            <div className="mt-2 flex gap-1.5">
              <button
                type="button"
                onClick={() => handleFault(p.robot_id)}
                className="flex-1 rounded border border-rose-500/35 bg-rose-500/15 py-1 text-[10px] text-rose-200 hover:bg-rose-500/25"
              >
                Fault
              </button>
              {p.in_maintenance ? (
                <button
                  type="button"
                  onClick={() => handleComplete(p.robot_id)}
                  className="flex flex-1 items-center justify-center gap-1 rounded bg-emerald-500/25 py-1 text-[10px] text-emerald-200"
                >
                  <CheckCircle2 className="h-3 w-3" /> Complete
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => handleStart(p.robot_id)}
                  className="flex flex-1 items-center justify-center gap-1 rounded bg-blue-500/20 py-1 text-[10px] text-blue-200"
                >
                  <Wrench className="h-3 w-3" /> Service
                </button>
              )}
            </div>
          </div>
        ))}
      </div>

      {data.history.length > 0 && (
        <div className="rounded-lg border border-slate-800 bg-[#080d16] p-2.5">
          <div className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">Maintenance History</div>
          <div className="scrollbar-thin max-h-28 space-y-1 overflow-y-auto text-[10px]">
            {data.history.slice(0, 8).map((h) => (
              <div key={h.event_id} className="font-mono text-slate-300">
                <span className="text-cyan-400">{h.robot_id}</span> · {h.detail}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
