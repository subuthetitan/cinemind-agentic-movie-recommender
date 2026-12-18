import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { HelpCircle } from 'lucide-react'
import { api, Options } from '../api'
import { useApp } from '../state'
import Poster from '../components/Poster'
import { CuratorActions, TrailerButton } from '../components/FilmBits'

export default function Surprise() {
  const [tab, setTab] = useState<'mystery' | 'anti' | 'double'>('mystery'); const [opts, setOpts] = useState<Options | null>(null)
  useEffect(() => { api<Options>('/onboarding/options').then(setOpts) }, [])
  return (
    <div className="space-y-5 page-in">
      <header><div className="hand text-2xl">leave it to the curator</div><h1 className="text-3xl sm:text-4xl">Surprises & pairings</h1></header>
      <div role="tablist" className="flex flex-wrap gap-2">{([['mystery', 'Mystery Movie Night'], ['anti', 'Anti-Algorithm'], ['double', 'Double Feature']] as const).map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} aria-pressed={tab === k} className="chip chip-btn" onClick={() => setTab(k)} data-testid={`tab-${k}`}>{l}</button>)}</div>
      {opts && (tab === 'mystery' ? <Mystery opts={opts} /> : tab === 'anti' ? <Anti opts={opts} /> : <Double opts={opts} />)}
    </div>
  )
}

function Limits({ opts, sel, set, rt, setRt }: { opts: Options; sel: string[]; set: (v: string[]) => void; rt: number | null; setRt: (v: number | null) => void }) {
  return <div className="panel space-y-3 p-4"><div className="label">Hard limits</div>
    <div className="flex flex-wrap gap-1.5">{opts.content_limits.map(c => <button key={c.id} className="chip chip-btn !px-2.5 !py-1 !text-xs" aria-pressed={sel.includes(c.id)} onClick={() => set(sel.includes(c.id) ? sel.filter(x => x !== c.id) : [...sel, c.id])}>{c.label}</button>)}</div>
    <label className="block text-sm">Max runtime <select className="input !w-auto" value={rt ?? ''} onChange={e => setRt(e.target.value ? +e.target.value : null)}><option value="">Any</option>{[100, 120, 150, 180].map(x => <option key={x} value={x}>{x} min</option>)}</select></label></div>
}

function Mystery({ opts }: { opts: Options }) {
  const { profileId, toggleShortlist, shortlist } = useApp()
  const [lim, setLim] = useState<string[]>([]); const [rt, setRt] = useState<number | null>(null)
  const [s, setS] = useState<any>(null); const [clues, setClues] = useState<any[]>([]); const [film, setFilm] = useState<any>(null); const [rej, setRej] = useState<string[]>([]); const [err, setErr] = useState('')
  const start = async (reject = rej) => { setErr(''); setFilm(null); try { const r = await api('/mystery', { method: 'POST', body: { profile_id: profileId, max_runtime: rt, content_limits: lim, reject_ids: reject } }); setS(r); setClues([r.clue]) } catch (e: any) { setErr(e.message) } }
  const next = async () => { const r = await api(`/mystery/${s.id}/clue/${clues.length}`); setClues(c => [...c, r.clue]) }
  const reveal = async () => setFilm(await api(`/mystery/${s.id}/reveal`, { method: 'POST' }))
  const reject = () => { const r = [...rej, film.movie.id]; setRej(r); start(r) }
  return (
    <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
      <div className="space-y-3"><p className="text-sm text-mute">A film is chosen from everything that satisfies your limits. Clues are spoiler-free: no title, no plot, no cast.</p>
        <Limits opts={opts} sel={lim} set={setLim} rt={rt} setRt={setRt} /><button className="btn btn-primary w-full" onClick={() => start()} data-testid="mystery-start"><HelpCircle size={15} /> {s ? 'Draw another mystery' : 'Start a mystery'}</button>
        {err && <p className="text-bad" role="alert">{err}</p>}</div>
      <div className="space-y-3" data-testid="mystery">
        {!s && <div className="ticket grid min-h-[200px] place-items-center p-6 text-center text-mute">Your mystery film is waiting behind the curtain.</div>}
        {s && <ol className="space-y-2">{clues.map((c, i) => <li key={i} className="panel p-3 text-sm" data-testid="clue"><div className="label mb-0.5">Clue {i + 1}: {c.title}</div>{c.text}
          {c.kind === 'palette' && <div className="mt-2 h-10 w-24 rounded-md border border-line" style={{ background: c.color }} aria-label={`colour ${c.color}`} />}
          {c.kind === 'poster_blur' && c.poster && <div className="mt-2 w-28"><img src={c.poster.src} alt="Heavily blurred poster clue" style={{ filter: 'blur(14px)' }} className="rounded" /></div>}</li>)}</ol>}
        {s && !film && <div className="flex flex-wrap gap-2">{clues.length < s.total_clues && <button className="btn" onClick={next} data-testid="next-clue">Another clue</button>}<button className="btn btn-primary" onClick={reveal} data-testid="reveal">Reveal the film</button></div>}
        {film && <article className="panel flex gap-4 p-4" data-testid="mystery-film"><div className="w-[120px] shrink-0"><Poster m={film.movie} /></div>
          <div className="min-w-0 space-y-2"><h2 className="text-2xl">{film.movie.title} <span className="text-base text-mute">{film.movie.year}</span></h2><p className="text-sm">{film.movie.synopsis}</p>
            <div className="flex flex-wrap gap-2"><button className="btn btn-primary" onClick={() => { toggleShortlist(film.movie.id) }} aria-pressed={shortlist.includes(film.movie.id)} data-testid="accept">{shortlist.includes(film.movie.id) ? 'Accepted' : 'Accept: shortlist it'}</button><button className="btn" onClick={reject} data-testid="reject">Not tonight, draw another</button><TrailerButton m={film.movie} /></div>
            <CuratorActions m={film.movie} small /></div></article>}
      </div>
    </div>
  )
}

function Anti({ opts }: { opts: Options }) {
  const { profileId } = useApp(); const [lim, setLim] = useState<string[]>([]); const [rt, setRt] = useState<number | null>(null); const [r, setR] = useState<any>(null); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false)
  const go = async () => { setBusy(true); setErr(''); try { setR(await api('/anti-algorithm', { method: 'POST', body: { profile_id: profileId, max_runtime: rt, content_limits: lim } })) } catch (e: any) { setErr(e.message) } finally { setBusy(false) } }
  return (
    <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
      <div className="space-y-3"><p className="text-sm text-mute">The opposite of “more of the same”: films that differ from your usual decades, genres and language, while still respecting your limits.</p>
        <Limits opts={opts} sel={lim} set={setLim} rt={rt} setRt={setRt} /><button className="btn btn-primary w-full" onClick={go} disabled={busy} data-testid="anti-go">Take me somewhere new</button>{err && <p className="text-bad">{err}</p>}</div>
      <div className="space-y-3" data-testid="anti-results">{r && <><p className="text-xs text-mute">{r.formula}. {r.note}</p>
        {r.results.map((x: any) => <article key={x.id} className="panel flex gap-3 p-3" data-testid="anti-card"><Link to={`/movie/${x.id}`} className="w-[90px] shrink-0"><Poster m={x.movie} /></Link>
          <div className="min-w-0 space-y-1"><h3 className="text-lg">{x.movie.title} <span className="text-sm text-mute">{x.movie.year} · {x.movie.language}</span></h3><p className="text-sm">{x.departure}</p>
            <p className="text-xs text-mute">novelty {x.novelty.score.toFixed(2)}: decade {x.novelty.components.decade}, genre {x.novelty.components.genre}, international {x.novelty.components.international}, off-centre {x.novelty.components.off_centre}</p><CuratorActions m={x.movie} small /></div></article>)}</>}</div>
    </div>
  )
}

function Double({ opts }: { opts: Options }) {
  const { profileId } = useApp(); const [preset, setPreset] = useState('comfort'); const [budget, setBudget] = useState(260); const [lim, setLim] = useState<string[]>([]); const [r, setR] = useState<any>(null); const [err, setErr] = useState('')
  const go = async () => { setErr(''); try { setR(await api('/double-feature', { method: 'POST', body: { profile_id: profileId, preset, budget_min: budget, content_limits: lim } })) } catch (e: any) { setErr(e.message) } }
  useEffect(() => { go() }, [preset, budget])  // eslint-disable-line
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-4"><div role="radiogroup" aria-label="Preset" className="flex flex-wrap gap-2">{Object.entries(opts.presets).map(([k, l]) => <button key={k} className="chip chip-btn" role="radio" aria-checked={preset === k} aria-pressed={preset === k} onClick={() => setPreset(k)} data-testid={`preset-${k}`}>{l}</button>)}</div>
        <label className="text-sm">Time budget: <b>{budget} min</b><input type="range" min={120} max={420} step={10} value={budget} onChange={e => setBudget(+e.target.value)} className="block accent-[var(--c-ember)]" /></label></div>
      {err && <p className="text-bad">{err}</p>}
      {r?.note && <p className="panel p-4 text-mute" data-testid="double-empty">{r.note}</p>}
      <div className="grid gap-4 lg:grid-cols-3" data-testid="double-results">{r?.pairs.map((p: any, i: number) => <article key={i} className="ticket p-4" data-testid="pair">
        <div className="hand">double feature {i + 1} · {p.total_runtime} min</div>
        <div className="mt-2 flex gap-3">{p.films.map((f: any, k: number) => <div key={k} className="w-1/2"><Link to={`/movie/${f.movie.id}`}><Poster m={f.movie} /></Link><div className="mt-1 text-sm leading-tight"><span className="text-xs text-mute">{k === 0 ? 'First' : 'Then'}</span><br />{f.movie.title}</div></div>)}</div>
        <ul className="mt-3 list-disc space-y-0.5 pl-4 text-xs text-mute">{p.why.map((w: string, j: number) => <li key={j}>{w}</li>)}</ul></article>)}</div>
    </div>
  )
}
