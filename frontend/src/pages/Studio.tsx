import { FormEvent, useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Activity, AlertTriangle, Plus, RotateCcw, Send } from 'lucide-react'
import { api } from '../api'
import { useApp } from '../state'
import { RecCard } from '../components/MovieCard'

const EXAMPLES = ['Something like Interstellar, but more hopeful', 'A funny animated movie under 100 minutes for the family', 'Movies with Tom Hanks',
  'Dark Korean thriller', 'Cozy comforting movie for a rainy day', 'Compare Inception and Interstellar']
const FOLLOW = ['something shorter', 'less intense', 'what about animated', 'remove films I\'ve watched', 'something else']

export default function Studio() {
  const { msgs, running, send, newChat, status, profile, profileId, refreshProfile, toast } = useApp()
  const [text, setText] = useState('')
  const [sp, setSp] = useSearchParams()
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => { const q = sp.get('q'); if (q) { setSp({}, { replace: true }); send(q) } }, [])
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }) }, [msgs.length, running])
  const submit = (e: FormEvent) => { e.preventDefault(); const t = text; setText(''); send(t) }
  const acceptSuggestion = async (s: any) => {
    try {
      if (s.type === 'add_preferred_genre') await api(`/profiles/${profileId}/prefs`, { method: 'PATCH', body: { preferred_genres: [...(profile?.prefs.preferred_genres || []), s.value] } })
      if (s.type === 'set_runtime_max') await api(`/profiles/${profileId}/prefs`, { method: 'PATCH', body: { runtime_max: s.value } })
      await refreshProfile(); toast('Saved to your taste profile')
    } catch (e: any) { toast(e.message) }
  }
  return (
    <div className="mx-auto max-w-[920px]">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <div><h1 className="text-3xl">Recommendation Studio</h1>
          <p className="text-sm text-mute">Describe what you want. Follow-ups such as “something shorter” build on the conversation and your taste profile.</p></div>
        <button className="btn" onClick={newChat} data-testid="new-chat"><RotateCcw size={14} /> New conversation</button>
      </div>
      {status?.mode === 'offline' && <div className="mb-4 rounded-lg border border-amber/40 bg-amber/5 px-3 py-2 text-sm text-amber" data-testid="offline-banner">
        Offline demo mode: rule-based understanding and templated explanations. Retrieval, embeddings and ranking are real; no language model is called.</div>}

      {msgs.length === 0 && (
        <div className="panel p-5">
          <div className="label mb-2">Try one</div>
          <div className="flex flex-wrap gap-2">{EXAMPLES.map(e => <button key={e} className="chip hover:border-ember hover:text-text" onClick={() => send(e)}>{e}</button>)}</div>
        </div>
      )}

      <div className="space-y-5" aria-live="polite">
        {msgs.map((m, i) => (
          <div key={i} data-testid={`msg-${m.role}`}>
            {m.role === 'user'
              ? <div className="ml-auto w-fit max-w-[88%] rounded-xl rounded-br-sm bg-ember/15 px-4 py-2 text-[15px]">{m.text}</div>
              : <div className="space-y-3">
                <div className={`panel px-4 py-3 text-[15px] ${m.error ? 'border-bad' : ''}`}>
                  <p data-testid="assistant-text">{m.text}</p>
                  {m.result && <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-mute">
                    <span className="tag-sim">{m.result.mode.label}</span>
                    <span>{m.result.total_ms} ms · {m.result.trace.length} agent events</span>
                    <Link className="inline-flex items-center gap-1 text-amber hover:underline" to={`/inspector/${m.result.run_id}`} data-testid="inspect-link"><Activity size={13} /> Inspect this run</Link>
                  </div>}
                </div>
                {m.result?.mode.degraded.length ? <div className="rounded-lg border border-bad/50 px-3 py-2 text-sm text-bad"><AlertTriangle size={14} className="mr-1 inline" />Live-mode problem (not hidden): {m.result.mode.degraded.join(' | ')}</div> : null}
                {m.result?.response.notes.length ? <ul className="list-disc space-y-0.5 pl-6 text-sm text-mute" data-testid="notes">{m.result.response.notes.map((n, k) => <li key={k}>{n}</li>)}</ul> : null}
                {m.result?.response.comparison && <ComparisonInline c={m.result.response.comparison} />}
                {m.result?.response.recommendations.map((c, k) => <RecCard key={c.movie.id + m.result!.run_id} c={c} index={k} />)}
                {m.result?.response.limitations.length ? <div className="rounded-lg border border-line px-3 py-2 text-sm text-mute" data-testid="limitations">{m.result.response.limitations.map((l, k) => <p key={k}>• {l}</p>)}</div> : null}
                {m.result?.suggestions.map((s, k) => <div key={k} className="flex flex-wrap items-center gap-3 rounded-lg border border-line px-3 py-2 text-sm"><span>{s.text}</span><button className="btn" onClick={() => acceptSuggestion(s)}><Plus size={14} /> Yes, save</button></div>)}
              </div>}
          </div>
        ))}
        {running && <div className="space-y-2" role="status" aria-label="Agent working"><div className="skeleton h-12" /><div className="skeleton h-40" /></div>}
        <div ref={end} />
      </div>

      <div className="sticky bottom-0 -mx-1 mt-6 bg-gradient-to-t from-ink via-ink to-transparent px-1 pb-3 pt-6">
        {msgs.length > 0 && <div className="mb-2 flex flex-wrap gap-1.5">{FOLLOW.map(f => <button key={f} className="chip hover:border-ember hover:text-text" disabled={running} onClick={() => send(f)}>{f}</button>)}</div>}
        <form onSubmit={submit} className="flex gap-2">
          <label htmlFor="ask" className="sr-only">Ask for a movie recommendation</label>
          <input id="ask" data-testid="chat-input" className="input" placeholder="e.g. Something like Interstellar, but more hopeful" value={text} maxLength={500} onChange={e => setText(e.target.value)} autoComplete="off" />
          <button className="btn btn-primary" type="submit" disabled={running || !text.trim()} data-testid="chat-send"><Send size={15} /> Ask</button>
        </form>
      </div>
    </div>
  )
}

export function ComparisonInline({ c }: { c: any }) {
  return (
    <div className="panel overflow-x-auto p-3" data-testid="comparison">
      <table><thead><tr><th></th>{c.movies.map((m: any) => <th key={m.id}>{m.title}</th>)}</tr></thead>
        <tbody>{c.rows.map((r: any) => <tr key={r.field}><td className="text-mute">{r.field}</td>{r.values.map((v: any, i: number) => <td key={i}>{String(v)}</td>)}</tr>)}</tbody></table>
      <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-mute">{c.notes.map((n: string, i: number) => <li key={i}>{n}</li>)}</ul>
    </div>
  )
}
