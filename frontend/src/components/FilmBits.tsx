import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Bookmark, Play, Star, ThumbsDown } from 'lucide-react'
import { Movie } from '../api'
import { useApp } from '../state'
import TrailerTheatre from './TrailerTheatre'

export function TrailerButton({ m, small = false }: { m: Movie; small?: boolean }) {
  const [open, setOpen] = useState(false)
  return <>
    <button type="button" className={`btn ${small ? '!min-h-8 !px-2.5 !text-xs' : ''}`} onClick={() => setOpen(true)} data-testid={`trailer-${m.id}`}><Play size={14} /> Trailer</button>
    {open && <TrailerTheatre m={m} onClose={() => setOpen(false)} />}
  </>
}

/** The three curator actions: save it, say it's not for you, or put it on tonight's shortlist. */
export function CuratorActions({ m, small = false }: { m: Movie; small?: boolean }) {
  const { setState, ov, shortlist, toggleShortlist } = useApp(); const st = { ...(m.state || {}), ...(ov[m.id] || {}) }
  const cls = small ? '!min-h-8 !px-2.5 !text-xs' : ''
  return (
    <div className="flex flex-wrap gap-1.5">
      <button type="button" className={`btn ${cls}`} aria-pressed={!!st.watchlist} onClick={() => setState(m, 'watchlist', !st.watchlist)} data-testid={`watchlist-${m.id}`}><Bookmark size={14} fill={st.watchlist ? 'currentColor' : 'none'} /> {st.watchlist ? 'Saved' : 'Watchlist'}</button>
      <button type="button" className={`btn ${cls}`} aria-pressed={!!st.disliked} onClick={() => setState(m, 'disliked', !st.disliked)} data-testid={`dislike-${m.id}`}><ThumbsDown size={14} /> Not my vibe</button>
      <button type="button" className={`btn ${cls}`} aria-pressed={shortlist.includes(m.id)} onClick={() => toggleShortlist(m.id)} data-testid={`shortlist-${m.id}`}><Star size={14} fill={shortlist.includes(m.id) ? 'currentColor' : 'none'} /> {shortlist.includes(m.id) ? 'Shortlisted' : 'Shortlist'}</button>
    </div>
  )
}

export function TmdbNotice() {
  return <p className="text-xs text-mute" data-testid="tmdb-notice">This product uses the TMDB API but is not endorsed or certified by TMDB. Poster, trailer and rating data, where shown, come from <a className="underline" href="https://www.themoviedb.org" target="_blank" rel="noopener noreferrer">The Movie Database (TMDB)</a> and OMDb. <Link to="/setup" className="underline">Setup</Link></p>
}
