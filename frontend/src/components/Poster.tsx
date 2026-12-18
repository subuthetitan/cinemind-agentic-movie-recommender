import { useState } from 'react'
import { Movie } from '../api'
import { useApp } from '../state'
import { usePoster } from '../media'

function hash(s: string) { let h = 2166136261; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619) } return h >>> 0 }
const PAL: Record<string, [string, string]> = {
  'Sci-Fi': ['#2f4a58', '#cfe3ea'], Horror: ['#4a2a2a', '#e5b8b0'], Animation: ['#6a4a5e', '#f5d9a8'], Romance: ['#7a3a4c', '#f6cdd4'], Comedy: ['#8a6a2a', '#faeab8'],
  Crime: ['#3a322c', '#d8c39a'], Drama: ['#454260', '#d3d6ee'], Action: ['#7a3a1c', '#f7d2b0'], Thriller: ['#2f4442', '#bfe0d6'], Fantasy: ['#3a5a50', '#d3ecc8'],
  Adventure: ['#7a5a24', '#f2dca0'], Family: ['#6a6030', '#f0e6a8'], War: ['#4a4a38', '#d8d6b4'], History: ['#5a4630', '#e6d2b0'], Mystery: ['#35405f', '#c8d0f0'],
}
export function palette(m: Pick<Movie, 'genres'>): [string, string] { return PAL[m.genres[0]] || ['#4a3c32', '#e0cfb2'] }

function wrap(title: string, max = 13): string[] {
  const words = title.split(' '); const lines: string[] = []; let cur = ''
  for (const w of words) { if ((cur + ' ' + w).trim().length > max && cur) { lines.push(cur); cur = w } else cur = (cur + ' ' + w).trim() }
  if (cur) lines.push(cur); return lines.slice(0, 4)
}

/** Stylised typographic card shown ONLY when no real poster exists. It says so on its face: it is not the official poster and not AI art. */
export function PosterSVG({ m }: { m: Movie }) {
  const h = hash(m.id), [bg, fg] = palette(m); const lines = wrap(m.title); const id = 'g' + h
  return (
    <svg viewBox="0 0 200 300" role="img" aria-label={`Poster unavailable for ${m.title} (${m.year}). Stylised placeholder card, not the official poster.`} className="block h-full w-full" preserveAspectRatio="xMidYMid slice" data-testid="poster-fallback">
      <defs><linearGradient id={id} x1="0" y1="0" x2="0.3" y2="1"><stop offset="0" stopColor={bg} /><stop offset="1" stopColor="#2a1f1a" /></linearGradient></defs>
      <rect width="200" height="300" fill={`url(#${id})`} />
      <rect x="12" y="12" width="176" height="276" fill="none" stroke={fg} strokeOpacity=".5" strokeDasharray="3 3" />
      <text x="100" y="38" textAnchor="middle" fontSize="8.5" letterSpacing="2.5" fill={fg} opacity=".9">{m.genres.slice(0, 2).join(' / ').toUpperCase()}</text>
      {lines.map((l, i) => <text key={i} x="100" y={150 + i * 26 - (lines.length - 1) * 11} textAnchor="middle" fontSize="23" fontWeight="600" fill="#fff6e8" style={{ fontFamily: 'Fraunces Variable, Georgia, serif' }}>{l}</text>)}
      <text x="100" y="232" textAnchor="middle" fontSize="12" letterSpacing="4" fill={fg}>{m.year}</text>
      <text x="100" y="268" textAnchor="middle" fontSize="8" letterSpacing="1.4" fill={fg} opacity=".85">POSTER UNAVAILABLE</text>
      <text x="100" y="279" textAnchor="middle" fontSize="6.5" fill={fg} opacity=".75">stylised card · not the official poster</text>
    </svg>
  )
}

export default function Poster({ m, className = '', priority = false, blur = 0 }: { m: Movie; className?: string; priority?: boolean; blur?: number }) {
  const { status } = useApp()
  const [bad, setBad] = useState(false)
  const img = usePoster(m.id, !!status?.media.media_ready)
  const real = img && !bad
  return (
    <div className={`perf relative aspect-[2/3] overflow-hidden rounded-md bg-panel2 ${className}`}>
      {real
        ? <img src={img.src} srcSet={img.srcset} sizes={img.sizes} alt={`${m.title} (${m.year}) poster`} loading={priority ? 'eager' : 'lazy'} decoding="async" onError={() => setBad(true)} className="h-full w-full object-cover" style={blur ? { filter: `blur(${blur}px)` } : undefined} data-testid="poster-real" />
        : <PosterSVG m={m} />}
    </div>
  )
}
