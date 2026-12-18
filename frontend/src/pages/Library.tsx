import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api, Movie } from '../api'
import { useApp } from '../state'
import { MiniCard } from '../components/MovieCard'

export default function LibraryPage() {
  const { profileId, version, meta } = useApp()
  const [sp, setSp] = useSearchParams()
  const [movies, setMovies] = useState<Movie[] | null>(null); const [err, setErr] = useState('')
  const f = { q: sp.get('q') || '', genre: sp.get('genre') || '', language: sp.get('language') || '', mood: sp.get('mood') || '', max_runtime: sp.get('max_runtime') || '', sort: sp.get('sort') || 'title' }
  const set = (k: string, v: string) => { const n = new URLSearchParams(sp); v ? n.set(k, v) : n.delete(k); setSp(n, { replace: true }) }
  useEffect(() => {
    setMovies(null)
    const qs = new URLSearchParams({ ...(Object.fromEntries(Object.entries(f).filter(([, v]) => v)) as any), profile_id: profileId, limit: '500' })
    const t = setTimeout(() => api<Movie[]>('/movies?' + qs).then(setMovies).catch(e => setErr(e.message)), 150)
    return () => clearTimeout(t)
  }, [sp.toString(), profileId, version])
  return (
    <div>
      <h1 className="mb-1 text-3xl">Library</h1>
      <p className="mb-4 text-sm text-mute">The complete knowledge base the agent can recommend from. Nothing outside it is ever suggested.</p>
      <div className="panel mb-5 grid gap-3 p-3 sm:grid-cols-2 lg:grid-cols-6">
        <label className="lg:col-span-2"><span className="label">Search title, cast, theme</span><input data-testid="lib-search" className="input mt-1" value={f.q} onChange={e => set('q', e.target.value)} maxLength={100} placeholder="e.g. Hanks, heist, wormhole" /></label>
        <Sel label="Genre" v={f.genre} on={v => set('genre', v)} opts={meta?.genres || []} />
        <Sel label="Language" v={f.language} on={v => set('language', v)} opts={meta?.languages || []} />
        <Sel label="Mood (editorial)" v={f.mood} on={v => set('mood', v)} opts={meta?.moods || []} />
        <label><span className="label">Max runtime (est.)</span>
          <select className="input mt-1" value={f.max_runtime} onChange={e => set('max_runtime', e.target.value)}><option value="">Any</option>{[90, 100, 120, 150].map(r => <option key={r} value={r}>{r} min</option>)}</select></label>
        <label><span className="label">Sort</span><select className="input mt-1" value={f.sort} onChange={e => set('sort', e.target.value)}>{['title', 'year', 'runtime', 'rating'].map(s => <option key={s}>{s}</option>)}</select></label>
      </div>
      {err && <div className="text-bad">{err}</div>}
      {movies === null ? <div className="grid grid-cols-2 gap-4 sm:grid-cols-4 lg:grid-cols-6">{Array.from({ length: 12 }).map((_, i) => <div key={i} className="skeleton h-64" />)}</div>
        : movies.length === 0 ? <div className="panel p-10 text-center text-mute">No films match these filters. <button className="text-amber underline" onClick={() => setSp({})}>Clear filters</button></div>
          : <><div className="mb-3 text-sm text-mute" data-testid="lib-count">{movies.length} film{movies.length === 1 ? '' : 's'}</div>
            <div className="grid grid-cols-[repeat(auto-fill,minmax(150px,1fr))] gap-x-4 gap-y-6">{movies.map(m => <MiniCard key={m.id} m={m} />)}</div></>}
    </div>
  )
}
function Sel({ label, v, on, opts }: { label: string; v: string; on: (v: string) => void; opts: string[] }) {
  return <label><span className="label">{label}</span><select className="input mt-1" value={v} onChange={e => on(e.target.value)}><option value="">Any</option>{opts.map(o => <option key={o}>{o}</option>)}</select></label>
}
