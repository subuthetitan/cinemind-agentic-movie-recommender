/** Original inline-SVG illustrations (no external assets). */
export function Marquee({ className = '' }: { className?: string }) {
  const bulbs = Array.from({ length: 14 }, (_, i) => i)
  return (
    <svg viewBox="0 0 360 220" className={className} role="img" aria-label="Illustration of a small independent cinema marquee">
      <rect x="20" y="70" width="320" height="130" rx="6" fill="var(--c-panel2)" stroke="var(--c-line)" strokeWidth="2" />
      <rect x="40" y="96" width="280" height="86" rx="4" fill="var(--c-ember)" />
      {bulbs.map(i => <circle key={i} cx={52 + i * 20} cy={106} r="3.4" fill="#f8dba0" className="bulb" style={{ animation: `blink 2.6s ${(i % 3) * 0.4}s infinite alternate` }} />)}
      {bulbs.map(i => <circle key={'b' + i} cx={52 + i * 20} cy={172} r="3.4" fill="#f8dba0" style={{ animation: `blink 2.6s ${((i + 1) % 3) * 0.4}s infinite alternate` }} />)}
      <text x="180" y="146" textAnchor="middle" fontSize="26" fill="#fff3dc" style={{ fontFamily: 'Fraunces Variable, Georgia, serif', fontStyle: 'italic' }}>Tonight's feature</text>
      <path d="M10 70 L180 14 L350 70 Z" fill="var(--c-amber)" opacity=".9" />
      <path d="M10 70 L180 14 L350 70" fill="none" stroke="var(--c-ember)" strokeWidth="3" />
      <rect x="150" y="188" width="60" height="32" rx="3" fill="var(--c-text)" opacity=".85" />
      <circle cx="320" cy="40" r="14" fill="var(--c-lav)" opacity=".7" /><circle cx="328" cy="36" r="12" fill="var(--c-ink)" />
      <style>{`@keyframes blink { from { opacity: .35 } to { opacity: 1 } } @media (prefers-reduced-motion: reduce) { .bulb { animation: none !important } }`}</style>
    </svg>
  )
}
export function Reel({ className = '', spin = false }: { className?: string; spin?: boolean }) {
  return (
    <svg viewBox="0 0 64 64" className={`${className} ${spin ? 'reel-spin' : ''}`} aria-hidden>
      <circle cx="32" cy="32" r="28" fill="none" stroke="currentColor" strokeWidth="3" />
      {[0, 60, 120, 180, 240, 300].map(a => <circle key={a} cx={32 + 16 * Math.cos(a * Math.PI / 180)} cy={32 + 16 * Math.sin(a * Math.PI / 180)} r="5.5" fill="currentColor" opacity=".55" />)}
      <circle cx="32" cy="32" r="4" fill="currentColor" />
    </svg>
  )
}
export function Ticket({ children, className = '' }: { children: React.ReactNode; className?: string }) { return <div className={`ticket ${className}`}>{children}</div> }
