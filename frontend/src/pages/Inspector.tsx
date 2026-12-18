import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ChevronRight } from 'lucide-react'
import { api, ChatResult } from '../api'
import { useApp } from '../state'

const POS: Record<string, [number, number]> = {
  START: [40, 120], intent_extraction: [150, 120], query_planning: [290, 120], semantic_retrieval: [430, 120], metadata_filtering: [570, 120],
  query_rewrite: [500, 40], recommendation_reranking: [710, 120], evidence_verification: [850, 120], response_generation: [990, 60], limitation_response: [850, 200],
  special_response: [220, 205], user_preference_update: [990, 160], END: [1100, 120],
}
const SHORT: Record<string, string> = { intent_extraction: 'intent', query_planning: 'planning', semantic_retrieval: 'retrieval', metadata_filtering: 'filtering', query_rewrite: 'rewrite', recommendation_reranking: 'rerank', evidence_verification: 'verify', response_generation: 'respond', limitation_response: 'limitation', special_response: 'special', user_preference_update: 'pref update' }

export default function Inspector() {
  const { runId } = useParams(); const { lastResult, profileId } = useApp()
  const [runs, setRuns] = useState<any[]>([]); const [r, setR] = useState<ChatResult | null>(null); const [err, setErr] = useState('')
  useEffect(() => { api(`/runs?profile_id=${profileId}`).then(setRuns).catch(() => {}) }, [profileId, lastResult?.run_id])
  useEffect(() => {
    setErr('')
    const id = runId || lastResult?.run_id || runs[0]?.id
    if (!id) { setR(null); return }
    if (lastResult && lastResult.run_id === id) { setR(lastResult); return }
    api<ChatResult>('/runs/' + id).then(setR).catch(e => setErr(e.message))
  }, [runId, lastResult?.run_id, runs.length])
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div><h1 className="text-3xl">RAG Inspector &amp; Agent Activity</h1><p className="text-sm text-mute">Every number below is read from the real run: events emitted by the executed LangGraph nodes, not a mock-up.</p></div>
        <label className="text-sm"><span className="label block">Run</span><select className="input !w-[320px] max-w-full" value={r?.run_id || ''} onChange={e => { location.assign('/inspector/' + e.target.value) }} data-testid="run-select">
          {runs.map(x => <option key={x.id} value={x.id}>{x.query.slice(0, 60)}</option>)}</select></label>
      </div>
      {err && <div className="text-bad">{err}</div>}
      {!r ? <div className="panel p-10 text-center text-mute">No runs yet. Ask something in the <Link className="text-amber" to="/studio">Studio</Link> and come back here.</div> : <Run r={r} />}
      <Explainer r={r} />
    </div>
  )
}

function Run({ r }: { r: ChatResult }) {
  const rt = r.retrieval; const visited = new Set(r.visited); const loops = r.trace.filter(e => e.node === 'query_rewrite').length
  const toolCalls = r.trace.filter(e => e.node === 'semantic_retrieval')
  const filt = r.trace.find(e => e.node === 'metadata_filtering'); const vf = r.trace.find(e => e.node === 'evidence_verification')
  const stages = [
    ['Query', `“${r.intent.semantic_query || r.message}”`, r.intent.is_followup ? 'follow-up' : r.intent.kind],
    ['Embedding', rt.embedding, rt.embedding_kind === 'tfidf' ? 'TF-IDF fallback' : '384-d vectors'],
    ['Vector search', `${rt.queries.length} semantic call(s)`, `${toolCalls.length} tool call(s) total`],
    ['Retrieved', `${rt.candidates} candidates`, `${loops} rewrite loop(s)`],
    ['Filtering', `${rt.after_filter} pass`, `${rt.dropped_count} dropped`],
    ['Reranking', `${r.ranking.items.length} scored`, `MMR λ ${r.ranking.mmr_lambda}`],
    ['Response', `${r.response.recommendations.length} shown`, `${rt.verify_dropped.length} rejected by verifier`],
  ]
  return (
    <>
      <div className="flex flex-wrap items-center gap-2 text-sm"><span className="tag-sim">{r.mode.label}</span><span className="text-mute">{r.total_ms} ms total · conversation {r.conversation_id}</span>
        {r.mode.degraded.map((d, i) => <span key={i} className="chip border-bad text-bad">{d}</span>)}</div>
      <section aria-label="Pipeline" className="panel p-4"><div className="label mb-3">Pipeline for this run</div>
        <ol className="grid gap-2 sm:grid-cols-4 lg:grid-cols-7" data-testid="pipeline">{stages.map(([a, b, c], i) => (
          <li key={a} className="relative rounded-lg border border-line bg-panel2/50 p-3"><div className="label">{i + 1}. {a}</div><div className="mt-1 break-words text-sm">{b}</div><div className="text-xs text-mute">{c}</div>
            {i < stages.length - 1 && <ChevronRight className="absolute -right-3 top-1/2 hidden -translate-y-1/2 text-ember lg:block" size={16} />}</li>))}</ol></section>

      <section className="panel overflow-x-auto p-4" aria-label="Agent graph"><div className="label mb-2">Agent graph (visited nodes highlighted)</div>
        <svg viewBox="0 0 1140 250" className="min-w-[860px]" data-testid="graph-svg" role="img" aria-label="LangGraph node diagram">
          <defs><marker id="ar" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#6b5f52" /></marker></defs>
          {r.graph.edges.map(([a, b], i) => { const [x1, y1] = POS[a], [x2, y2] = POS[b]; const used = (a === 'START' || visited.has(a)) && (b === 'END' || visited.has(b))
            return <path key={i} d={`M${x1 + 38} ${y1} L${x2 - 38} ${y2}`} stroke={used ? '#e8873a' : '#3a322b'} strokeWidth={used ? 2 : 1} markerEnd="url(#ar)" fill="none" /> })}
          {Object.entries(POS).map(([n, [x, y]]) => { const on = n === 'START' || n === 'END' || visited.has(n)
            return <g key={n} data-testid={`gnode-${n}`} data-visited={on}><rect x={x - 38} y={y - 17} width={76} height={34} rx={8} fill={on ? 'rgba(232,135,58,.18)' : '#151210'} stroke={on ? '#e8873a' : '#2e2722'} />
              <text x={x} y={y + 4} textAnchor="middle" fontSize="11" fill={on ? '#f2b45a' : '#6b5f52'}>{SHORT[n] || n}</text></g> })}
          {loops > 0 && <text x={500} y={16} textAnchor="middle" fontSize="11" fill="#f2b45a">rewrite loops executed: {loops} (max 2)</text>}
        </svg></section>

      <section className="panel overflow-x-auto p-4" aria-label="Agent activity"><div className="label mb-2">Agent activity (real events)</div>
        <table data-testid="activity"><thead><tr><th>#</th><th>Node</th><th>Tool</th><th>Status</th><th>Summary</th><th className="text-right">ms</th></tr></thead>
          <tbody>{r.trace.map((e, i) => <tr key={i}><td>{i + 1}</td><td className="font-mono text-xs">{e.node}</td><td className="font-mono text-xs text-amber">{e.tool || ''}</td><td className={e.status === 'ok' ? 'text-ok' : 'text-bad'}>{e.status}</td><td>{e.summary}</td><td className="text-right tabular-nums">{e.duration_ms}</td></tr>)}</tbody></table></section>

      <div className="grid gap-5 lg:grid-cols-2">
        <section className="panel overflow-x-auto p-4"><div className="label mb-2">Vector queries executed (cosine similarity / Chroma distance)</div>
          {rt.queries.length === 0 ? <p className="text-sm text-mute">No vector queries in this run.</p> : rt.queries.map((q: any, i: number) => (
            <div key={i} className="mb-3 text-sm"><div><span className="font-mono text-xs text-amber">{q.tool}</span> <span className="text-mute">loop {q.loop} · {JSON.stringify(q.args).slice(0, 110)}</span></div>
              <table><tbody>{q.top.map(([id, c, d]: any) => <tr key={id}><td className="font-mono text-xs">{id}</td><td>{c != null ? 'cos ' + c : '—'}</td><td>{d != null ? 'dist ' + d : ''}</td></tr>)}</tbody></table></div>))}</section>
        <section className="panel p-4"><div className="label mb-2">Constraints &amp; filtering</div>
          <pre className="mb-3 overflow-x-auto rounded-lg bg-panel2 p-3 text-xs">{JSON.stringify(r.intent.constraints, (k, v) => (v === null || (Array.isArray(v) && !v.length) || v === false ? undefined : v), 1)}</pre>
          <div className="text-sm">{filt?.details?.dropped_reasons && Object.keys(filt.details.dropped_reasons).length > 0 ? <ul className="list-disc pl-5 text-mute">{Object.entries(filt.details.dropped_reasons).map(([k, v]) => <li key={k}>{String(v)} × {k}</li>)}</ul> : <p className="text-mute">No candidate was dropped by hard constraints.</p>}</div>
          {(vf?.details?.rejected?.length ?? 0) > 0 && <div className="mt-3 text-sm"><div className="label">Rejected by the verifier</div><ul className="list-disc pl-5 text-mute">{vf!.details.rejected.map((x: any, i: number) => <li key={i}>{x.id}: {x.reason}</li>)}</ul></div>}
          {r.intent.interpretations?.length > 0 && <div className="mt-3 text-sm"><div className="label">Interpretations</div><ul className="list-disc pl-5 text-mute">{r.intent.interpretations.map((x: string, i: number) => <li key={i}>{x}</li>)}</ul></div>}
        </section>
      </div>

      <section className="panel overflow-x-auto p-4"><div className="label mb-1">Reranking (hybrid ranking score, not a probability)</div>
        <p className="mb-2 text-xs text-mute">{r.ranking.note} Weights: {Object.entries(r.ranking.weights).map(([k, v]) => `${k} ${v}`).join(' · ')}</p>
        <table data-testid="ranking"><thead><tr><th>Film</th><th>score</th><th>cos(query)</th><th>cos(anchor)</th><th>picked</th><th>top components</th></tr></thead>
          <tbody>{r.ranking.items.map((x: any) => <tr key={x.id} className={x.selected ? '' : 'opacity-60'}><td>{x.title}</td><td className="tabular-nums">{x.score.toFixed(3)}</td><td>{x.cos_query}</td><td>{x.cos_anchor ?? '—'}</td><td>{x.selected ? `#${x.mmr?.position}` : 'no'}</td>
            <td className="text-xs text-mute">{Object.entries(x.components).filter(([, c]: any) => c.contribution !== 0).sort((a: any, b: any) => Math.abs(b[1].contribution) - Math.abs(a[1].contribution)).slice(0, 3).map(([k, c]: any) => `${k} ${c.contribution > 0 ? '+' : ''}${c.contribution}`).join(', ')}</td></tr>)}</tbody></table></section>
    </>
  )
}

function Explainer({ r }: { r: ChatResult | null }) {
  const calls = r?.trace.filter(e => e.node === 'semantic_retrieval').length ?? 0
  const loops = r?.trace.filter(e => e.node === 'query_rewrite').length ?? 0
  const c = r?.intent.constraints; const hard = c ? Object.entries(c).filter(([, v]: any) => v && !(Array.isArray(v) && !v.length)).length : 0
  return (
    <section className="panel p-5" data-testid="explainer"><h2 className="mb-3 text-2xl">What makes this different from ordinary RAG?</h2>
      <div className="grid gap-4 text-sm md:grid-cols-2">
        <div><div className="label mb-1">Ordinary RAG</div><ul className="list-disc space-y-1 pl-5 text-mute"><li>Embed the question, take the top-k nearest chunks, hand them to a model.</li><li>One retrieval, no way to notice that results are too few or break your limits.</li><li>“Under two hours” is just words in the query; nothing enforces it.</li><li>Nothing checks that the answer only names films that exist.</li></ul></div>
        <div><div className="label mb-1">This agent{r ? ' (this run)' : ''}</div><ul className="list-disc space-y-1 pl-5">
          <li>Separates <b>hard constraints</b> (enforced as filters{r ? `: ${hard} active here` : ''}) from <b>soft preferences</b> (moods, used in ranking).</li>
          <li>Plans its own tool calls{r ? `: ${calls} executed this run` : ''} (semantic search, similar-to, by actor, by mood, by genre…).</li>
          <li>Notices when too few results pass the filters and <b>rewrites and re-searches</b>{r ? ` (${loops} loop(s) this run, bounded at 2)` : ''}, or says honestly that it cannot.</li>
          <li>Re-ranks with a transparent hybrid score plus MMR diversity and your taste profile.</li>
          <li><b>Verifies</b> every pick against the knowledge base before answering{r ? `; ${r.retrieval.verify_dropped.length} rejected this run` : ''}.</li>
          <li>Keeps conversation state so “something shorter” means something.</li></ul></div>
      </div></section>
  )
}
