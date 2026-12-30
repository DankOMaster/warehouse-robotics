import { useState } from 'react';
import { Send, Sparkles } from 'lucide-react';
import { api } from '../api';
import { useTwinStore } from '../store';

const QUICK_PROMPTS = [
  'Which robot is currently idle?',
  'Show all robots with low battery',
  'Assign the nearest robot to Shelf A',
  'Create a delivery task for Package 102',
  'Optimize the warehouse routes',
  'Which aisle has the highest congestion?',
  'Show completed tasks',
  'Show low stock alerts',
];

const INTEL_PROMPTS = [
  'What tasks are currently delayed?',
  'Why was the latest task assigned?',
  'Which route is optimal for the next task?',
  'How can warehouse throughput be improved?',
];

export function AssistantPanel() {
  const messages = useTwinStore((s) => s.assistantMessages);
  const push = useTwinStore((s) => s.pushAssistantMessage);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);

  const send = async (text: string, readOnlyIntel = false) => {
    const prompt = text.trim();
    if (!prompt || busy) return;
    push({ id: `u-${Date.now()}`, role: 'user', text: prompt, ts: Date.now() });
    setInput('');
    setBusy(true);
    try {
      if (readOnlyIntel) {
        const res = await api.sendIntelligenceAssistant(prompt);
        push({
          id: `a-${Date.now()}`,
          role: 'assistant',
          text: res.message,
          intent: res.intent,
          mode: res.mode,
          actions: ['read_only_query'],
          ts: Date.now(),
        });
      } else {
        const res = await api.sendAssistant(prompt);
        push({
          id: `a-${Date.now()}`,
          role: 'assistant',
          text: res.message,
          intent: res.intent,
          mode: res.mode,
          actions: res.actions,
          ts: Date.now(),
        });
      }
    } catch (e) {
      push({
        id: `e-${Date.now()}`,
        role: 'assistant',
        text: `Command error: ${e instanceof Error ? e.message : String(e)}`,
        intent: 'error',
        ts: Date.now(),
      });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex h-[540px] flex-col gap-2 text-xs">
      <div className="flex items-center justify-between rounded border border-cyan-500/25 bg-cyan-950/20 px-2.5 py-1.5 text-[10px]">
        <span className="flex items-center gap-1.5 font-semibold text-cyan-300">
          <Sparkles className="h-3 w-3" /> Local Rule-Based Command Parser
        </span>
        <span className="font-mono text-slate-400">real actions</span>
      </div>

      {/* Quick Prompts */}
      <div className="flex flex-wrap gap-1">
        {QUICK_PROMPTS.map((q) => (
          <button
            key={q}
            type="button"
            onClick={() => send(q)}
            className="rounded border border-slate-700/80 bg-slate-900/70 px-2 py-0.5 text-[10px] text-slate-300 hover:border-cyan-400/50 hover:text-cyan-200"
          >
            {q}
          </button>
        ))}
        {INTEL_PROMPTS.map((q) => (
          <button
            key={q}
            type="button"
            onClick={() => send(q, true)}
            className="rounded border border-emerald-500/40 bg-emerald-950/30 px-2 py-0.5 text-[10px] text-emerald-200 hover:border-emerald-400"
          >
            {q}
          </button>
        ))}
      </div>

      {/* Message log */}
      <div className="scrollbar-thin flex-1 space-y-2 overflow-y-auto rounded-lg border border-slate-800/90 bg-[#080d16] p-2.5">
        {messages.map((m) => (
          <div
            key={m.id}
            className={`rounded-lg p-2 text-[11px] leading-relaxed ${
              m.role === 'user'
                ? 'ml-6 border border-blue-500/35 bg-blue-500/15 text-blue-100'
                : 'mr-4 border border-slate-700/80 bg-slate-900/80 text-slate-200'
            }`}
          >
            <div>{m.text}</div>
            {m.role === 'assistant' && m.intent && (
              <div className="mt-1 flex flex-wrap gap-1 font-mono text-[9px] text-slate-500">
                <span className="rounded bg-slate-800 px-1 py-0.5 text-cyan-400">intent:{m.intent}</span>
                {m.actions?.map((act) => (
                  <span key={act} className="rounded bg-emerald-500/15 px-1 py-0.5 text-emerald-300">
                    {act}
                  </span>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Input */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          send(input);
        }}
        className="flex gap-1.5"
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask or command the warehouse…"
          className="flex-1 rounded border border-slate-700 bg-slate-900 px-2.5 py-2 text-xs text-slate-100 placeholder:text-slate-500 focus:border-cyan-400 focus:outline-none"
        />
        <button
          type="submit"
          disabled={busy}
          className="flex items-center gap-1 rounded bg-cyan-500/25 px-3 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/35 disabled:opacity-50"
        >
          <Send className="h-3.5 w-3.5" />
        </button>
      </form>
    </div>
  );
}
