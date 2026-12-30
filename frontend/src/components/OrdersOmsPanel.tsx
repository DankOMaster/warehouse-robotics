import { useCallback, useEffect, useState } from 'react';
import { PackageCheck, Plus, RotateCcw, XCircle } from 'lucide-react';
import { api } from '../api';
import { useTwinStore } from '../store';
import type { CustomerOrder } from '../types';

export function OrdersOmsPanel() {
  const state = useTwinStore((s) => s.state);
  const showToast = useTwinStore((s) => s.showToast);

  const [orders, setOrders] = useState<CustomerOrder[]>([]);
  const [customer, setCustomer] = useState('Acme Robotics');
  const [priority, setPriority] = useState('HIGH');
  const [dropoff, setDropoff] = useState('drop_1');
  const [filterStatus, setFilterStatus] = useState('');
  const [filterPriority, setFilterPriority] = useState('');
  const [filterSku, setFilterSku] = useState('');
  const [draftSkus, setDraftSkus] = useState<{ sku: string; quantity: number }[]>([
    { sku: 'SKU-102', quantity: 2 },
    { sku: 'SKU-104', quantity: 1 },
  ]);

  const refresh = useCallback(async () => {
    try {
      const res = await api.getFulfillmentOrders({
        status: filterStatus || undefined,
        priority: filterPriority || undefined,
        sku: filterSku.trim() || undefined,
      });
      setOrders(res.orders);
    } catch {
      /* ignore */
    }
  }, [filterStatus, filterPriority, filterSku]);

  useEffect(() => {
    refresh();
    const id = window.setInterval(refresh, 2000);
    return () => window.clearInterval(id);
  }, [refresh]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createFulfillmentOrder({
        customer_name: customer,
        priority,
        dropoff_node: dropoff,
        items: draftSkus.filter((i) => i.sku.trim()),
        use_optimizer: true,
      });
      showToast(`Created & reserved order for ${customer}`);
      refresh();
    } catch (err) {
      showToast(`Error: ${err instanceof Error ? err.message : String(err)}`);
    }
  };

  const dropNodes = state?.facility.nodes.map((n) => n.id).filter((id) => id.startsWith('drop')) ?? ['drop_1', 'drop_2'];

  return (
    <div className="space-y-3 text-xs">
      <form onSubmit={submit} className="space-y-2 rounded-lg border border-slate-800 bg-[#080d16] p-3">
        <div className="text-[11px] font-semibold uppercase tracking-wider text-cyan-300">New Customer Order (Multi-Item)</div>
        <input
          value={customer}
          onChange={(e) => setCustomer(e.target.value)}
          placeholder="Customer name"
          className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 text-xs"
        />
        <div className="grid grid-cols-2 gap-1.5">
          <select value={priority} onChange={(e) => setPriority(e.target.value)} className="rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[11px]">
            <option value="LOW">LOW</option>
            <option value="NORMAL">NORMAL</option>
            <option value="HIGH">HIGH</option>
            <option value="URGENT">URGENT</option>
          </select>
          <select value={dropoff} onChange={(e) => setDropoff(e.target.value)} className="rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[11px]">
            {dropNodes.map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
        </div>

        <div className="space-y-1">
          {draftSkus.map((line, i) => (
            <div key={i} className="flex gap-1">
              <input
                value={line.sku}
                onChange={(e) => setDraftSkus((arr) => arr.map((x, idx) => (idx === i ? { ...x, sku: e.target.value } : x)))}
                className="flex-1 rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[10px]"
              />
              <input
                type="number"
                min={1}
                max={20}
                value={line.quantity}
                onChange={(e) => setDraftSkus((arr) => arr.map((x, idx) => (idx === i ? { ...x, quantity: Number(e.target.value) } : x)))}
                className="w-14 rounded border border-slate-700 bg-slate-900 px-1.5 py-1 font-mono text-[10px]"
              />
            </div>
          ))}
          <button
            type="button"
            onClick={() => setDraftSkus((arr) => [...arr, { sku: 'SKU-101', quantity: 1 }])}
            className="flex items-center gap-1 text-[10px] text-cyan-300 hover:underline"
          >
            <Plus className="h-3 w-3" /> Add line item
          </button>
        </div>

        <button type="submit" className="w-full rounded bg-cyan-500/25 py-1.5 font-semibold text-cyan-100 hover:bg-cyan-500/35">
          Create &amp; Dispatch Order
        </button>
      </form>

      <div className="grid grid-cols-3 gap-1">
        <select value={filterStatus} onChange={(e) => setFilterStatus(e.target.value)} className="rounded border border-slate-700 bg-slate-900 px-1.5 py-1 font-mono text-[10px]">
          <option value="">All Status</option>
          <option value="QUEUED">QUEUED</option>
          <option value="PICKING">PICKING</option>
          <option value="PACKING">PACKING</option>
          <option value="FULFILLED">FULFILLED</option>
          <option value="FAILED">FAILED</option>
          <option value="CANCELLED">CANCELLED</option>
        </select>
        <select value={filterPriority} onChange={(e) => setFilterPriority(e.target.value)} className="rounded border border-slate-700 bg-slate-900 px-1.5 py-1 font-mono text-[10px]">
          <option value="">All Prio</option>
          <option value="LOW">LOW</option>
          <option value="NORMAL">NORMAL</option>
          <option value="HIGH">HIGH</option>
          <option value="URGENT">URGENT</option>
        </select>
        <input
          value={filterSku}
          onChange={(e) => setFilterSku(e.target.value)}
          placeholder="SKU filter"
          className="rounded border border-slate-700 bg-slate-900 px-1.5 py-1 font-mono text-[10px]"
        />
      </div>

      <div className="scrollbar-thin max-h-[310px] space-y-2 overflow-y-auto pr-1">
        {orders.map((o) => (
          <div key={o.customer_order_id} className="rounded-lg border border-slate-800 bg-[#080d16] p-2.5">
            <div className="flex items-center justify-between">
              <div>
                <span className="font-mono font-bold text-cyan-200">{o.customer_order_id}</span>
                <span className="ml-1.5 text-slate-300">{o.customer_name}</span>
              </div>
              <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[9px] text-emerald-300">{o.status}</span>
            </div>
            {(o.packing_station || o.zone) && (
              <div className="mt-1 font-mono text-[9px] text-slate-500">
                {o.zone ? `${o.zone}` : ''}{o.packing_station ? ` · pack: ${o.packing_station}` : ''}{o.fulfillment_time_s != null ? ` · ${o.fulfillment_time_s}s` : ''}
              </div>
            )}
            {o.failure_reason && (
              <div className="mt-1 rounded bg-rose-950/40 px-1.5 py-0.5 text-[9px] text-rose-300">{o.failure_reason}</div>
            )}
            <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-slate-800">
              <div className="h-full bg-cyan-400 transition-all" style={{ width: `${o.progress_pct}%` }} />
            </div>
            <div className="mt-1.5 space-y-0.5 font-mono text-[10px] text-slate-400">
              {o.items.map((it, idx) => (
                <div key={idx} className="flex justify-between">
                  <span>{it.quantity}× {it.sku} ({it.pickup_node}→{it.dropoff_node})</span>
                  <span className={it.status === 'COMPLETED' ? 'text-emerald-400' : 'text-amber-300'}>{it.status}</span>
                </div>
              ))}
            </div>
            <div className="mt-2 flex gap-1.5">
              {o.status !== 'FULFILLED' && o.status !== 'CANCELLED' && (
                <button
                  type="button"
                  onClick={() => api.cancelFulfillmentOrder(o.customer_order_id).then(refresh)}
                  className="flex flex-1 items-center justify-center gap-1 rounded bg-rose-500/15 py-1 text-[10px] text-rose-300"
                >
                  <XCircle className="h-3 w-3" /> Cancel
                </button>
              )}
              {(o.status === 'FAILED' || o.status === 'PARTIAL' || o.status === 'CANCELLED') && (
                <button
                  type="button"
                  onClick={() => api.retryFulfillmentOrder(o.customer_order_id).then(() => { showToast(`Retried ${o.customer_order_id}`); refresh(); }).catch((err) => showToast(`Error: ${err instanceof Error ? err.message : String(err)}`))}
                  className="flex flex-1 items-center justify-center gap-1 rounded bg-amber-500/20 py-1 text-[10px] text-amber-200"
                >
                  <RotateCcw className="h-3 w-3" /> Recover
                </button>
              )}
              {o.status === 'FULFILLED' && (
                <div className="flex items-center gap-1 text-[10px] text-emerald-300">
                  <PackageCheck className="h-3 w-3" /> Fulfilled ({o.completed_items}/{o.item_count})
                </div>
              )}
            </div>
          </div>
        ))}
        {orders.length === 0 && (
          <div className="rounded border border-dashed border-slate-800 p-4 text-center text-[11px] text-slate-500">
            No customer orders yet. Create a multi-item order above.
          </div>
        )}
      </div>
    </div>
  );
}
