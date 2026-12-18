import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { Crown, Plus, Trash2, Vote } from 'lucide-react'
import { api, Media, Options } from '../api'
import { useApp } from '../state'
import Poster from '../components/Poster'
import DNAChart from '../components/DNAChart'
import RatingsPanel from '../components/RatingsPanel'
import { CuratorActions, TrailerButton } from '../components/FilmBits'

type Viewer = { name: string; moods: string[]; liked_genres: string[]; avoided_genres: string[]; max_runtime: number | null; intensity_pref: number; content_limits: string[]; watched: string[]; refused: string[] }
const blank = (name: string): Viewer => ({ name, moods: [], liked_genres: [], avoided_genres: [], max_runtime: null, intensity_pref: 3, content_limits: [], watched: [], refused: [] })
const toggle = (a: string[], v: string, max = 99) => a.includes(v) ? a.filter(x => x !== v) : [...a, v].slice(-max)

function Pick({ items, sel, on, label }: { items: { id: string; label: string }[]; sel: string[]; on: (id: string) => void; label: string }) {
  return <div role="group" aria-label={label} className="flex flex-wrap gap-1.5">{items.map(i => <button key={i.id} type="button" className="chip chip-btn !px-2.5 !py-1 !text-xs" aria-pressed={sel.includes(i.id)} onClick={() => on(i.id)}>{i.label}</button>)}</div>
}

export default function Together() {
  const [tab, setTab] = useState<'match' | 'showdown'>('match')
  return (
    <div className="space-y-5 page-in">
      <header><div className="hand text-2xl">movie night, together</div><h1 className="text-3xl sm:text-4xl">Pick one film for everyone</h1>
        <p className="mt-1 max-w-[64ch] text-mute">Local viewer profiles on this device (there is no online multi-user session). Everyone's hard limits are applied first; then a fairness-aware score picks films nobody dreads.</p></header>
      <div role="tablist" className="flex gap-2">{([['match', 'Movie Matchmaker'], ['showdown', 'Trailer Showdown']] as const).map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} className="chip chip-btn" aria-pressed={tab === k} onClick={() => setTab(k)} data-testid={`tab-${k}`}>{l}</button>)}</div>
      {tab === 'match' ? <Matchmaker /> : <Showdown />}
    </div>
  )
}

function Matchmaker() {
  const { meta, toggleShortlist, shortlist } = useApp()
  const [opts, setOpts] = useState<Options | null>(null)
  const [viewers, setViewers] = useState<Viewer[]>(() => JSON.parse(localStorage.getItem('cm_viewers') || 'null') || [blank('Me'), blank('Friend')])
  const [res, setRes] = useState<any>(null); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false)
  const [votes, setVotes] = useState<Record<string, string[]>>({}); const [win, setWin] = useState<any>(null)
  useEffect(() => { api<Options>('/onboarding/options').then(setOpts) }, [])
  useEffect(() => { localStorage.setItem('cm_viewers', JSON.stringify(viewers)) }, [viewers])
  const up = (i: number, p: Partial<Viewer>) => setViewers(v => v.map((x, j) => j === i ? { ...x, ...p } : x))
  const run = async (vs = viewers) => {
    setBusy(true); setErr(''); setWin(null)
    try { setRes(await api('/matchmaker', { method: 'POST', body: { viewers: vs, k: 6 } })); setVotes({}) } catch (e: any) { setErr(e.message) } finally { setBusy(false) }
  }
  const refuse = (i: number, id: string) => { const vs = viewers.map((x, j) => j === i ? { ...x, refused: [...x.refused, id] } : x); setViewers(vs); run(vs) }
  const reveal = async () => { setWin(await api('/matchmaker/tally', { method: 'POST', body: { votes, group_scores: Object.fromEntries(res.results.map((r: any) => [r.id, r.score])) } })) }
  if (!opts || !meta) return <div className="skeleton h-64" />
  return (
    <div className="space-y-5">
      <div className="grid gap-4 md:grid-cols-2">
        {viewers.map((v, i) => (
          <section key={i} className="panel space-y-3 p-4" aria-label={`Viewer ${i + 1}`} data-testid="viewer">
            <div className="flex items-center gap-2"><input className="input !font-display !text-lg" aria-label="Viewer name" value={v.name} maxLength={30} onChange={e => up(i, { name: e.target.value })} data-testid="viewer-name" />
              {viewers.length > 2 && <button className="btn !px-2" aria-label={`Remove ${v.name}`} onClick={() => setViewers(viewers.filter((_, j) => j !== i))}><Trash2 size={14} /></button>}</div>
            <div><div className="label mb-1">Mood now</div><Pick items={opts.moods} sel={v.moods} label="mood" on={id => up(i, { moods: toggle(v.moods, id, 3) })} /></div>
            <div><div className="label mb-1">Likes</div><Pick items={meta.genres.map(g => ({ id: g, label: g }))} sel={v.liked_genres} label="liked genres" on={id => up(i, { liked_genres: toggle(v.liked_genres, id), avoided_genres: v.avoided_genres.filter(x => x !== id) })} /></div>
            <div><div className="label mb-1">Never (hard exclusion)</div><Pick items={meta.genres.map(g => ({ id: g, label: g }))} sel={v.avoided_genres} label="avoided genres" on={id => up(i, { avoided_genres: toggle(v.avoided_genres, id), liked_genres: v.liked_genres.filter(x => x !== id) })} /></div>
            <div><div className="label mb-1">Content limits</div><Pick items={opts.content_limits} sel={v.content_limits} label="content limits" on={id => up(i, { content_limits: toggle(v.content_limits, id) })} /></div>
            <div className="grid grid-cols-2 gap-3 text-sm">
              <label>Max runtime<select className="input" value={v.max_runtime ?? ''} onChange={e => up(i, { max_runtime: e.target.value ? +e.target.value : null })}><option value="">Any</option>{[100, 120, 150, 180].map(x => <option key={x} value={x}>{x} min</option>)}</select></label>
              <label>Intensity I like: {v.intensity_pref}/5<input type="range" min={1} max={5} className="w-full accent-[var(--c-ember)]" value={v.intensity_pref} onChange={e => up(i, { intensity_pref: +e.target.value })} /></label></div>
          </section>))}
      </div>
      <div className="flex flex-wrap gap-2">
        {viewers.length < 6 && <button className="btn" onClick={() => setViewers([...viewers, blank('Viewer ' + (viewers.length + 1))])} data-testid="add-viewer"><Plus size={14} /> Add viewer</button>}
        <button className="btn btn-primary" disabled={busy} onClick={() => run()} data-testid="find-match">Find a film for all of us</button>
      </div>
      {err && <p className="text-bad" role="alert">{err}</p>}
      {res && <section aria-label="Group results" data-testid="match-results" className="space-y-4">
        <p className="text-sm text-mute">{res.candidates} films survive everyone's hard limits ({res.excluded_count} excluded). {res.method}</p>
        {res.message && <p className="panel p-4 text-bad">{res.message}</p>}
        <div className="grid gap-4 md:grid-cols-2">{res.results.map((r: any, idx: number) => {
          const f = res.films[r.id]; const m = f.movie
          return <article key={r.id} className="panel flex gap-3 p-3" data-testid="match-card" data-movie-id={r.id}>
            <Link to={`/movie/${r.id}`} className="block w-[92px] shrink-0"><Poster m={m} /></Link>
            <div className="min-w-0 flex-1 space-y-1.5">
              <h3 className="text-lg leading-tight">{idx + 1}. {m.title} <span className="text-sm text-mute">{m.year}</span></h3>
              <div className="text-xs text-mute">group score {r.score.toFixed(2)} = 0.5·min {r.min_utility.toFixed(2)} + 0.35·mean {r.mean_utility.toFixed(2)} + 0.15·shared {r.shared}</div>
              <ul className="space-y-1 text-xs">{r.per_viewer.map((p: any, k: number) => <li key={p.name}><b>{p.name}</b> {Math.round(p.utility * 100)}% — <span className="text-mute">{p.why.join('; ')}</span>
                <button className="ml-1 text-amber underline" onClick={() => refuse(k, r.id)} aria-label={`${p.name} refuses ${m.title}`}>refuse</button></li>)}</ul>
              <p className="text-xs text-amber">{r.fairness_note}</p>
              <div className="flex flex-wrap gap-1.5"><TrailerButton m={m} small /><button className="btn !min-h-8 !px-2.5 !text-xs" onClick={() => toggleShortlist(r.id)} aria-pressed={shortlist.includes(r.id)}>{shortlist.includes(r.id) ? 'Shortlisted' : 'Shortlist'}</button></div>
              <div className="flex flex-wrap items-center gap-2 border-t border-line pt-1.5 text-xs"><Vote size={12} /> approve:{viewers.map(v => <label key={v.name} className="flex items-center gap-1"><input type="checkbox" className="accent-[var(--c-ember)]" checked={(votes[v.name] || []).includes(r.id)} onChange={() => setVotes(o => ({ ...o, [v.name]: toggle(o[v.name] || [], r.id) }))} data-testid={`vote-${v.name}-${r.id}`} />{v.name}</label>)}</div>
            </div></article>
        })}</div>
        {res.results.length > 0 && <div><button className="btn btn-primary" onClick={reveal} data-testid="reveal-winner"><Crown size={14} /> Count the votes</button>
          {win?.winner && <p className="mt-3 panel p-4 font-display text-xl" data-testid="winner">Tonight's film: {res.films[win.winner].movie.title} <span className="text-sm text-mute">({win.counts[win.winner]} approval(s){win.tie_broken ? ', tie broken by the fairness score' : ''})</span></p>}
          {win && !win.winner && <p className="mt-3 text-mute">No approvals yet.</p>}</div>}
      </section>}
    </div>
  )
}

function Showdown() {
  const { shortlist, toggleShortlist } = useApp()
  const [d, setD] = useState<any>(null); const [err, setErr] = useState('')
  const [voters, setVoters] = useState<string[]>(() => JSON.parse(localStorage.getItem('cm_voters') || '["Me","Friend"]'))
  const [votes, setVotes] = useState<Record<string, string>>({}); const [win, setWin] = useState<any>(null)
  const ids = useMemo(() => shortlist.slice(0, 3).join(','), [shortlist])
  useEffect(() => { setD(null); setWin(null); setVotes({}); setErr(''); if (shortlist.length >= 2) api(`/showdown?ids=${ids}`).then(setD).catch(e => setErr(e.message)) }, [ids])  // eslint-disable-line
  const reveal = async () => {
    const t = await api('/matchmaker/tally', { method: 'POST', body: { votes: Object.fromEntries(Object.entries(votes).map(([k, v]) => [k, [v]])), group_scores: {} } }); setWin(t)
  }
  if (shortlist.length < 2) return <div className="panel p-6" data-testid="showdown-empty"><h2 className="text-2xl">Shortlist two or three films first</h2><p className="mt-1 text-mute">Use “Shortlist” on any pick (Tonight, Library, a film page or the trailer theatre). You have {shortlist.length}. <Link className="text-amber underline" to="/">Back to tonight's picks</Link></p></div>
  if (err) return <p className="text-bad">{err}</p>
  if (!d) return <div className="skeleton h-96" />
  const films = d.films
  return (
    <div className="space-y-5" data-testid="showdown">
      <div className={`grid gap-4 ${films.length === 3 ? 'lg:grid-cols-3' : 'md:grid-cols-2'}`}>{films.map((f: any, i: number) => { const m = f.movie
        return <article key={m.id} className={`panel space-y-3 p-4 ${win?.winner === m.id ? 'ring-4 ring-ember' : ''}`} data-testid="showdown-film" data-movie-id={m.id}>
          <div className="flex gap-3"><div className="w-[110px] shrink-0"><Poster m={m} /></div><div><h2 className="text-xl leading-tight">{m.title}</h2><div className="text-xs text-mute">{m.year} · {m.runtime_min} min (est.) · {m.genres.join(', ')}</div><p className="mt-1 text-sm">{m.synopsis}</p></div></div>
          <DNAChart dna={f.dna} other={films[(i + 1) % films.length].dna} otherName={films[(i + 1) % films.length].movie.title} name={m.title} size={220} />
          <RatingsPanel media={f.media as Media} m={m} />
          <div className="flex flex-wrap gap-2"><TrailerButton m={m} /><button className="btn" onClick={() => toggleShortlist(m.id)}>Remove</button></div>
          {win?.winner === m.id && <div className="curtain rounded-lg p-3 text-center font-display text-xl text-[#fff6e8]" data-testid="showdown-winner">Winner · {win.counts[m.id]} vote(s)</div>}
        </article> })}</div>
      <section className="panel p-4" aria-label="Voting"><h2 className="text-xl">Cast your votes</h2><p className="text-sm text-mute">Each viewer picks one film after watching the trailers. {d.closest_pair && `Closest in DNA: ${films.filter((f: any) => d.closest_pair.includes(f.movie.id)).map((f: any) => f.movie.title).join(' & ')}.`}</p>
        <div className="mt-3 space-y-2">{voters.map(v => <div key={v} className="flex flex-wrap items-center gap-2 text-sm"><b className="w-20">{v}</b>{films.map((f: any) => <button key={f.movie.id} className="chip chip-btn" aria-pressed={votes[v] === f.movie.id} onClick={() => setVotes(o => ({ ...o, [v]: f.movie.id }))} data-testid={`sd-vote-${v}-${f.movie.id}`}>{f.movie.title}</button>)}</div>)}</div>
        <div className="mt-3 flex gap-2"><button className="btn" onClick={() => { const n = prompt('Viewer name'); if (n) { const nv = [...voters, n.slice(0, 20)]; setVoters(nv); localStorage.setItem('cm_voters', JSON.stringify(nv)) } }}><Plus size={14} /> Add voter</button>
          <button className="btn btn-primary" onClick={reveal} disabled={!Object.keys(votes).length} data-testid="sd-reveal">Reveal the winner</button></div></section>
    </div>
  )
}
