import { FormEvent, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight } from 'lucide-react'
import { api, Movie } from '../api'
import { useApp } from '../state'
import { MiniCard } from '../components/MovieCard'

const SHELVES = [{ mood: 'hopeful', title: 'Hopeful' }, { mood: 'mind-bending', title: 'Mind-bending' }, { mood: 'comforting', title: 'Comforting' }, { mood: 'tense', title: 'Edge of the seat' }]
const PROMPTS = ['Something like Interstellar, but more hopeful', 'A funny animated movie under 100 minutes for the family', 'Dark Korean thriller', 'Movies with Tom Hanks']

export default function Discover() {
  const { profileId, version, status, meta } = useApp()
  const nav = useNavigate(); const [q, setQ] = useState('')
  const [shelves, setShelves] = useState<Record<string, Movie[]>>({}); const [err, setErr] = useState('')
  useEffect(() => {
    Promise.all(SHELVES.map(s => api<Movie[]>(`/movies?mood=${s.mood}&sort=year&limit=12&profile_id=${profileId}`).then(r => [s.mood, r] as const)))
      .then(rs => setShelves(Object.fromEntries(rs))).catch(e => setErr(e.message))
  }, [profileId, version])
  const go = (e: FormEvent) => { e.preventDefault(); if (q.trim()) nav('/studio?q=' + encodeURIComponent(q)) }
  return (
    <div className="space-y-10">
      <section className="relative overflow-hidden rounded-2xl border border-line p-6 sm:p-10">
        <div className="absolute inset-0 opacity-60" style={{ background: 'radial-gradient(600px 300px at 80% 0%, color-mix(in srgb, var(--c-amber) 25%, transparent), transparent 70%)' }} aria-hidden />
        <div className="relative max-w-[720px]">
          <div className="label mb-3">Agentic retrieval-augmented discovery</div>
          <h1 className="text-4xl leading-[1.05] sm:text-6xl">Find the film for tonight, <em className="text-amber">and see exactly why.</em></h1>
          <p className="mt-4 text-lg text-mute">CineMind plans its own searches over {status?.dataset.movies ?? '100+'} films, applies your hard limits as filters, ranks with a transparent hybrid score and verifies every pick against its knowledge base.</p>
          <form onSubmit={go} className="mt-6 flex gap-2">
            <label htmlFor="hero-q" className="sr-only">Describe what you want to watch</label>
            <input id="hero-q" data-testid="hero-input" className="input !min-h-12 text-base" placeholder="Describe a mood, a film you like, a runtime…" value={q} onChange={e => setQ(e.target.value)} maxLength={500} />
            <button className="btn btn-primary" type="submit">Ask <ArrowRight size={15} /></button>
          </form>
          <div className="mt-4 flex flex-wrap gap-2">{PROMPTS.map(p => <Link key={p} to={'/studio?q=' + encodeURIComponent(p)} className="chip hover:border-ember hover:text-text">{p}</Link>)}</div>
        </div>
      </section>
      {err && <div className="rounded-lg border border-bad p-3 text-sm text-bad">Could not reach the API: {err}. Is the backend running on port 8103?</div>}
      {SHELVES.map(s => (
        <section key={s.mood} aria-label={s.title}>
          <div className="mb-3 flex items-baseline justify-between"><h2 className="text-2xl">{s.title}</h2><Link className="text-sm text-amber hover:underline" to={`/library?mood=${s.mood}`}>See all</Link></div>
          <div className="scroll-x">{(shelves[s.mood] || Array.from({ length: 6 })).map((m: any, i) => m ? <MiniCard key={m.id} m={m} /> : <div key={i} className="skeleton h-[270px] w-[150px]" />)}</div>
        </section>
      ))}
      {meta && <p className="text-xs text-mute">Moods, runtimes and content descriptors are editorial approximations. Ratings (*) are approximate demo values from the original workshop notebook.</p>}
    </div>
  )
}
