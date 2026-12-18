import { useEffect, useState } from 'react'
import { X } from 'lucide-react'
import { api, Movie } from '../api'
import { useApp } from '../state'
import Poster from '../components/Poster'

export default function Compare() {
  const { tray, toggleTray, clearTray, profileId, version } = useApp()
  const [all, setAll] = useState<Movie[]>([]); const [q, setQ] = useState(''); const [data, setData] = useState<any>(null); const [err, setErr] = useState('')
  useEffect(() => { api<Movie[]>('/movies?limit=500').then(setAll) }, [])
  useEffect(() => {
    setErr('')
    if (tray.length < 2) { setData(null); return }
    api(`/compare?ids=${tray.join(',')}&profile_id=${profileId}`).then(setData).catch(e => setErr(e.message))
  }, [tray.join(','), profileId, version])
  const results = q.length > 0 ? all.filter(m => m.title.toLowerCase().includes(q.toLowerCase()) && !tray.includes(m.id)).slice(0, 6) : []
  return (
    <div className="space-y-6">
      <div><h1 className="text-3xl">Compare</h1><p className="text-sm text-mute">Pick two or three films. Unknown values are shown as “unknown”; runtimes, moods and intensity are editorial estimates.</p></div>
      <div className="panel p-4">
        <div className="flex flex-wrap items-center gap-2">
          {tray.map(id => { const m = all.find(x => x.id === id); return <span key={id} className="chip chip-on !py-1.5" data-testid="tray-item">{m?.title || id}<button aria-label={`Remove ${m?.title}`} onClick={() => toggleTray(id)}><X size={13} /></button></span> })}
          {tray.length < 3 && <div className="relative min-w-[220px] flex-1"><label className="sr-only" htmlFor="cmp-search">Add a film to compare</label>
            <input id="cmp-search" data-testid="compare-search" className="input" placeholder="Search a film to add…" value={q} onChange={e => setQ(e.target.value)} />
            {results.length > 0 && <ul className="absolute z-20 mt-1 w-full overflow-hidden rounded-lg border border-line bg-panel shadow-xl">{results.map(m => <li key={m.id}><button className="w-full px-3 py-2 text-left text-sm hover:bg-panel2" onClick={() => { toggleTray(m.id); setQ('') }}>{m.title} <span className="text-mute">({m.year})</span></button></li>)}</ul>}</div>}
          {tray.length > 0 && <button className="btn" onClick={clearTray}>Clear</button>}
        </div>
      </div>
      {err && <div className="text-bad">{err}</div>}
      {!data && !err && <div className="panel p-10 text-center text-mute">{tray.length === 0 ? 'Add films with the compare button on any card, or search above.' : 'Add one more film to compare.'}</div>}
      {data && (
        <div className="space-y-5" data-testid="compare-result">
          <div className="panel overflow-x-auto p-3"><table><thead><tr><th></th>{data.movies.map((m: Movie) => <th key={m.id} className="min-w-[180px]"><div className="mb-2 w-24"><Poster m={m} /></div><span className="font-display text-base text-text">{m.title}</span></th>)}</tr></thead>
            <tbody>{data.rows.map((r: any) => <tr key={r.field}><td className="text-mute">{r.field}</td>{r.values.map((v: any, i: number) => <td key={i} className={v === 'unknown' ? 'text-mute italic' : ''}>{String(v)}</td>)}</tr>)}</tbody></table></div>
          <div className="grid gap-5 md:grid-cols-2">
            <div className="panel p-4"><h2 className="mb-2 text-xl">How they differ</h2><ul className="list-disc space-y-1 pl-5 text-sm text-mute">{data.notes.map((n: string, i: number) => <li key={i}>{n}</li>)}</ul>
              <div className="label mb-1 mt-4">Embedding similarity (cosine)</div>{data.similarity.map((s: any, i: number) => <div key={i} className="text-sm">{s.a} ↔ {s.b}: <span className="text-amber">{s.cosine}</span></div>)}</div>
            <div className="panel p-4"><h2 className="mb-2 text-xl">Fit with your taste profile</h2>{data.fit.map((f: any) => <div key={f.movie_id} className="mb-2 text-sm"><b className="font-medium">{f.title}</b><ul className="list-disc pl-5 text-mute">{f.points.map((p: string, i: number) => <li key={i}>{p}</li>)}</ul></div>)}</div>
          </div>
          <p className="text-xs text-mute">{data.disclaimer}</p>
        </div>)}
    </div>
  )
}
