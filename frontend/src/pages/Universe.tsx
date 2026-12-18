import { useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, Movie } from '../api'
import { useApp } from '../state'
import { palette } from '../components/Poster'
import { StateButtons } from '../components/MovieCard'

type Node = { id: string; title: string; year: number; genres: string[]; mood: string[]; x: number; y: number; cluster: number }
const CL = ['#a8485e', '#4d7f94', '#6f78b8', '#c0728a', '#6a9a5a', '#b8932f', '#8a6a3a', '#7e2a3a', '#3f8a7a']
const W = 900, H = 560, PAD = 40

export default function Universe() {
  const { lastResult, profileId, version } = useApp()
  const [d, setD] = useState<any>(null); const [err, setErr] = useState('')
  const [sel, setSel] = useState<string | null>(null); const [hover, setHover] = useState<string | null>(null)
  const [tf, setTf] = useState({ k: 1, x: 0, y: 0 }); const [by, setBy] = useState<'cluster' | 'genre'>('cluster')
  const [movie, setMovie] = useState<Movie | null>(null)
  const drag = useRef<{ x: number; y: number } | null>(null)
  useEffect(() => { api(`/constellation?profile_id=${profileId}`).then(setD).catch(e => setErr(e.message)) }, [profileId, version])
  const [cl, setCl] = useState<number | null>(null)
  useEffect(() => { if (sel) api(`/movies/${sel}?profile_id=${profileId}`).then(r => setMovie(r.movie)); else setMovie(null) }, [sel, version, profileId])
  const rec = useMemo(() => new Set(lastResult?.response.recommendations.map(c => c.movie.id) || []), [lastResult])
  if (err) return <div className="text-bad">{err}</div>
  if (!d) return <div className="skeleton h-[560px]" />
  const nodes: Node[] = d.nodes; const px = (n: Node) => PAD + n.x * (W - 2 * PAD), py = (n: Node) => PAD + n.y * (H - 2 * PAD)
  const color = (n: Node) => by === 'cluster' ? CL[n.cluster % CL.length] : palette(n as any)[1]
  const dim = (n: Node) => cl !== null && n.cluster !== cl
  const hv = nodes.find(n => n.id === (hover || sel))
  const onWheel = (e: React.WheelEvent) => setTf(t => ({ ...t, k: Math.min(5, Math.max(0.8, t.k * (e.deltaY < 0 ? 1.12 : 0.89))) }))
  return (
    <div>
      <h1 className="mb-1 text-3xl">Taste Constellation</h1>
      <p className="mb-3 text-sm text-mute" data-testid="universe-note">{d.disclaimer} Method: {d.method}.</p>
      <div className="mb-3 flex flex-wrap items-center gap-2 text-sm">
        <span className="label">Colour by</span>{(['cluster', 'genre'] as const).map(k => <button key={k} className={`chip ${by === k ? 'chip-on' : ''}`} onClick={() => setBy(k)}>{k}</button>)}
        <button className="chip" onClick={() => setTf({ k: 1, x: 0, y: 0 })}>reset view</button>
        {rec.size > 0 && <span className="chip chip-on">ringed = your latest recommendations</span>}<span className="chip">dotted centre = you liked/watched it</span>
      </div>
      <div className="grid gap-4 lg:grid-cols-[1fr_300px]">
        <div className="panel relative overflow-hidden" style={{ touchAction: 'none' }}>
          <svg viewBox={`0 0 ${W} ${H}`} className="block h-auto w-full cursor-grab select-none" role="img" aria-label="Scatter plot of movies by embedding similarity" data-testid="universe-svg"
            onWheel={onWheel} onPointerDown={e => { drag.current = { x: e.clientX, y: e.clientY } }} onPointerUp={() => { drag.current = null }} onPointerLeave={() => { drag.current = null }}
            onPointerMove={e => { if (drag.current) { const dx = (e.clientX - drag.current.x) * (W / e.currentTarget.clientWidth), dy = (e.clientY - drag.current.y) * (W / e.currentTarget.clientWidth); drag.current = { x: e.clientX, y: e.clientY }; setTf(t => ({ ...t, x: t.x + dx, y: t.y + dy })) } }}>
            <g transform={`translate(${tf.x} ${tf.y}) scale(${tf.k})`} style={{ transformOrigin: `${W / 2}px ${H / 2}px` }}>
              {by === 'cluster' && d.clusters.map((c: any) => <text key={c.id} x={PAD + c.cx * (W - 2 * PAD)} y={PAD + c.cy * (H - 2 * PAD) - 22} textAnchor="middle" fontSize={11 / Math.sqrt(tf.k)} fill={CL[c.id % CL.length]} opacity=".75" style={{ pointerEvents: 'none' }}>{c.label}</text>)}
              {nodes.map(n => (
                <g key={n.id} tabIndex={0} role="button" aria-label={`${n.title} (${n.year})`} data-testid={`node-${n.id}`} onClick={() => setSel(n.id)} onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setSel(n.id) } }}
                  onMouseEnter={() => setHover(n.id)} onMouseLeave={() => setHover(null)} onFocus={() => setHover(n.id)} onBlur={() => setHover(null)} style={{ cursor: 'pointer' }}>
                  {rec.has(n.id) && <circle cx={px(n)} cy={py(n)} r={11 / Math.sqrt(tf.k)} fill="none" stroke="var(--c-amber)" strokeWidth={1.5} />}
                  <circle cx={px(n)} cy={py(n)} r={(sel === n.id ? 8 : 5.5) / Math.sqrt(tf.k)} fill={color(n)} stroke={sel === n.id ? 'var(--c-text)' : 'var(--c-panel)'} strokeWidth={1} opacity={dim(n) ? 0.15 : 0.95} />
                  {(n as any).mine && <circle cx={px(n)} cy={py(n)} r={2} fill="var(--c-panel)" />}
                </g>))}
              {hv && <g style={{ pointerEvents: 'none' }}><rect x={px(hv) + 10} y={py(hv) - 26} width={Math.max(90, hv.title.length * 6.6 + 14) / Math.sqrt(tf.k)} height={34 / Math.sqrt(tf.k)} rx={4} fill="var(--c-panel)" stroke="var(--c-line)" />
                <text x={px(hv) + 17 / Math.sqrt(tf.k)} y={py(hv) - 10} fontSize={12 / Math.sqrt(tf.k)} fill="var(--c-text)">{hv.title}</text><text x={px(hv) + 17 / Math.sqrt(tf.k)} y={py(hv) + 3} fontSize={10 / Math.sqrt(tf.k)} fill="var(--c-mute)">{hv.year} · {hv.genres.slice(0, 2).join('/')}</text></g>}
            </g>
          </svg>
          <div className="px-3 pb-2 text-xs text-mute">Scroll to zoom, drag to pan, click or press Enter on a point to select it.</div>
        </div>
        <aside className="panel p-4" aria-live="polite" data-testid="universe-detail">
          <div className="mb-3 border-b border-line pb-3" data-testid="clusters"><div className="label mb-1">Clusters</div><div className="flex flex-wrap gap-1.5">{d.clusters.map((c: any) => <button key={c.id} className={`chip ${cl === c.id ? 'chip-on' : ''}`} aria-pressed={cl === c.id} onClick={() => setCl(cl === c.id ? null : c.id)} data-testid={`cluster-${c.id}`}>{c.label} ({c.size})</button>)}</div>
            {d.underexplored?.length > 0 && <div className="mt-2 text-xs text-mute" data-testid="underexplored"><b className="text-text">Underexplored for you:</b> {d.underexplored.map((u: any) => <button key={u.id} className="mr-1 underline" onClick={() => setCl(u.id)}>{u.label}</button>)}</div>}
            {cl !== null && <ul className="mt-2 max-h-40 overflow-auto text-xs">{nodes.filter(n => n.cluster === cl).map(n => <li key={n.id}><button className="underline" onClick={() => setSel(n.id)}>{n.title}</button> <span className="text-mute">{n.year}</span></li>)}</ul>}</div>
          {!movie ? <p className="text-sm text-mute">Select a film to see its details and its neighbours in this map.</p> : <div className="space-y-3">
            <h2 className="text-2xl leading-tight">{movie.title}</h2><div className="text-sm text-mute">{movie.year} · {movie.genres.join(', ')}</div>
            <p className="text-sm">{movie.synopsis}</p><div className="text-xs text-mute">Mood (editorial): {movie.mood.join(', ')}</div>
            <StateButtons m={movie} /><Link to={`/movie/${movie.id}`} className="btn w-fit">Open details</Link></div>}
        </aside>
      </div>
    </div>
  )
}
