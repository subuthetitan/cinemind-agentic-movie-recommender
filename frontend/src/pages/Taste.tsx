import { useState } from 'react'
import { api } from '../api'
import { useApp } from '../state'

export default function Taste() {
  const { profile, profileId, meta, refreshProfile, bump, toast } = useApp()
  const [rt, setRt] = useState('')
  if (!profile || !meta) return <div className="skeleton h-64" />
  const p = profile.prefs
  const patch = async (body: any) => { try { await api(`/profiles/${profileId}/prefs`, { method: 'PATCH', body }); await refreshProfile(); bump() } catch (e: any) { toast(e.message) } }
  const toggle = (key: 'preferred_genres' | 'excluded_genres', g: string) => {
    const other = key === 'preferred_genres' ? 'excluded_genres' : 'preferred_genres'
    const cur = p[key]; const next = cur.includes(g) ? cur.filter(x => x !== g) : [...cur, g]
    patch({ [key]: next, ...(next.includes(g) && p[other].includes(g) ? { [other]: p[other].filter(x => x !== g) } : {}) })
  }
  return (
    <div className="mx-auto max-w-[900px] space-y-6">
      <div><h1 className="text-3xl">Taste profile</h1><p className="text-sm text-mute">Explicit signals you control. They are stored per profile in local SQLite and are never changed automatically; the agent only <em>suggests</em> changes.</p></div>
      <section className="panel flex flex-wrap items-center justify-between gap-3 p-4">
        <div><div className="font-display text-lg">Personalization</div><div className="text-sm text-mute">When off, ranking and exclusions ignore your profile completely (query constraints still apply).</div></div>
        <label className="flex cursor-pointer items-center gap-2"><input type="checkbox" className="h-5 w-5 accent-[#e8873a]" data-testid="pers-toggle" checked={profile.personalization} onChange={e => patch({ personalization: e.target.checked })} /> <span>{profile.personalization ? 'On' : 'Off'}</span></label>
      </section>
      <section className="panel space-y-5 p-4">
        <Genres title="Preferred genres" sub="Small ranking boost" sel={p.preferred_genres} all={meta.genres} on={g => toggle('preferred_genres', g)} id="pref" />
        <Genres title="Excluded genres" sub="Hard filter: never recommended" sel={p.excluded_genres} all={meta.genres} on={g => toggle('excluded_genres', g)} id="excl" />
        <div className="grid gap-4 sm:grid-cols-2">
          <div><div className="label mb-1">Default maximum runtime (estimated runtimes)</div>
            <div className="flex gap-2"><input className="input" inputMode="numeric" placeholder={p.runtime_max ? `${p.runtime_max} min` : 'no limit'} value={rt} onChange={e => setRt(e.target.value.replace(/\D/g, ''))} aria-label="Maximum runtime in minutes" />
              <button className="btn" onClick={() => { if (+rt >= 30) { patch({ runtime_max: +rt }); setRt('') } }}>Set</button><button className="btn" onClick={() => patch({ clear_runtime: true })}>Clear</button></div></div>
          <div className="space-y-2 pt-5 text-sm">
            <label className="flex items-center gap-2"><input type="checkbox" className="h-4 w-4 accent-[#e8873a]" checked={p.exclude_watched} onChange={e => patch({ exclude_watched: e.target.checked })} /> Exclude films I marked watched</label>
            <label className="flex items-center gap-2"><input type="checkbox" className="h-4 w-4 accent-[#e8873a]" checked={p.exclude_watchlist} onChange={e => patch({ exclude_watchlist: e.target.checked })} /> Exclude films already on my watchlist</label>
          </div>
        </div>
      </section>
      <section className="panel p-4"><div className="font-display text-lg">Signals so far</div>
        <div className="mt-2 grid grid-cols-2 gap-3 text-center sm:grid-cols-4">{(['watchlist', 'liked', 'disliked', 'watched'] as const).map(k => <div key={k} className="rounded-lg border border-line p-3"><div className="text-2xl tabular-nums">{profile.counts[k] ?? 0}</div><div className="label">{k}</div></div>)}</div></section>
      <button className="btn" data-testid="reset-profile" onClick={async () => { if (confirm('Clear all likes, dislikes, watched, watchlist and preferences for this profile?')) { await api(`/profiles/${profileId}/reset`, { method: 'POST' }); await refreshProfile(); bump(); toast('Taste profile reset') } }}>Reset this profile</button>
    </div>
  )
}
function Genres({ title, sub, sel, all, on, id }: { title: string; sub: string; sel: string[]; all: string[]; on: (g: string) => void; id: string }) {
  return <div><div className="mb-1 flex items-baseline gap-2"><span className="label">{title}</span><span className="text-xs text-mute">{sub}</span></div>
    <div className="flex flex-wrap gap-1.5">{all.map(g => <button key={g} type="button" aria-pressed={sel.includes(g)} data-testid={`${id}-${g}`} onClick={() => on(g)} className={`chip ${sel.includes(g) ? 'chip-on' : 'hover:border-ember'} !min-h-8`}>{g}</button>)}</div></div>
}
