import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Bookmark, Check, ChevronDown, GitCompare, ThumbsDown, ThumbsUp } from 'lucide-react'
import { Card, Movie } from '../api'
import { useApp } from '../state'
import Poster from './Poster'

function B({ on, label, onClick, children, id, size }: any) {
  return (
    <button type="button" aria-pressed={!!on} aria-label={label} title={label} data-testid={id} onClick={onClick}
      className={`grid place-items-center rounded-md border transition-colors ${size === 'sm' ? 'h-8 w-8' : 'h-9 w-9'} ${on ? 'border-ember bg-ember/15 text-amber' : 'border-line text-mute hover:border-ember hover:text-text'}`}>{children}</button>
  )
}
export function StateButtons({ m, size = 'md' }: { m: Movie; size?: 'sm' | 'md' }) {
  const { setState, tray, toggleTray, ov } = useApp()
  const s = { ...(m.state || {}), ...(ov[m.id] || {}) }
  return (
    <div className="flex flex-wrap gap-1.5">
      <B size={size} on={s.watchlist} id={`watchlist-${m.id}`} label={s.watchlist ? 'Remove from watchlist' : 'Add to watchlist'} onClick={() => setState(m, 'watchlist', !s.watchlist)}><Bookmark size={15} fill={s.watchlist ? 'currentColor' : 'none'} /></B>
      <B size={size} on={s.liked} id={`like-${m.id}`} label={s.liked ? 'Remove like' : 'Like'} onClick={() => setState(m, 'liked', !s.liked)}><ThumbsUp size={15} /></B>
      <B size={size} on={s.disliked} id={`dislike-${m.id}`} label={s.disliked ? 'Remove dislike' : 'Dislike (never recommended again)'} onClick={() => setState(m, 'disliked', !s.disliked)}><ThumbsDown size={15} /></B>
      <B size={size} on={s.watched} id={`watched-${m.id}`} label={s.watched ? 'Unmark watched' : 'Mark watched'} onClick={() => setState(m, 'watched', !s.watched)}><Check size={15} /></B>
      <B size={size} on={tray.includes(m.id)} id={`compare-${m.id}`} label={tray.includes(m.id) ? 'Remove from comparison' : 'Add to comparison'} onClick={() => toggleTray(m.id)}><GitCompare size={15} /></B>
    </div>
  )
}

export function Meta({ m }: { m: Movie }) {
  return (
    <div className="text-sm text-mute">
      {m.year} · {m.runtime_min ? <span title="Editorial estimate, unverified">{m.runtime_min} min<sup className="text-amber">~</sup></span> : 'runtime unknown'} · {m.language || 'language unknown'}
      {m.rating != null && <> · <span title="Approximate demo value from the original notebook">{m.rating.toFixed(1)}<sup className="text-amber">*</sup></span></>}
    </div>
  )
}

export function ScoreBars({ items }: { items: Card['score_breakdown'] }) {
  const max = Math.max(0.01, ...items.map(i => Math.abs(i.contribution)))
  return (
    <div className="space-y-1.5" aria-label="Ranking score breakdown">
      {items.map(i => (
        <div key={i.key} className="grid grid-cols-[150px_1fr_52px] items-center gap-2 text-xs">
          <span className="text-mute">{i.label}</span>
          <div className="h-2 rounded bg-panel2"><div className={`h-2 rounded ${i.contribution < 0 ? 'bg-bad' : 'bg-ember'}`} style={{ width: `${Math.min(100, (Math.abs(i.contribution) / max) * 100)}%` }} /></div>
          <span className="text-right tabular-nums">{i.contribution >= 0 ? '+' : ''}{i.contribution.toFixed(3)}</span>
        </div>
      ))}
    </div>
  )
}

export function RecCard({ c, index }: { c: Card; index: number }) {
  const [open, setOpen] = useState(index === 0)
  const m = c.movie
  return (
    <article className="panel overflow-hidden" data-testid="rec-card" data-movie-id={m.id}>
      <div className="grid gap-4 p-4 sm:grid-cols-[120px_1fr]">
        <Link to={`/movie/${m.id}`} aria-label={`Open ${m.title}`} className="block w-[120px]"><Poster m={m} /></Link>
        <div className="min-w-0">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div className="min-w-0">
              <h3 className="text-xl leading-tight"><Link to={`/movie/${m.id}`} className="hover:text-amber">{m.title}</Link></h3>
              <Meta m={m} />
            </div>
            {c.score != null && <span className="chip chip-on" title="Ranking score: weighted sum of documented components. NOT a probability.">ranking score {c.score.toFixed(2)}</span>}
          </div>
          <div className="mt-2 flex flex-wrap gap-1.5">{m.genres.map(g => <span key={g} className="chip">{g}</span>)}{m.mood.slice(0, 3).map(g => <span key={g} className="chip" title="Editorial mood tag">{g}</span>)}</div>
          <p className="mt-2 text-sm leading-relaxed text-text/90">{m.synopsis}</p>
          {c.why.length > 0 && <ul className="mt-2 list-disc space-y-0.5 pl-5 text-sm text-text/90" data-testid="why-list">{c.why.slice(0, 3).map((w, i) => <li key={i}>{w}</li>)}</ul>}
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
            <StateButtons m={m} size="sm" />
            {c.score != null && <button type="button" className="btn" aria-expanded={open} onClick={() => setOpen(!open)} data-testid="why-toggle"><ChevronDown size={14} className={open ? 'rotate-180' : ''} /> Why this film</button>}
          </div>
        </div>
      </div>
      {open && c.score != null && (
        <div className="grid gap-5 border-t border-line bg-panel2/40 p-4 md:grid-cols-2" data-testid="why-panel">
          <div className="space-y-3 text-sm">
            {c.matched_preferences.length > 0 && <div><div className="label mb-1">Matched</div><ul className="list-disc pl-5">{c.matched_preferences.map((w, i) => <li key={i}>{w}</li>)}</ul></div>}
            {c.potential_mismatches.length > 0 && <div><div className="label mb-1 text-amber">Possible mismatches</div><ul className="list-disc pl-5 text-mute">{c.potential_mismatches.map((w, i) => <li key={i}>{w}</li>)}</ul></div>}
            <div><div className="label mb-1">Evidence from the knowledge base</div>
              <ul className="space-y-1.5">{c.evidence.map((e, i) => <li key={i}><span className="text-amber">{e.type}:</span> <span className="text-mute">{e.text}</span></li>)}</ul></div>
          </div>
          <div className="space-y-3">
            <div><div className="label mb-2">Ranking score breakdown</div><ScoreBars items={c.score_breakdown} /></div>
            {c.mmr && <div className="text-xs text-mute">Diversity (MMR, lambda 0.75): redundancy vs already-picked films {c.mmr.redundancy.toFixed(2)} · picked at position {c.mmr.position}</div>}
            <div><div className="label mb-1">Verification (metadata re-check)</div>
              <ul className="space-y-0.5 text-xs">{c.verification.map((v, i) => <li key={i} className="flex gap-2"><span className={v.status === 'pass' ? 'text-ok' : 'text-bad'}>{v.status}</span><span className="text-mute">{v.name}: {v.detail}</span></li>)}</ul></div>
          </div>
        </div>
      )}
    </article>
  )
}

export function MiniCard({ m }: { m: Movie }) {
  return (
    <div className="w-[150px]" data-testid="mini-card">
      <Link to={`/movie/${m.id}`} aria-label={`Open ${m.title}`}><Poster m={m} /></Link>
      <div className="mt-2 text-sm leading-tight"><Link to={`/movie/${m.id}`} className="hover:text-amber">{m.title}</Link></div>
      <div className="mb-1.5 text-xs text-mute">{m.year} · {m.genres[0]}</div>
      <StateButtons m={m} size="sm" />
    </div>
  )
}
