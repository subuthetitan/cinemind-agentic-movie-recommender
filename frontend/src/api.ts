export type Movie = {
  id: string; title: string; year: number; genres: string[]; cast: string[]; synopsis: string; language: string | null
  runtime_min: number | null; runtime_verified: boolean; runtime_source: string | null; rating: number | null; rating_source: string | null
  tags: string[]; mood: string[]; intensity: number | null; content_descriptors: string[]; review_demo: string | null; source: string
  family_friendly: boolean; state: { liked?: boolean; disliked?: boolean; watched?: boolean; watchlist?: boolean }
  poster: { provider: string | null; cached: boolean }
}
export type Card = {
  movie: Movie; score: number | null; rank: number | null; why: string[]; matched_preferences: string[]; potential_mismatches: string[]
  evidence: { type: string; text: string }[]; score_breakdown: { key: string; label: string; value: number; weight: number; contribution: number }[]
  mmr: { redundancy: number; mmr_value: number; position: number } | null; verification: { name: string; status: string; detail: string }[]; state: Movie['state']
}
export type TraceEvent = { node: string; status: string; tool: string | null; summary: string; duration_ms: number; details: any }
export type ChatResult = {
  run_id: string; conversation_id: string; total_ms: number
  mode: { mode: 'live' | 'offline'; provider: string | null; degraded: string[]; label: string }
  intent: any; trace: TraceEvent[]; visited: string[]; graph: { edges: [string, string][] }
  response: { kind: string; intro: string; recommendations: Card[]; limitations: string[]; notes: string[]; comparison: any }
  suggestions: { type: string; value: any; text: string }[]
  retrieval: any; ranking: any; message: string
}
export type Status = {
  mode: 'live' | 'offline'; provider: string | null; label: string; live_note: string; force_offline: boolean
  embedding: { name: string; kind: string; dim: number; fallback_reason: string | null }
  vector_store: { name: string; collection: string; count: number }; dataset: { movies: number; fingerprint: string }
  media: MediaStatus
}
export type Profile = { id: string; name: string; is_demo: boolean; personalization: boolean; counts: Record<string, number>
  prefs: { preferred_genres: string[]; excluded_genres: string[]; languages: string[]; runtime_max: number | null; exclude_watched: boolean; exclude_watchlist: boolean } }

export async function api<T = any>(path: string, opts: { method?: string; body?: any } = {}): Promise<T> {
  const r = await fetch('/api' + path, { method: opts.method || 'GET', headers: opts.body ? { 'Content-Type': 'application/json' } : undefined, body: opts.body ? JSON.stringify(opts.body) : undefined })
  if (!r.ok) {
    let msg = r.statusText
    try { const j = await r.json(); msg = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail) } catch { /* ignore */ }
    throw new Error(`${r.status}: ${msg}`)
  }
  return r.json()
}

export type MediaStatus = { tmdb_configured: boolean; omdb_configured: boolean; cached_films: number; resolved_films: number; with_poster: number; with_trailer: number; attribution: string; ratings_note: string; media_mode: 'live' | 'snapshot' | 'none'; media_ready: boolean; snapshot_available: boolean; snapshot_films: number; snapshot_retrieved: string | null; snapshot_label: string | null }
export type ImgSet = { src: string; srcset: string; sizes: string; provider: string }
export type Trailer = { key: string; name: string | null; type: string; official: boolean; language: string | null; embed_url: string; watch_url: string; note: string | null }
export type Rating = { source: string; value: string; scale: string; votes?: string | number | null; provider: string; retrieved: string | null; served_from?: string }
export type Placeholder = { source: string; state: string; reason: string; url: string | null }
export type Link = { url: string | null; exact: boolean; label: string }
export type Media = {
  movie_id: string; state: 'not_configured' | 'unresolved' | 'resolved' | 'error'; reason?: string; canonical_id: string | null; tmdb_id: number | null; imdb_id: string | null
  tmdb_configured: boolean; omdb_configured: boolean; attribution: string; poster: ImgSet | null; backdrop: ImgSet | null; trailer: Trailer | null; ratings: Rating[]
  rating_placeholders: Placeholder[]; served_from: string; retrieved: string | null; snapshot?: boolean; source_label?: string | null; audience_vs_critics: string | null
  links: { letterboxd: Link; imdb: Link; justwatch: Link; tmdb: Link }
}
export type DNA = { dims: Record<string, number>; labels: Record<string, string>; color: string; label: string; order: string[] }
export type Options = {
  moods: { id: string; label: string }[]; feelings: { id: string; label: string }[]; contexts: string[]; content_limits: { id: string; label: string }[]
  aftertaste: { id: string; label: string }[]; sections: Record<string, { title: string; blurb: string }>; presets: Record<string, string>
}
export type Answers = {
  moods: string[]; feelings: string[]; context: string; content_limits: string[]; max_runtime: number | null; pacing: 'slow' | 'balanced' | 'brisk'
  intensity_tolerance: number; novelty: number; surprise: boolean; note: string
}
export const DEFAULT_ANSWERS: Answers = { moods: [], feelings: [], context: 'solo', content_limits: [], max_runtime: null, pacing: 'balanced', intensity_tolerance: 3, novelty: 0.3, surprise: false, note: '' }
export type PickCard = {
  section: string; section_title: string; section_blurb: string; criterion: string; movie: Movie; dna: DNA; score: number; why: string[]; might_not_fit: string[]
  expected_aftertaste: string[]; deferred: boolean; defer_reasons: string[]; novelty: { score: number; components: Record<string, number> }
  score_breakdown: { key: string; label: string; value: number; weight: number; contribution: number }[]; media: any
}
export type CurateResult = {
  run_id: string; total_ms: number; mode: { mode: string; provider: string | null; degraded: string[] }; trace: TraceEvent[]
  response: { intro: string; mode_label: string; recommendations: PickCard[]; limitations: string[] }
  panel: { preferences: Answers; queries: { tool: string; args: any; loop: number }[]; tools: string[]; retrieved: number; filters: any; excluded: number; ranking_weights: Record<string, number>; attempts: number; checks: any; taste: { liked: number; journal: number } }
}

/** POST + Server-Sent Events over fetch (EventSource cannot POST). Calls onEvent for every real event as the server emits it. */
export async function sse(path: string, body: any, onEvent: (kind: string, data: any) => void): Promise<void> {
  const r = await fetch('/api' + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  if (!r.ok || !r.body) { let m = r.statusText; try { m = JSON.stringify((await r.json()).detail) } catch { /* ignore */ } throw new Error(`${r.status}: ${m}`) }
  const rd = r.body.getReader(); const dec = new TextDecoder(); let buf = ''
  for (;;) {
    const { done, value } = await rd.read(); if (done) break
    buf += dec.decode(value, { stream: true }); let i
    while ((i = buf.indexOf('\n\n')) >= 0) {
      const chunk = buf.slice(0, i); buf = buf.slice(i + 2)
      const kind = /^event: (.*)$/m.exec(chunk)?.[1] || 'message'; const data = /^data: (.*)$/m.exec(chunk)?.[1]
      if (data) onEvent(kind, JSON.parse(data))
    }
  }
}
