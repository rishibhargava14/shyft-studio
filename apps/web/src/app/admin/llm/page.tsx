"use client";
import { useCallback, useEffect, useState } from "react";
import { Button, Card, EmptyState, ErrorState, Loading, TopBar, inputCls } from "@/components/ui";
import { api } from "@/lib/api";
import { useMe } from "@/lib/auth";

type Call = {
  id: number;
  agent: string;
  prompt_id: string;
  inputs_hash: string;
  provider: string;
  model: string;
  latency_ms: number;
  tokens_in: number | null;
  tokens_out: number | null;
  attempt: number;
  business: string | null;
  job_id: string | null;
  request_id: string | null;
  error: string | null;
  output: string;
  created_at: string;
};
type AgentStat = { agent: string; calls: number; avg_latency_ms: number; errors: number; tokens_in: number; tokens_out: number; retries: number };
type Resp = { calls: Call[]; next_before_id: number | null; agents: AgentStat[] };

const n = (v: number | null | undefined) => (v ?? 0).toLocaleString("en-IN");
const when = (iso: string) => new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit", second: "2-digit" });

/** Internal: every LLM call (prompt id, inputs hash, output, latency, tokens) — §13 observability. */
export default function LlmLog() {
  const me = useMe();
  const [agent, setAgent] = useState("");
  const [errors, setErrors] = useState(false);
  const [data, setData] = useState<Resp | null>(null);
  const [more, setMore] = useState(false);
  const [open, setOpen] = useState<Record<number, string>>({});
  const [error, setError] = useState<string | null>(null);

  const query = useCallback(
    (before?: number | null) => {
      const p = new URLSearchParams({ limit: "50" });
      if (agent) p.set("agent", agent);
      if (errors) p.set("errors", "true");
      if (before) p.set("before_id", String(before));
      return api<Resp>(`/admin/llm-calls?${p}`);
    },
    [agent, errors],
  );
  useEffect(() => {
    query()
      .then((r) => {
        setData(r);
        setError(null);
      })
      .catch((e) => setError(e.message));
  }, [query]);

  async function expand(c: Call) {
    if (open[c.id] !== undefined) {
      const { [c.id]: _, ...rest } = open;
      setOpen(rest);
      return;
    }
    const full = await api<Call>(`/admin/llm-calls/${c.id}`);
    setOpen({ ...open, [c.id]: full.output });
  }

  if (me && !me.is_admin) return <main className="p-4"><ErrorState message="Admins only." /></main>;
  if (error && !data) return <main className="p-4"><ErrorState message={error} /></main>;
  if (!data) return <Loading />;

  return (
    <>
      <TopBar back="/settings" title="AI call log" />
      <main className="mx-auto max-w-5xl space-y-5 p-4 pb-16">
        <section aria-labelledby="by-agent">
          <h2 id="by-agent" className="mb-2 font-bold">By agent</h2>
          <div className="overflow-x-auto rounded-2xl border border-stone-200 bg-white">
            <table className="w-full text-sm">
              <thead className="bg-stone-50 text-left">
                <tr>
                  {["Agent", "Calls", "Avg latency", "Errors", "Retries", "Tokens in", "Tokens out"].map((h, i) => (
                    <th key={h} className={`px-3 py-2 font-semibold ${i ? "text-right" : ""}`}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="tabular-nums">
                {data.agents.map((a) => (
                  <tr key={a.agent} className="cursor-pointer border-t border-stone-100 hover:bg-stone-50" onClick={() => setAgent(agent === a.agent ? "" : a.agent)}>
                    <td className="px-3 py-1.5 font-mono">{a.agent}</td>
                    <td className="px-3 py-1.5 text-right">{n(a.calls)}</td>
                    <td className="px-3 py-1.5 text-right">{n(a.avg_latency_ms)} ms</td>
                    <td className={`px-3 py-1.5 text-right ${a.errors ? "font-semibold text-red-700" : ""}`}>{n(a.errors)}</td>
                    <td className="px-3 py-1.5 text-right">{n(a.retries)}</td>
                    <td className="px-3 py-1.5 text-right">{n(a.tokens_in)}</td>
                    <td className="px-3 py-1.5 text-right">{n(a.tokens_out)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <div className="flex flex-wrap items-center gap-3">
          <select className={`${inputCls} !w-auto`} value={agent} onChange={(e) => setAgent(e.target.value)} aria-label="Agent">
            <option value="">All agents</option>
            {data.agents.map((a) => <option key={a.agent} value={a.agent}>{a.agent}</option>)}
          </select>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={errors} onChange={(e) => setErrors(e.target.checked)} className="h-5 w-5" /> Errors only
          </label>
        </div>

        {data.calls.length === 0 ? (
          <EmptyState title="No calls yet" body="Calls appear here as businesses are onboarded and sites are generated." />
        ) : (
          <ul className="space-y-2" data-testid="llm-calls">
            {data.calls.map((c) => (
              <li key={c.id}>
                <Card className={`!p-3 text-sm ${c.error ? "border-red-200" : ""}`}>
                  <button className="w-full text-left" onClick={() => expand(c)} aria-expanded={open[c.id] !== undefined}>
                    <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                      <span className="font-mono font-semibold">
                        #{c.id} {c.agent}
                        {c.attempt > 1 && <span className="ml-1 rounded bg-amber-100 px-1 text-xs text-amber-900">retry {c.attempt}</span>}
                      </span>
                      <span className="text-stone-600">{when(c.created_at)}</span>
                    </div>
                    <p className="text-stone-600">
                      {c.provider}/{c.model} · {n(c.latency_ms)} ms · {n(c.tokens_in)} → {n(c.tokens_out)} tokens · prompt <span className="font-mono">{c.prompt_id}</span> · inputs{" "}
                      <span className="font-mono">{c.inputs_hash.slice(0, 10)}</span>
                      {c.business && <> · {c.business}</>}
                    </p>
                    {c.error && <p className="mt-1 text-red-800">{c.error}</p>}
                    {open[c.id] === undefined && c.output && <p className="mt-1 line-clamp-2 font-mono text-xs text-stone-700">{c.output}</p>}
                  </button>
                  {open[c.id] !== undefined && (
                    <pre className="mt-2 max-h-96 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-stone-50 p-2 font-mono text-xs">{pretty(open[c.id])}</pre>
                  )}
                </Card>
              </li>
            ))}
          </ul>
        )}
        {data.next_before_id && (
          <Button
            variant="secondary"
            loading={more}
            onClick={async () => {
              setMore(true);
              const r = await query(data.next_before_id);
              setData({ ...r, calls: [...data.calls, ...r.calls] });
              setMore(false);
            }}
          >
            Load older calls
          </Button>
        )}
      </main>
    </>
  );
}

function pretty(s: string) {
  try {
    return JSON.stringify(JSON.parse(s), null, 2);
  } catch {
    return s;
  }
}
