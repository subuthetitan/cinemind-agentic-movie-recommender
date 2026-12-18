import { useState } from 'react'
import { api } from '../api'
import { useApp } from '../state'

export default function SettingsPage() {
  const { status, refreshStatus, meta, profileId, profiles, refreshProfiles, setProfileId, refreshProfile, bump, toast, profile } = useApp()
  const [name, setName] = useState('')
  if (!status) return <div className="skeleton h-64" />
  const about = meta?.about || {}
  const Row = ({ k, v }: { k: string; v: any }) => <div className="grid grid-cols-1 gap-1 sm:grid-cols-[170px_minmax(0,1fr)] sm:gap-3 border-b border-line py-2 text-sm"><dt className="text-mute">{k}</dt><dd className="break-words">{v}</dd></div>
  return (
    <div className="mx-auto max-w-[900px] space-y-6">
      <h1 className="text-3xl">Settings &amp; system status</h1>
      <section className="panel p-4" aria-label="AI mode">
        <h2 className="mb-2 text-xl">AI mode</h2>
        <dl>
          <Row k="Current mode" v={<span className="tag-sim" data-testid="settings-mode">{status.label}</span>} />
          <Row k="Provider" v={status.provider ? `${status.provider} (${status.live_note})` : 'none configured (set GEMINI_API_KEY, OPENAI_API_KEY, ANTHROPIC_API_KEY or OLLAMA_MODEL in the backend .env)'} />
          <Row k="Note" v={status.live_note} />
        </dl>
        <label className="mt-3 flex items-center gap-2 text-sm"><input type="checkbox" className="h-4 w-4 accent-[#e8873a]" checked={status.force_offline} onChange={async e => { await api('/settings', { method: 'POST', body: { force_offline: e.target.checked } }); await refreshStatus() }} /> Force offline demo mode (never call an LLM)</label>
        <p className="mt-2 text-xs text-mute">Keys live only in the backend environment and are never sent to the browser.</p>
      </section>
      <section className="panel p-4"><h2 className="mb-2 text-xl">Retrieval stack</h2><dl>
        <Row k="Embedding model" v={`${status.embedding.name} (${status.embedding.kind}, ${status.embedding.dim}-d)`} />
        {status.embedding.fallback_reason && <Row k="Fallback reason" v={<span className="text-amber">{status.embedding.fallback_reason}</span>} />}
        <Row k="Vector store" v={`${status.vector_store.name}: ${status.vector_store.count} vectors in ${status.vector_store.collection}`} />
        <Row k="Knowledge base" v={`${status.dataset.movies} films (fingerprint ${status.dataset.fingerprint})`} />
        <Row k="Posters" v={status.media.tmdb_configured ? `TMDB key present: ${status.media.with_poster} real posters cached (posters via TMDB)` : status.media.snapshot_available ? `No TMDB key: using the committed snapshot. ${status.media.snapshot_label} (${status.media.with_poster} posters, ${status.media.with_trailer} trailers)` : 'No TMDB key and no snapshot: labelled stylised fallback cards are used (see Setup)'} />
      </dl></section>
      <section className="panel space-y-3 p-4"><h2 className="text-xl">Profiles &amp; data</h2>
        <p className="text-sm text-mute">Profiles are a local selector, not authentication. Everything is stored in a local SQLite file.</p>
        <div className="flex flex-wrap gap-2"><select className="input !w-auto" aria-label="Active profile" value={profileId} onChange={e => setProfileId(e.target.value)}>{profiles.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select>
          <input className="input !w-full sm:!w-[200px]" placeholder="New profile name" value={name} maxLength={40} onChange={e => setName(e.target.value)} />
          <button className="btn" disabled={!name.trim()} onClick={async () => { const r = await api('/profiles', { method: 'POST', body: { name } }); await refreshProfiles(); setProfileId(r.id); setName('') }}>Create profile</button></div>
        <div className="flex flex-wrap gap-2">
          <button className="btn" onClick={async () => { if (confirm('Reset taste profile for the active profile?')) { await api(`/profiles/${profileId}/reset`, { method: 'POST' }); await refreshProfile(); bump(); toast('Personalization reset') } }}>Reset personalization ({profile?.name})</button>
          <button className="btn" data-testid="reset-demo" onClick={async () => { if (confirm('Clear the synthetic demo profile (runs, conversations, shelves)? Other profiles are untouched.')) { await api('/demo/reset', { method: 'POST' }); await refreshProfile(); bump(); toast('Demo data reset') } }}>Reset demo data</button></div></section>
      <section className="panel p-4" aria-label="About"><h2 className="mb-2 text-xl">About this project</h2><dl>
        {Object.entries(about).map(([k, v]) => <Row key={k} k={k} v={v} />)}
        <Row k="Credits" v="Dataset and agent design extend the Movie_RAG_LangGraph workshop notebook (32 films, ratings approximate, one-line reviews written for that demo). Faculty reference repositories were not accessible during development. Posters (optional): TMDB / OMDb." />
      </dl></section>
    </div>
  )
}
