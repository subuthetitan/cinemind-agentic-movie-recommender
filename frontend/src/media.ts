import { useEffect, useState } from 'react'
import { api, ImgSet, Media } from './api'

const full = new Map<string, Media>()
const posters = new Map<string, ImgSet | null>()
const listeners = new Set<() => void>()
let queue = new Set<string>(); let timer: number | undefined
const notify = () => listeners.forEach(f => f())

/** Batched, cache-only poster lookup: one request for every poster visible in the same tick. Never triggers a provider call. */
function enqueue(id: string) {
  if (posters.has(id)) return
  queue.add(id)
  if (timer) return
  timer = window.setTimeout(async () => {
    const ids = [...queue]; queue = new Set(); timer = undefined
    try {
      const r = await api<Record<string, { poster: ImgSet | null }>>('/media/batch?ids=' + ids.join(','))
      ids.forEach(i => posters.set(i, r[i]?.poster ?? null))
    } catch { ids.forEach(i => posters.set(i, null)) }
    notify()
  }, 25)
}

export function usePoster(id: string, enabled: boolean): ImgSet | null {
  const [, force] = useState(0)
  useEffect(() => { const f = () => force(x => x + 1); listeners.add(f); return () => { listeners.delete(f) } }, [])
  useEffect(() => { if (enabled) enqueue(id) }, [id, enabled])
  return enabled ? posters.get(id) ?? null : null
}

export function useMedia(id: string | undefined, resolve = true) {
  const [media, setMedia] = useState<Media | null>(id ? full.get(id) ?? null : null)
  const [loading, setLoading] = useState(false); const [err, setErr] = useState('')
  useEffect(() => {
    if (!id) return; setErr(''); const hit = full.get(id)
    if (hit && (hit.state === 'resolved' || hit.state === 'not_configured')) { setMedia(hit); return }
    let live = true; setLoading(true)
    api<Media>(`/media/${id}?resolve=${resolve}`).then(m => { full.set(id, m); posters.set(id, m.poster); if (live) { setMedia(m); notify() } })
      .catch(e => live && setErr(e.message)).finally(() => live && setLoading(false))
    return () => { live = false }
  }, [id, resolve])
  return { media, loading, err }
}
