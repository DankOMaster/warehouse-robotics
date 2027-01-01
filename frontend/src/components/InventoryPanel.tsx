import { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, PackagePlus, Plus, RefreshCw, Search } from 'lucide-react';
import { api } from '../api';
import { useTwinStore } from '../store';

export function InventoryPanel() {
  const state = useTwinStore((s) => s.state);
  const items = useTwinStore((s) => s.inventoryItems);
  const alerts = useTwinStore((s) => s.inventoryAlerts);
  const movements = useTwinStore((s) => s.inventoryMovements);
  const setInventory = useTwinStore((s) => s.setInventory);
  const showToast = useTwinStore((s) => s.showToast);

  const [search, setSearch] = useState('');
  const [lowOnly, setLowOnly] = useState(false);
  const [subTab, setSubTab] = useState<'catalog' | 'ledger'>('catalog');
  const [showAdd, setShowAdd] = useState(false);
  const [newSku, setNewSku] = useState('');
  const [newName, setNewName] = useState('');
  const [newNode, setNewNode] = useState('pick_1');
  const [newQty, setNewQty] = useState(25);
  const [reservedBySku, setReservedBySku] = useState<Record<string, number>>({});
  const [consistencyLabel, setConsistencyLabel] = useState<string>('');

  const refresh = useCallback(async () => {
    try {
      const [res, rsv] = await Promise.all([
        api.getInventory({ search, low_stock: lowOnly }),
        api.getFulfillmentReservations('ACTIVE'),
      ]);
      setInventory(res.items, res.alerts, res.movements);
      const map: Record<string, number> = {};
      for (const r of rsv.reservations) {
        map[r.sku] = (map[r.sku] ?? 0) + Math.max(0, r.quantity - r.committed_qty);
      }
      setReservedBySku(map);
    } catch {
      /* ignore transient */
    }
  }, [search, lowOnly, setInventory]);

  const checkConsistency = async () => {
    try {
      const c = await api.getInventoryConsistency();
      setConsistencyLabel(c.ok ? `OK (${c.accuracy_pct}% · ${c.total_reserved} rsv)` : `${c.issues.length} issue(s)`);
      showToast(c.ok ? 'Inventory consistency check passed' : `Found ${c.issues.length} consistency issue(s)`);
    } catch (err) {
      showToast(`Error: ${err instanceof Error ? err.message : String(err)}`);
    }
  };

  useEffect(() => {
    refresh();
    const id = window.setInterval(refresh, 3000);
    return () => window.clearInterval(id);
  }, [refresh]);

  const replenish = async (sku: string) => {
    const { added } = await api.replenishItem(sku, 20);
    showToast(
      added === 0
        ? `Shelf is full for ${sku}`
        : `Replenished ${sku} (+${added} ${added === 1 ? 'unit' : 'units'})`
    );
    refresh();
  };

  const addItem = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newSku.trim() || !newName.trim()) return;
    try {
      await api.addInventoryItem({
        sku: newSku.trim(),
        name: newName.trim(),
        category: 'General',
        location_node: newNode,
        shelf_code: `Rack ${newNode.toUpperCase()}`,
        quantity: newQty,
        min_threshold: 8,
        max_capacity: 100,
        unit_weight_kg: 3.0,
      });
      showToast(`Registered ${newSku.trim().toUpperCase()}`);
      setNewSku('');
      setNewName('');
      setShowAdd(false);
      refresh();
    } catch (err) {
      showToast(`Error: ${err instanceof Error ? err.message : String(err)}`);
    }
  };

  const nodes = state?.facility.nodes.map((n) => n.id) ?? ['pick_1'];

  return (
    <div className="space-y-3">
      {/* Low stock alert banner */}
      {alerts.length > 0 && (
        <div className="flex items-center gap-2 rounded-lg border border-rose-500/40 bg-rose-500/10 px-2.5 py-2 text-[11px] text-rose-200">
          <AlertTriangle className="h-4 w-4 shrink-0 text-rose-400" />
          <span>
            <strong>{alerts.length}</strong> low-stock alert(s): {alerts.map((a) => a.sku).slice(0, 4).join(', ')}
          </span>
        </div>
      )}

      {/* Search & tabs */}
      <div className="flex items-center gap-1.5">
        <div className="relative flex-1">
          <Search className="absolute left-2 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-500" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search SKU, name, barcode, shelf…"
            className="w-full rounded border border-slate-700 bg-slate-900 py-1.5 pl-7 pr-2 text-xs text-slate-100 placeholder:text-slate-500"
          />
        </div>
        <button
          type="button"
          onClick={() => setShowAdd((v) => !v)}
          className="rounded border border-cyan-500/40 bg-cyan-500/15 p-1.5 text-cyan-300 hover:bg-cyan-500/25"
          title="Register new SKU"
        >
          <Plus className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          onClick={refresh}
          className="rounded border border-slate-700 p-1.5 text-slate-300 hover:border-cyan-500/40"
          title="Refresh inventory"
        >
          <RefreshCw className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          onClick={checkConsistency}
          className="rounded border border-emerald-500/40 bg-emerald-500/10 px-2 py-1 text-[10px] text-emerald-300 hover:bg-emerald-500/20"
          title="Run inventory consistency check"
        >
          Check
        </button>
      </div>
      {consistencyLabel && (
        <div className="rounded border border-slate-800 bg-[#080d16] px-2 py-1 font-mono text-[10px] text-emerald-300">
          Consistency: {consistencyLabel}
        </div>
      )}

      {showAdd && (
        <form onSubmit={addItem} className="space-y-1.5 rounded-lg border border-cyan-500/35 bg-cyan-950/20 p-2.5 text-[11px]">
          <div className="font-semibold text-cyan-200">Register New SKU</div>
          <div className="grid grid-cols-2 gap-1.5">
            <input
              value={newSku}
              onChange={(e) => setNewSku(e.target.value)}
              placeholder="SKU-113"
              required
              className="rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[11px]"
            />
            <input
              value={newQty}
              type="number"
              min={1}
              max={100}
              onChange={(e) => setNewQty(Number(e.target.value))}
              className="rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[11px]"
            />
          </div>
          <input
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            placeholder="Item description"
            required
            className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 text-[11px]"
          />
          <div className="flex gap-1.5">
            <select value={newNode} onChange={(e) => setNewNode(e.target.value)} className="flex-1 rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[11px]">
              {nodes.map((n) => <option key={n} value={n}>{n}</option>)}
            </select>
            <button type="submit" className="rounded bg-cyan-500/25 px-3 py-1 font-semibold text-cyan-100 hover:bg-cyan-500/35">
              Save
            </button>
          </div>
        </form>
      )}

      <div className="flex items-center justify-between text-[11px]">
        <div className="flex gap-1">
          <button
            type="button"
            onClick={() => setSubTab('catalog')}
            className={`rounded px-2 py-1 ${subTab === 'catalog' ? 'bg-cyan-500/20 text-cyan-200' : 'text-slate-400 hover:bg-slate-800'}`}
          >
            Catalog ({items.length})
          </button>
          <button
            type="button"
            onClick={() => setSubTab('ledger')}
            className={`rounded px-2 py-1 ${subTab === 'ledger' ? 'bg-cyan-500/20 text-cyan-200' : 'text-slate-400 hover:bg-slate-800'}`}
          >
            Movements ({movements.length})
          </button>
        </div>
        {subTab === 'catalog' && (
          <label className="flex cursor-pointer items-center gap-1.5 text-[10px] text-slate-400">
            <input type="checkbox" checked={lowOnly} onChange={(e) => setLowOnly(e.target.checked)} className="accent-rose-500" />
            Low stock only
          </label>
        )}
      </div>

      {subTab === 'catalog' ? (
        <div className="scrollbar-thin max-h-[430px] space-y-1.5 overflow-y-auto pr-1">
          {items.map((item) => (
            <div
              key={item.sku}
              className={`rounded-lg border p-2 text-xs ${
                item.low_stock ? 'border-rose-500/45 bg-rose-950/15' : 'border-slate-800/90 bg-[#080d16]'
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-1.5">
                    <span className="font-mono font-semibold text-cyan-300">{item.sku}</span>
                    <span className="rounded bg-slate-800 px-1 py-0.5 font-mono text-[9px] text-slate-400">{item.shelf_code}</span>
                    {item.low_stock && <span className="rounded bg-rose-500/25 px-1 py-0.5 text-[9px] font-semibold text-rose-300">LOW</span>}
                  </div>
                  <div className="mt-0.5 text-[11px] text-slate-200">{item.name}</div>
                  <div className="font-mono text-[9px] text-slate-500">
                    {item.barcode} · {item.location_node} · {item.unit_weight_kg}kg
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => replenish(item.sku)}
                  disabled={item.quantity >= item.max_capacity}
                  className="flex shrink-0 items-center gap-1 rounded border border-emerald-500/35 bg-emerald-500/15 px-1.5 py-1 text-[10px] text-emerald-300 enabled:hover:bg-emerald-500/25 disabled:cursor-not-allowed disabled:opacity-50"
                  title={item.quantity >= item.max_capacity ? 'Shelf is full' : 'Replenish up to 20 units'}
                >
                  <PackagePlus className="h-3 w-3" />
                  {item.quantity >= item.max_capacity ? 'Full' : `+${Math.min(20, item.max_capacity - item.quantity)}`}
                </button>
              </div>
              <div className="mt-1.5 flex items-center gap-2">
                <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-800">
                  <div
                    className={`h-full ${item.low_stock ? 'bg-rose-500' : 'bg-cyan-400'}`}
                    style={{ width: `${item.utilization_pct}%` }}
                  />
                </div>
                <span className="font-mono text-[10px] text-slate-300">
                  {item.quantity}/{item.max_capacity}
                  {(reservedBySku[item.sku] ?? 0) > 0 && (
                    <span className="ml-1 text-amber-300">({reservedBySku[item.sku]} rsv)</span>
                  )}
                </span>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="scrollbar-thin max-h-[430px] space-y-1.5 overflow-y-auto pr-1">
          {movements.map((m) => (
            <div key={m.movement_id} className="rounded border border-slate-800/80 bg-[#080d16] px-2.5 py-1.5 text-[10px]">
              <div className="flex items-center justify-between font-mono">
                <span className="font-semibold text-cyan-300">{m.movement_type} · {m.sku}</span>
                <span className={m.delta < 0 ? 'text-rose-400' : m.delta > 0 ? 'text-emerald-400' : 'text-slate-400'}>
                  {m.delta > 0 ? `+${m.delta}` : m.delta} (bal {m.quantity_after})
                </span>
              </div>
              <div className="mt-0.5 text-slate-400">{m.note}</div>
              <div className="mt-0.5 flex justify-between font-mono text-[9px] text-slate-500">
                <span>{m.robot_id || 'operator'} · {m.barcode_scanned}</span>
                <span>t={m.timestamp.toFixed(1)}s</span>
              </div>
            </div>
          ))}
          {movements.length === 0 && (
            <div className="rounded border border-dashed border-slate-800 p-4 text-center text-xs text-slate-500">
              No stock movements recorded yet. Dispatch tasks to trigger barcode pick/delivery verification.
            </div>
          )}
        </div>
      )}
    </div>
  );
}
