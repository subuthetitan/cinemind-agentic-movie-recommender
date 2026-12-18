import { NavLink, Route, Routes, Link } from 'react-router-dom'
import { Provider, useApp } from './state'
import { lazy, Suspense } from 'react'
import { Clapperboard, Compass, Library as LibIcon, Bookmark, User, GitCompare, Orbit, Activity, Settings as Cog, MessageSquareText, Moon, Sun, Users, Sparkles, BookOpen, KeyRound, Film } from 'lucide-react'
import Discover from './pages/Discover'
import Tonight from './pages/Tonight'
import Setup from './pages/Setup'
const Together = lazy(() => import('./pages/Together'))
const Surprise = lazy(() => import('./pages/Surprise'))
const Journal = lazy(() => import('./pages/Journal'))
import Studio from './pages/Studio'
import LibraryPage from './pages/Library'
import MoviePage from './pages/MoviePage'
import Watchlist from './pages/Watchlist'
import Taste from './pages/Taste'
import Compare from './pages/Compare'
import Universe from './pages/Universe'
import Inspector from './pages/Inspector'
import SettingsPage from './pages/Settings'

const NAV = [
  { to: '/', label: 'Tonight', icon: Film, end: true }, { to: '/library', label: 'Library', icon: LibIcon }, { to: '/together', label: 'Together', icon: Users },
  { to: '/surprise', label: 'Surprise', icon: Sparkles }, { to: '/journal', label: 'Journal', icon: BookOpen }, { to: '/universe', label: 'Constellation', icon: Orbit },
  { to: '/studio', label: 'Studio', icon: MessageSquareText }, { to: '/watchlist', label: 'Watchlist', icon: Bookmark }, { to: '/compare', label: 'Compare', icon: GitCompare },
  { to: '/taste', label: 'Taste', icon: User }, { to: '/inspector', label: 'Inspector', icon: Activity }, { to: '/setup', label: 'Setup', icon: KeyRound }, { to: '/settings', label: 'Settings', icon: Cog },
]

function ModePill() {
  const { status } = useApp()
  if (!status) return <span className="chip">connecting...</span>
  const live = status.mode === 'live'
  return (
    <Link to="/settings" data-testid="mode-pill" title={status.live_note} className={`chip ${live ? 'chip-on' : ''}`}>
      <span className={`h-2 w-2 rounded-full ${live ? 'bg-ok' : 'bg-amber'}`} aria-hidden /> {status.label}
    </Link>
  )
}

function Shell() {
  const { toastMsg, tray, profiles, profileId, setProfileId, profile, theme, toggleTheme, shortlist } = useApp()
  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-30 border-b border-line bg-ink/90 backdrop-blur">
        <div className="mx-auto flex max-w-[1280px] flex-wrap items-center gap-x-5 gap-y-2 px-4 py-2.5">
          <Link to="/" className="flex items-center gap-2 font-display text-xl" aria-label="CineMind home"><Clapperboard className="text-ember" size={22} /> CineMind <span className="hand hidden text-base sm:inline">your film curator</span></Link>
          <nav aria-label="Main" className="order-3 -mx-1 flex w-full gap-0.5 overflow-x-auto pb-1">
            {NAV.map(n => (
              <NavLink key={n.to} to={n.to} end={n.end} className={({ isActive }) => `flex shrink-0 items-center gap-1.5 rounded-md px-2.5 py-1.5 text-sm ${isActive ? 'bg-ember/15 text-amber' : 'text-mute hover:text-text'}`}>
                <n.icon size={15} aria-hidden /> {n.label}{n.to === '/together' && shortlist.length > 0 ? <span className="ml-0.5 rounded bg-ember px-1 text-[10px] text-[var(--on-ember)]" title="Shortlisted for tonight">{shortlist.length}</span> : null}{n.to === '/compare' && tray.length > 0 ? <span className="ml-0.5 rounded bg-ember px-1 text-[10px] text-[var(--on-ember)]">{tray.length}</span> : null}
              </NavLink>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-2">
            <label className="sr-only" htmlFor="prof">Profile</label>
            <select id="prof" className="input !min-h-8 !w-auto !py-1 text-sm" value={profileId} onChange={e => setProfileId(e.target.value)} title="Local profile selector (not authentication)">
              {profiles.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
            <button className="btn !min-h-8 !px-2" onClick={toggleTheme} aria-label={theme === 'dark' ? 'Switch to the warm daytime theme' : 'Switch to the dark theatre theme'} aria-pressed={theme === 'dark'} data-testid="theme-toggle">{theme === 'dark' ? <Sun size={15} /> : <Moon size={15} />}</button>
            {profile && !profile.personalization && <span className="chip" title="Taste profile is ignored for ranking">personalization off</span>}
            <ModePill />
          </div>
        </div>
        <div className="strip" />
      </header>
      <main className="mx-auto max-w-[1280px] px-4 py-6">
        <Routes>
          <Route path="/" element={<Tonight />} /><Route path="/ask" element={<Discover />} /><Route path="/together" element={<Suspense fallback={<div className="skeleton h-64" />}><Together /></Suspense>} /><Route path="/surprise" element={<Suspense fallback={<div className="skeleton h-64" />}><Surprise /></Suspense>} /><Route path="/journal" element={<Suspense fallback={<div className="skeleton h-64" />}><Journal /></Suspense>} /><Route path="/setup" element={<Setup />} /><Route path="/studio" element={<Studio />} /><Route path="/library" element={<LibraryPage />} />
          <Route path="/movie/:id" element={<MoviePage />} /><Route path="/watchlist" element={<Watchlist />} /><Route path="/taste" element={<Taste />} />
          <Route path="/compare" element={<Compare />} /><Route path="/universe" element={<Universe />} />
          <Route path="/inspector" element={<Inspector />} /><Route path="/inspector/:runId" element={<Inspector />} /><Route path="/settings" element={<SettingsPage />} />
          <Route path="*" element={<div className="py-20 text-center text-mute">Page not found. <Link className="text-amber" to="/">Back to Tonight</Link></div>} />
        </Routes>
      </main>
      <div role="status" aria-live="polite" className={`fixed bottom-5 left-1/2 z-50 -translate-x-1/2 rounded-lg border border-ember bg-panel px-4 py-2 text-sm shadow-xl transition-opacity ${toastMsg ? 'opacity-100' : 'pointer-events-none opacity-0'}`} data-testid="toast">{toastMsg}</div>
    </div>
  )
}
export default function App() { return <Provider><Shell /></Provider> }
