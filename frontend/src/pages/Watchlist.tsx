import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, Movie } from '../api'
import { useApp } from '../state'
import { MiniCard } from '../components/MovieCard'

const TABS = [['watchlist', 'Watchlist'], ['liked', 'Liked'], ['disliked', 'Disliked'], ['watched', 'Watched']] as const
export default function Watchlist() {
  const { profileId, version, profile } = useApp()
  const [kind, setKind] = useState<string>('watchlist'); const [items, setItems] = useState<Movie[] | null>(null)
  useEffect(() => { setItems(null); api<Movie[]>(`/watchlist?profile_id=${profileId}&kind=${kind}`).then(setItems) }, [kind, profileId, version])
  return (
    <div>
      <h1 className="mb-1 text-3xl">Your shelves</h1>
      <p className="mb-4 text-sm text-mute">Stored locally in SQLite for profile “{profile?.name}”. Watched, disliked and watchlisted films are excluded from new recommendations (configurable in Taste).</p>
      <div role="tablist" className="mb-5 flex gap-2">{TABS.map(([k, l]) => <button key={k} role="tab" aria-selected={kind === k} className={`chip ${kind === k ? 'chip-on' : ''} !px-4 !py-1.5 !text-sm`} onClick={() => setKind(k)}>{l}{profile ? ` (${profile.counts[k] ?? 0})` : ''}</button>)}</div>
      {items === null ? <div className="skeleton h-64" /> : items.length === 0
        ? <div className="panel p-10 text-center text-mute" data-testid="empty-shelf">Nothing here yet. Ask the <Link className="text-amber" to="/studio">Studio</Link> for ideas, or browse the <Link className="text-amber" to="/library">Library</Link>.</div>
        : <div className="grid grid-cols-[repeat(auto-fill,minmax(150px,1fr))] gap-x-4 gap-y-6" data-testid="shelf">{items.map(m => <MiniCard key={m.id} m={m} />)}</div>}
    </div>
  )
}
