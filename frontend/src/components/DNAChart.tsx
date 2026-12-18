import { DNA } from '../api'

const ORDER = ['emotional_intensity', 'humour', 'intellectual_complexity', 'visual_atmosphere', 'pacing', 'romance', 'suspense', 'comfort', 'narrative_experimentation']
const SHORT: Record<string, string> = { emotional_intensity: 'Emotion', humour: 'Humour', intellectual_complexity: 'Complexity', visual_atmosphere: 'Atmosphere', pacing: 'Pacing', romance: 'Romance', suspense: 'Suspense', comfort: 'Comfort', narrative_experimentation: 'Experimental' }

/** Radial chart of the 9 Cinematic DNA dimensions. `other` overlays a second film for comparison. Always labelled as an editorial estimate. */
export default function DNAChart({ dna, other, otherName, name, size = 260, compact = false }: { dna: DNA; other?: DNA; name?: string; otherName?: string; size?: number; compact?: boolean }) {
  const c = size / 2, R = size / 2 - (compact ? 14 : 44), n = ORDER.length
  const pt = (i: number, v: number) => { const a = (Math.PI * 2 * i) / n - Math.PI / 2; return [c + Math.cos(a) * R * v, c + Math.sin(a) * R * v] as const }
  const poly = (d: DNA) => ORDER.map((k, i) => pt(i, d.dims[k]).join(',')).join(' ')
  const alt = ORDER.map(k => `${SHORT[k]} ${Math.round(dna.dims[k] * 100)}%`).join(', ')
  return (
    <figure className="m-0" data-testid="dna-chart">
      <svg viewBox={`0 0 ${size} ${size}`} width="100%" style={{ maxWidth: size }} role="img" aria-label={`Cinematic DNA${name ? ' of ' + name : ''} (editorial estimate): ${alt}`}>
        {[0.25, 0.5, 0.75, 1].map(r => <polygon key={r} points={ORDER.map((_, i) => pt(i, r).join(',')).join(' ')} fill="none" stroke="var(--c-line)" strokeWidth=".8" />)}
        {ORDER.map((_, i) => <line key={i} x1={c} y1={c} x2={pt(i, 1)[0]} y2={pt(i, 1)[1]} stroke="var(--c-line)" strokeWidth=".6" />)}
        {other && <polygon points={poly(other)} fill="var(--c-lav)" fillOpacity=".35" stroke="var(--c-lav)" strokeWidth="1.5" />}
        <polygon points={poly(dna)} fill={dna.color} fillOpacity=".45" stroke={dna.color} strokeWidth="2" strokeLinejoin="round" />
        {ORDER.map((k, i) => { const [x, y] = pt(i, dna.dims[k]); return <circle key={k} cx={x} cy={y} r={2.6} fill={dna.color} /> })}
        {!compact && ORDER.map((k, i) => { const [x, y] = pt(i, 1.2); return <text key={k} x={x} y={y} textAnchor="middle" dominantBaseline="middle" fontSize="9.5" fill="var(--c-mute)">{SHORT[k]}</text> })}
      </svg>
      {!compact && <figcaption className="mt-1 flex flex-wrap items-center gap-2 text-xs text-mute">
        <span className="inline-block h-3 w-3 rounded-full" style={{ background: dna.color }} aria-hidden /> colour signature {dna.color}
        {other && <><span className="inline-block h-3 w-3 rounded-full bg-lav" aria-hidden /> {otherName}</>}
        <span className="tag-sim">editorial estimate, not objective</span></figcaption>}
    </figure>
  )
}
