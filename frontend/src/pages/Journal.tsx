import { useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Trash2 } from 'lucide-react'
import { api, Movie, Options } from '../api'
import { useApp } from '../state'
import Poster from '../components/Poster'

const today = () => new Date().toISOString().slice(0, 10)
const lab = (o: Options | null, id: string) => o?.aftertaste.find(a => a.id === id)?.label || id

export default function Journal() {
  const { profileId, bump, toast } = useApp(); const [sp] = useSearchParams()
  const [opts, setOpts] = useState<Options | null>(null); const [movies, setMovies] = useState<Movie[]>([]); const [entries, setEntries] = useState<any[]>([]); const [sum, setSum] = useState<any>(null)
  const [f, setF] = useState({ movie_id: sp.get('movie') || '', watched_on: today(), rating: 0, feelings: [] as string[], note: '', reflection: '', collections: '' })
  const [last, setLast] = useState<any>(null); const [err, setErr] = useState('')
  const load = () => { api(`/journal?profile_id=${profileId}`).then(setEntries); api(`/journal/summary?profile_id=${profileId}&year=${new Date().getFullYear()}`).then(setSum) }
  useEffect(() => { api<Options>('/onboarding/options').then(setOpts); api<Movie[]>(`/movies?limit=200&profile_id=${profileId}`).then(setMovies) }, [profileId])
  useEffect(load, [profileId])  // eslint-disable-line
  const save = async (e: React.FormEvent) => {
    e.preventDefault(); setErr('')
    if (!f.movie_id) { setErr('Choose a film first.'); return }
    try {
      const r = await api('/journal', { method: 'POST', body: { profile_id: profileId, movie_id: f.movie_id, watched_on: f.watched_on, rating: f.rating || null, feelings: f.feelings, note: f.note, reflection: f.reflection, collections: f.collections.split(',').map(s => s.trim()).filter(Boolean).slice(0, 8) } })
      setLast({ ...r.aftertaste, id: f.movie_id }); toast('Saved to your journal'); bump(); load(); setF({ ...f, rating: 0, feelings: [], note: '', reflection: '', collections: '' })
    } catch (x: any) { setErr(x.message) }
  }
  const byMovie = useMemo(() => Object.fromEntries(movies.map(m => [m.id, m])), [movies])
  const month = new Date().toISOString().slice(0, 7); const days = new Date(+month.slice(0, 4), +month.slice(5), 0).getDate(); const first = new Date(month + '-01').getDay()
  const cal: Record<string, string[]> = {}; entries.forEach(e => { if (e.watched_on.startsWith(month)) (cal[e.watched_on] ||= []).push(e.title) })
  return (
    <div className="space-y-8 page-in">
      <header><div className="hand text-2xl">your scrapbook</div><h1 className="text-3xl sm:text-4xl">Movie journal</h1><p className="mt-1 max-w-[62ch] text-mute">What you log here is the strongest signal the curator has: ratings and the aftertaste you actually felt change future picks.</p></header>
      <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
        <form onSubmit={save} className="panel space-y-4 p-5" data-testid="journal-form" aria-label="Log a film">
          <h2 className="text-xl">Log a film</h2>
          <div className="grid gap-3 sm:grid-cols-[1fr_160px]">
            <label className="text-sm">Film<select className="input" value={f.movie_id} onChange={e => setF({ ...f, movie_id: e.target.value })} data-testid="j-movie"><option value="">Choose…</option>{movies.map(m => <option key={m.id} value={m.id}>{m.title} ({m.year})</option>)}</select></label>
            <label className="text-sm">Watched on<input type="date" className="input" value={f.watched_on} max={today()} onChange={e => setF({ ...f, watched_on: e.target.value })} /></label></div>
          <div><div className="label mb-1">Rating</div><div role="radiogroup" aria-label="Rating" className="flex gap-1">{[1, 2, 3, 4, 5].map(n => <button type="button" key={n} role="radio" aria-checked={f.rating === n} aria-label={`${n} of 5`} className="text-2xl leading-none" style={{ color: n <= f.rating ? 'var(--c-ember)' : 'var(--c-line)' }} onClick={() => setF({ ...f, rating: f.rating === n ? 0 : n })} data-testid={`rate-${n}`}>★</button>)}</div></div>
          <div><div className="label mb-1">How did it leave you feeling? (your aftertaste)</div><div className="flex flex-wrap gap-2" role="group" aria-label="Aftertaste">{opts?.aftertaste.map(a => <button type="button" key={a.id} className="chip chip-btn" aria-pressed={f.feelings.includes(a.id)} onClick={() => setF({ ...f, feelings: f.feelings.includes(a.id) ? f.feelings.filter(x => x !== a.id) : [...f.feelings, a.id] })} data-testid={`feel-${a.id}`}>{a.label}</button>)}</div></div>
          <label className="block text-sm">A quick note<input className="input" maxLength={500} value={f.note} onChange={e => setF({ ...f, note: e.target.value })} /></label>
          <label className="block text-sm">Reflection<textarea className="input min-h-20" maxLength={2000} value={f.reflection} onChange={e => setF({ ...f, reflection: e.target.value })} /></label>
          <label className="block text-sm">Collections (comma separated)<input className="input" value={f.collections} onChange={e => setF({ ...f, collections: e.target.value })} placeholder="rainy Sundays, with mum" /></label>
          {err && <p className="text-bad" role="alert">{err}</p>}
          <button className="btn btn-primary" type="submit" data-testid="j-save">Save to journal</button>
        </form>
        <div className="space-y-4">
          {last && <section className="panel space-y-2 p-4" data-testid="aftertaste-compare" aria-label="Aftertaste comparison"><h2 className="text-lg">Aftertaste, three views</h2>
            <div className="text-sm"><span className="tag-sim">editorial estimate</span> {last.editorial_estimate.map((x: string) => lab(opts, x)).join(', ') || 'none'}</div>
            <div className="text-sm"><span className="tag-sim">your feedback</span> {last.your_feedback.map((x: string) => lab(opts, x)).join(', ') || 'none'}</div>
            <div className="text-sm"><span className="tag-sim">interpretation</span> {last.interpretation} <span className="text-xs text-mute">({last.interpretation_source})</span></div></section>}
          <section className="panel p-4" aria-label={`Calendar ${month}`}><h2 className="mb-2 text-lg">{new Date(month + '-01').toLocaleString('en', { month: 'long', year: 'numeric' })}</h2>
            <div className="grid grid-cols-7 gap-1 text-center text-xs" data-testid="calendar">{'SMTWTFS'.split('').map((d, i) => <div key={i} className="text-mute">{d}</div>)}
              {Array.from({ length: first }).map((_, i) => <div key={'e' + i} />)}
              {Array.from({ length: days }, (_, i) => { const d = `${month}-${String(i + 1).padStart(2, '0')}`; const has = cal[d]; return <div key={d} title={has?.join(', ')} className={`rounded-md py-1 ${has ? 'bg-ember text-[var(--on-ember)]' : 'bg-panel2'}`} data-has={has ? '1' : '0'}>{i + 1}</div> })}</div></section>
          {sum && <section className="panel space-y-2 p-4" data-testid="year-summary"><h2 className="text-lg">{sum.year} so far</h2>
            <p className="text-sm">{sum.total} film{sum.total === 1 ? '' : 's'} logged · {Math.round(sum.minutes / 60)} h (est.) {sum.avg_rating ? `· average ★ ${sum.avg_rating}` : ''}</p>
            {sum.top_feelings.length > 0 && <p className="text-sm text-mute">Most felt: {sum.top_feelings.map(([k, n]: [string, number]) => `${lab(opts, k)} ×${n}`).join(', ')}</p>}
            {sum.top_genres.length > 0 && <p className="text-sm text-mute">Top genres: {sum.top_genres.map(([k, n]: [string, number]) => `${k} ×${n}`).join(', ')}</p>}
            {Object.keys(sum.taste_evolution).length > 0 && <div><div className="label mb-1">Taste evolution (avg DNA of films watched)</div>{Object.entries(sum.taste_evolution).map(([mth, d]: [string, any]) => <div key={mth} className="flex items-center gap-2 text-xs"><span className="w-14 text-mute">{mth}</span>{['comfort', 'humour', 'suspense', 'emotional_intensity'].map(k => <span key={k} className="flex flex-1 items-center gap-1" title={`${k.replace('_', ' ')} ${d[k]}`}><span className="h-2 rounded bg-ember" style={{ width: `${d[k] * 100}%` }} /></span>)}</div>)}<div className="text-[10px] text-mute">bars: comfort · humour · suspense · emotional intensity (editorial estimates)</div></div>}</section>}
        </div>
      </div>
      <section aria-label="Scrapbook"><h2 className="mb-3 text-2xl">Scrapbook</h2>
        {entries.length === 0 && <p className="panel p-5 text-mute" data-testid="journal-empty">Nothing here yet. After you watch something, log it above — the curator will remember how it left you feeling.</p>}
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3" data-testid="scrapbook">{entries.map((e, i) => { const m = byMovie[e.movie_id]
          return <article key={e.id} className="panel p-3" style={{ transform: `rotate(${(i % 3 - 1) * 0.8}deg)`, borderTop: `6px solid ${e.dna_color}` }} data-testid="journal-entry" data-movie-id={e.movie_id}>
            <div className="flex gap-3">{m && <div className="w-[80px] shrink-0"><Poster m={m} /></div>}<div className="min-w-0"><h3 className="text-lg leading-tight"><Link to={`/movie/${e.movie_id}`}>{e.title}</Link></h3><div className="text-xs text-mute">{e.watched_on}{e.rating ? ` · ${'★'.repeat(e.rating)}` : ''}</div>
              <div className="mt-1 flex flex-wrap gap-1">{e.feelings.map((x: string) => <span key={x} className="chip !py-0">{lab(opts, x)}</span>)}</div></div></div>
            {(e.note || e.reflection) && <p className="hand mt-2 text-lg leading-snug">{e.note} {e.reflection}</p>}
            {e.collections.length > 0 && <div className="mt-1 text-xs text-mute">{e.collections.map((c: string) => '#' + c).join(' ')}</div>}
            <button className="mt-2 text-xs text-mute underline" onClick={async () => { await api(`/journal/${e.id}?profile_id=${profileId}`, { method: 'DELETE' }); load(); bump() }} aria-label={`Delete journal entry for ${e.title}`}><Trash2 size={11} className="inline" /> remove</button></article> })}</div></section>
    </div>
  )
}
