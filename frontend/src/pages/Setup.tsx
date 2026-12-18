import { Check, X } from 'lucide-react'
import { useApp } from '../state'
import { TmdbNotice } from '../components/FilmBits'

const Row = ({ ok, label, note }: { ok: boolean; label: string; note: string }) => (
  <li className="flex items-start gap-3 py-2"><span className={`mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-full ${ok ? 'bg-ok text-white' : 'bg-line text-mute'}`} aria-hidden>{ok ? <Check size={14} /> : <X size={14} />}</span>
    <div><div className="font-medium">{label} <span className="text-sm text-mute">— {ok ? 'configured' : 'not configured'}</span></div><div className="text-sm text-mute">{note}</div></div></li>
)

export default function Setup() {
  const { status } = useApp(); const m = status?.media
  if (!status || !m) return <div className="skeleton h-64" />
  return (
    <div className="space-y-6 page-in" data-testid="setup">
      <header><div className="hand text-2xl">backstage</div><h1 className="text-3xl sm:text-4xl">Setup & data sources</h1>
        <p className="mt-1 max-w-[66ch] text-mute">CineMind never invents posters, trailers, ratings or streaming availability. Real media comes from TMDB: either live, with a key you give this server, or from the cached snapshot shipped with the project (labelled with its retrieval date). Anything neither source can supply is shown as an honest “unavailable” state.</p></header>
      <section className="panel p-5"><h2 className="text-xl">Status</h2><ul className="divide-y divide-line" data-testid="setup-status">
        <Row ok={m.media_ready} label="TMDB (posters, backdrops, official trailers, IMDb id, TMDB score)" note={m.tmdb_configured ? `Live key present: ${m.resolved_films} films resolved and cached (${m.with_poster} posters, ${m.with_trailer} trailers).` : m.snapshot_available ? `No key: serving the committed snapshot of ${m.snapshot_films} films (${m.with_poster} posters, ${m.with_trailer} trailers). ${m.snapshot_label}. Add a key to refresh live.` : 'Set TMDB_API_KEY (or TMDB_READ_ACCESS_TOKEN) on the server.'} />
        <Row ok={m.omdb_configured} label="OMDb (IMDb rating, Rotten Tomatoes critics %, Metascore)" note="Set OMDB_API_KEY. Requires a TMDB-resolved IMDb id." />
        <Row ok={status.mode === 'live'} label="LLM provider (live mode)" note={status.mode === 'live' ? status.label : 'Optional. Without one the curator runs rule-based and says so.'} />
        <Row ok={false} label="Streaming availability" note="Not provided: no free legitimate source is wired in. Film pages link to a JustWatch search page instead, clearly labelled as unverified." /></ul></section>
      <section className="panel space-y-3 p-5"><h2 className="text-xl">Get a free TMDB key (2 minutes)</h2>
        <ol className="list-decimal space-y-1 pl-5 text-sm">
          <li>Create a free account at <a className="text-amber underline" href="https://www.themoviedb.org/signup" target="_blank" rel="noopener noreferrer">themoviedb.org</a>.</li>
          <li>Open Settings → API (<a className="text-amber underline" href="https://www.themoviedb.org/settings/api" target="_blank" rel="noopener noreferrer">themoviedb.org/settings/api</a>) and request a Developer key (free for non-commercial use; you must credit TMDB).</li>
          <li>Copy the <b>API Key</b> (v3) or the <b>API Read Access Token</b> (v4).</li>
          <li>Copy <code>.env.example</code> to <code>.env</code> in the project folder and fill in <code>TMDB_API_KEY=…</code> (never commit <code>.env</code>; keys stay on the server and are never sent to the browser).</li>
          <li>Optional: get a free key at <a className="text-amber underline" href="https://www.omdbapi.com/apikey.aspx" target="_blank" rel="noopener noreferrer">omdbapi.com</a> and add <code>OMDB_API_KEY=…</code>.</li>
          <li>Restart with <code>STOP.bat</code> then <code>RUN.bat</code>, then (optional) pre-resolve all films: <code>.venv\Scripts\python backend\scripts\resolve_media.py</code>. It writes <code>docs/MEDIA_AUDIT.md</code> and <code>TRAILER_COVERAGE_AUDIT.md</code>.</li></ol></section>
      <section className="panel space-y-2 p-5"><h2 className="text-xl">What is not available, and why</h2>
        <ul className="list-disc space-y-1 pl-5 text-sm text-mute">
          <li><b>Letterboxd rating</b> — Letterboxd offers no open public API. The film page links to <code>letterboxd.com/tmdb/{'{id}'}</code> (a real redirect) once a TMDB id is known.</li>
          <li><b>Rotten Tomatoes audience score</b> — not offered by any permitted API. The critics percentage is available through OMDb only.</li>
          <li><b>TMDB score is not IMDb.</b> It is labelled “TMDB user score” and never shown under another platform's name.</li>
          <li><b>Trailers</b> are only YouTube videos that TMDB lists for the film; they play through <code>youtube-nocookie.com</code>. Nothing is downloaded or scraped; if embedding fails you get the official watch link.</li>
          <li><b>Dataset “rating”</b> values (where present) are approximate figures from the original workshop notebook, not platform ratings.</li></ul></section>
      <section className="panel space-y-2 p-5"><h2 className="text-xl">Credits</h2><TmdbNotice /><p className="text-xs text-mute">TMDB's branding rules ask that API use is also identified with an approved TMDB logo. The official logo asset could not be downloaded automatically (TMDB's brand page blocks automated requests), so it is not bundled: download it from themoviedb.org/about/logos-attribution and add it before any public deployment. Poster and trailer data shown from the cached snapshot were retrieved from TMDB on the date shown above.</p></section>
    </div>
  )
}
