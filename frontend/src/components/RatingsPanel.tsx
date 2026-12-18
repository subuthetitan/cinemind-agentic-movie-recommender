import { Link } from 'react-router-dom'
import { ExternalLink } from 'lucide-react'
import { Media, Movie } from '../api'

/** Ratings on their ORIGINAL scales, with provider, retrieval date and cached/live label. Missing sources are shown as unavailable, never guessed. */
export default function RatingsPanel({ media, m, loading }: { media: Media | null; m: Movie; loading?: boolean }) {
  if (!media) return <div className="panel p-4 text-sm text-mute" data-testid="ratings-panel" data-state="loading">{loading ? 'Checking ratings sources…' : 'Ratings unavailable.'}</div>
  const day = (s: string | null) => s ? s.slice(0, 10) : 'n/a'
  return (
    <section className="panel p-4" aria-label="Ratings" data-testid="ratings-panel" data-state={media.state}>
      <h3 className="text-lg">Ratings</h3>
      {media.state === 'resolved' && media.source_label && <p className="text-xs text-mute" data-testid="media-source">Media source: {media.source_label}</p>}
      {media.state === 'not_configured' && <p className="mt-1 text-sm text-mute" data-testid="ratings-unconfigured">Ratings come from licensed APIs and none is configured on this server. <Link to="/setup" className="text-amber underline">See Setup</Link> to add a free TMDB key (and an OMDb key for IMDb / Rotten Tomatoes).</p>}
      {media.state === 'error' && <p className="mt-1 text-sm text-bad">The ratings provider could not be reached ({media.reason}). Nothing was guessed.</p>}
      {media.state === 'unresolved' && <p className="mt-1 text-sm text-mute">This film could not be matched to a TMDB entry with a verified release year: {media.reason}.</p>}
      <ul className="mt-2 space-y-2">
        {media.ratings.map(r => (
          <li key={r.source} className="flex flex-wrap items-baseline justify-between gap-x-3 text-sm" data-testid="rating-row">
            <span>{r.source}</span>
            <span><b className="font-display text-xl">{r.value}</b><span className="text-mute">{r.scale === '%' ? '%' : ' ' + r.scale}</span>
              <span className="ml-2 text-xs text-mute">via {r.provider} · retrieved {day(r.retrieved)} · {r.served_from === 'live' ? 'live' : r.served_from === 'snapshot' ? 'cached snapshot' : 'cached'}</span></span>
          </li>))}
        {media.rating_placeholders.map(p => (
          <li key={p.source} className="flex flex-wrap items-baseline justify-between gap-x-3 text-sm text-mute" data-testid="rating-unavailable">
            <span>{p.source}</span>
            <span>Rating unavailable{p.url && <> · <a className="text-amber underline" href={p.url} target="_blank" rel="noopener noreferrer">open page <ExternalLink size={11} className="inline" /></a></>}{media.state !== 'not_configured' && <span className="block text-xs">{p.reason}</span>}</span>
          </li>))}
      </ul>
      {media.audience_vs_critics && <p className="mt-2 border-t border-line pt-2 text-sm" data-testid="insight">{media.audience_vs_critics}</p>}
      {m.rating != null && <p className="mt-2 border-t border-line pt-2 text-xs text-mute">Dataset demo value {m.rating.toFixed(1)}* is an approximate figure from the original workshop notebook, <b>not</b> an IMDb/Letterboxd/Rotten Tomatoes rating.</p>}
      {media.state === 'resolved' && <p className="mt-2 text-xs text-mute">{media.attribution}</p>}
    </section>
  )
}
