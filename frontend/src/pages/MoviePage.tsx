import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { BookOpen, ExternalLink } from 'lucide-react'
import { api, DNA, Movie, Options } from '../api'
import { useApp } from '../state'
import { useMedia } from '../media'
import Poster from '../components/Poster'
import DNAChart from '../components/DNAChart'
import RatingsPanel from '../components/RatingsPanel'
import { Meta, MiniCard, StateButtons } from '../components/MovieCard'
import { CuratorActions, TmdbNotice, TrailerButton } from '../components/FilmBits'

export default function MoviePage() {
  const { id } = useParams(); const { profileId, version } = useApp()
  const [d, setD] = useState<{ movie: Movie; similar: { movie: Movie; cosine: number }[] } | null>(null); const [err, setErr] = useState('')
  const [dna, setDna] = useState<DNA | null>(null); const [af, setAf] = useState<any>(null); const [opts, setOpts] = useState<Options | null>(null)
  const { media, loading } = useMedia(id, true)
  useEffect(() => { setD(null); setErr(''); api(`/movies/${id}?profile_id=${profileId}`).then(setD).catch(e => setErr(e.message)) }, [id, profileId, version])
  useEffect(() => { api(`/dna?ids=${id}`).then(r => setDna(r.films[0])).catch(() => setDna(null)); api(`/aftertaste/${id}?profile_id=${profileId}`).then(setAf).catch(() => {}); api<Options>('/onboarding/options').then(setOpts) }, [id, profileId, version])
  if (err) return <div className="py-16 text-center text-mute">{err.startsWith('404') ? 'That film is not in the knowledge base.' : err} <Link to="/library" className="text-amber">Back to Library</Link></div>
  if (!d) return <div className="grid gap-6 md:grid-cols-[260px_1fr]"><div className="skeleton h-96" /><div className="skeleton h-96" /></div>
  const m = d.movie; const L = (k: string) => opts?.aftertaste.find(a => a.id === k)?.label || k
  return (
    <div className="grid grid-cols-1 gap-8 page-in md:grid-cols-[260px_minmax(0,1fr)]">
      <div className="space-y-3"><Poster m={m} priority />
        {media?.poster ? <p className="text-xs text-mute">Poster via TMDB · {media.source_label || (media.served_from === 'live' ? 'live' : 'cached')}</p> : <p className="text-xs text-mute" data-testid="poster-note">No real poster: {media?.state === 'not_configured' ? 'TMDB is not configured (see Setup).' : media?.reason || 'looking…'} The card above is a stylised placeholder, not the official poster.</p>}
        <TrailerButton m={m} /></div>
      <div className="space-y-5">
        <div><h1 className="text-4xl">{m.title}</h1><Meta m={m} /></div>
        <div className="flex flex-wrap gap-1.5">{m.genres.map(g => <span className="chip chip-on" key={g}>{g}</span>)}</div>
        <p className="max-w-[65ch] text-lg leading-relaxed">{m.synopsis}</p>
        <div className="flex flex-wrap items-center gap-3"><CuratorActions m={m} /><StateButtons m={m} /><Link to={`/journal?movie=${m.id}`} className="btn" data-testid="log-journal"><BookOpen size={14} /> Log in journal</Link></div>
        <div className="grid gap-5 lg:grid-cols-[1fr_260px]">
          <RatingsPanel media={media} m={m} loading={loading} />
          {dna && <div className="panel p-3"><div className="label mb-1">Cinematic DNA</div><DNAChart dna={dna} name={m.title} size={240} /></div>}
        </div>
        <section className="panel space-y-1.5 p-4" aria-label="Aftertaste" data-testid="aftertaste"><h2 className="text-lg">Aftertaste</h2>
          <div className="text-sm"><span className="tag-sim">editorial estimate</span> {af?.editorial_estimate?.map(L).join(', ') || 'none'}</div>
          {af?.entries?.length ? af.entries.map((e: any) => <div key={e.id} className="text-sm"><span className="tag-sim">your feedback · {e.watched_on}</span> {e.your_feedback.map(L).join(', ') || 'none'} <span className="block text-xs text-mute">Interpretation ({e.interpretation_source}): {e.interpretation}</span></div>) : <div className="text-sm text-mute">No feedback from you yet — log it in the journal after watching.</div>}</section>
        <section className="panel p-4" aria-label="Where to watch"><h2 className="text-lg">Where to watch & other pages</h2><p className="text-sm text-mute">Streaming availability is not provided (no legitimate free source is configured). These are plain links to other sites; nothing is scraped.</p>
          <div className="mt-2 flex flex-wrap gap-2">{media && (['letterboxd', 'imdb', 'justwatch', 'tmdb'] as const).filter(k => media.links[k].url).map(k => <a key={k} className="btn" href={media.links[k].url!} target="_blank" rel="noopener noreferrer" data-testid={`link-${k}`}>{media.links[k].label}{!media.links[k].exact && k !== 'justwatch' ? ' (search)' : ''} <ExternalLink size={12} /></a>)}</div></section>
        <dl className="grid gap-x-8 gap-y-3 text-sm sm:grid-cols-2">
          <div><dt className="label">Cast</dt><dd>{m.cast.join(', ')}</dd></div>
          <div><dt className="label">Language</dt><dd>{m.language || 'unknown'}</dd></div>
          <div><dt className="label">Runtime</dt><dd>{m.runtime_min ? `${m.runtime_min} min` : 'unknown'} <span className="tag-sim">unverified editorial estimate</span></dd></div>
          <div><dt className="label">Canonical id</dt><dd>{media?.canonical_id ? <>{media.canonical_id}{media.imdb_id ? ` · ${media.imdb_id}` : ''}</> : <span className="text-mute">unresolved (needs TMDB key)</span>} <span className="text-mute">· local id {m.id}</span></dd></div>
          <div><dt className="label">Mood tags</dt><dd>{m.mood.join(', ')} <span className="tag-sim">editorial</span></dd></div>
          <div><dt className="label">Intensity</dt><dd>{m.intensity ?? 'unknown'} / 5 <span className="tag-sim">editorial</span></dd></div>
          <div><dt className="label">Themes</dt><dd>{m.tags.join(', ')}</dd></div>
          <div><dt className="label">Content descriptors</dt><dd>{m.content_descriptors.length ? m.content_descriptors.join('; ') : 'none noted'} <span className="tag-sim">editorial, unverified</span></dd></div>
        </dl>
        {m.review_demo && <blockquote className="border-l-2 border-ember pl-4 text-mute">“{m.review_demo}” <span className="text-xs">(one-liner written for the original demo, not a real critic quote)</span></blockquote>}
        <p className="text-xs text-mute">Source: {m.source}</p><TmdbNotice />
      </div>
      <section className="min-w-0 md:col-span-2"><h2 className="mb-3 text-2xl">Closest in embedding space</h2>
        <div className="scroll-x">{d.similar.map(s => <div key={s.movie.id}><MiniCard m={s.movie} /><div className="mt-1 text-xs text-mute">cosine {s.cosine.toFixed(3)}</div></div>)}</div></section>
    </div>
  )
}
