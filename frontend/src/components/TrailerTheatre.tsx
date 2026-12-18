import { useEffect, useRef } from 'react'
import { createPortal } from 'react-dom'
import { Link } from 'react-router-dom'
import { Bookmark, Clapperboard, ExternalLink, Star, ThumbsDown, X } from 'lucide-react'
import { Movie } from '../api'
import { useMedia } from '../media'
import { useApp } from '../state'
import Poster from './Poster'

/** Dim-lights trailer modal: focus trap, ESC to close, no autoplay, iframe removed on close so playback stops. */
export default function TrailerTheatre({ m, onClose }: { m: Movie; onClose: () => void }) {
  const { media, loading } = useMedia(m.id, true)
  const { setState, toggleShortlist, shortlist, ov } = useApp()
  const ref = useRef<HTMLDivElement>(null); const prev = useRef<Element | null>(null)
  const st = { ...(m.state || {}), ...(ov[m.id] || {}) }
  useEffect(() => {
    prev.current = document.activeElement; const root = ref.current!; root.querySelector<HTMLElement>('[data-close]')?.focus()
    document.body.style.overflow = 'hidden'
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') { e.stopPropagation(); onClose(); return }
      if (e.key !== 'Tab') return
      const f = [...root.querySelectorAll<HTMLElement>('a[href],button:not([disabled]),iframe,[tabindex]:not([tabindex="-1"])')]
      if (!f.length) return; const first = f[0], last = f[f.length - 1]
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus() } else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus() }
    }
    document.addEventListener('keydown', onKey)
    return () => { document.removeEventListener('keydown', onKey); document.body.style.overflow = ''; (prev.current as HTMLElement | null)?.focus?.() }
  }, [onClose])
  const t = media?.trailer
  // Portal to <body>: a transformed ancestor (page-in animation) would otherwise turn position:fixed into position:absolute and push the dialog off-screen
  return createPortal((
    <div className="dim-modal" onMouseDown={e => { if (e.target === e.currentTarget) onClose() }} data-testid="theatre">
      <div ref={ref} role="dialog" aria-modal="true" aria-label={`Trailer theatre: ${m.title}`} className="panel max-h-full w-full max-w-[920px] overflow-y-auto p-4 sm:p-5">
        <div className="flex items-start justify-between gap-3">
          <div><div className="hand">now showing</div><h2 className="text-2xl leading-tight">{m.title} <span className="text-mute">({m.year})</span></h2></div>
          <button data-close className="btn !min-h-9 !px-2" onClick={onClose} aria-label="Close trailer theatre (Escape)"><X size={18} /></button>
        </div>
        <div className="mt-3 aspect-video w-full overflow-hidden rounded-lg bg-black">
          {t ? <iframe title={`${m.title} trailer`} src={t.embed_url} className="h-full w-full" loading="lazy" allow="encrypted-media; picture-in-picture; fullscreen" allowFullScreen referrerPolicy="strict-origin-when-cross-origin" data-testid="trailer-embed" />
            : <div className="grid h-full place-items-center p-6 text-center text-sm text-[#f1e6d3]" data-testid="trailer-unavailable" data-state={media?.state || 'loading'}>
              <div className="max-w-md space-y-2">
                <Clapperboard className="mx-auto" size={30} aria-hidden />
                {loading || !media ? <p>Looking for an official trailer…</p>
                  : media.state === 'not_configured' ? <><p><b>Trailer unavailable: no TMDB key is configured.</b></p><p>Official trailers come from TMDB's video listings, so this server needs a free TMDB API key. I will not guess a video.</p><Link to="/setup" className="underline">How to set it up</Link></>
                  : media.state === 'error' ? <p>The trailer provider could not be reached. {media.reason}</p>
                  : media.state === 'unresolved' ? <p>I could not match this film to a TMDB entry with a verified release year, so no trailer is shown.</p>
                  : <p>TMDB lists no YouTube trailer for this film.</p>}
              </div></div>}
        </div>
        {t && <p className="mt-2 text-xs text-mute">{t.official ? 'Official' : 'Unofficial'} {t.type.toLowerCase()} via TMDB: “{t.name}”{media?.source_label ? <> · <span data-testid="trailer-source">{media.source_label}</span></> : null}. If the video won't play here (embedding can be disabled by the owner), <a className="text-amber underline" href={t.watch_url} target="_blank" rel="noopener noreferrer" data-testid="trailer-external">open it on YouTube <ExternalLink size={11} className="inline" /></a>. {t.note}</p>}
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <button className="btn" aria-pressed={!!st.watchlist} onClick={() => setState(m, 'watchlist', !st.watchlist)} data-testid="theatre-watchlist"><Bookmark size={15} fill={st.watchlist ? 'currentColor' : 'none'} /> {st.watchlist ? 'On watchlist' : 'Watchlist'}</button>
          <button className="btn" aria-pressed={!!st.disliked} onClick={() => setState(m, 'disliked', !st.disliked)} data-testid="theatre-novibe"><ThumbsDown size={15} /> Not my vibe</button>
          <button className="btn btn-primary" aria-pressed={shortlist.includes(m.id)} onClick={() => toggleShortlist(m.id)} data-testid="theatre-shortlist"><Star size={15} fill={shortlist.includes(m.id) ? 'currentColor' : 'none'} /> {shortlist.includes(m.id) ? 'Shortlisted for tonight' : 'Shortlist for tonight'}</button>
        </div>
      </div>
    </div>
  ), document.body)
}
