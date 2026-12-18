import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, ReactNode } from 'react'
import { api, ChatResult, Movie, Profile, Status } from './api'

export type Msg = { role: 'user' | 'assistant'; text: string; result?: ChatResult; error?: boolean }
type Meta = { genres: string[]; languages: string[]; moods: string[]; about: Record<string, string> }
type Ctx = {
  profileId: string; setProfileId: (id: string) => void; profiles: { id: string; name: string; is_demo: boolean }[]; refreshProfiles: () => Promise<void>
  profile: Profile | null; refreshProfile: () => Promise<void>
  status: Status | null; refreshStatus: () => Promise<void>; meta: Meta | null
  msgs: Msg[]; running: boolean; send: (text: string) => Promise<void>; newChat: () => void; lastResult: ChatResult | null
  setState: (m: Movie, state: 'liked' | 'disliked' | 'watched' | 'watchlist', value: boolean) => Promise<void>
  version: number; bump: () => void; ov: Record<string, Movie['state']>
  tray: string[]; toggleTray: (id: string) => void; clearTray: () => void
  toast: (m: string) => void; toastMsg: string
  theme: 'warm' | 'dark'; toggleTheme: () => void; shortlist: string[]; toggleShortlist: (id: string) => void; clearShortlist: () => void
}
const C = createContext<Ctx>(null as any)
export const useApp = () => useContext(C)

export function Provider({ children }: { children: ReactNode }) {
  const [profileId, setPid] = useState(localStorage.getItem('cm_profile') || 'demo')
  const [profiles, setProfiles] = useState<Ctx['profiles']>([])
  const [profile, setProfile] = useState<Profile | null>(null)
  const [status, setStatus] = useState<Status | null>(null)
  const [meta, setMeta] = useState<Meta | null>(null)
  const [msgs, setMsgs] = useState<Msg[]>([])
  const [running, setRunning] = useState(false)
  const [version, setVersion] = useState(0)
  const [ov, setOv] = useState<Record<string, Movie['state']>>({})
  const [tray, setTray] = useState<string[]>(JSON.parse(localStorage.getItem('cm_tray') || '[]'))
  const [toastMsg, setToast] = useState('')
  const [theme, setTheme] = useState<'warm' | 'dark'>((localStorage.getItem('cm_theme') as any) || 'warm')
  useEffect(() => { document.documentElement.dataset.theme = theme === 'dark' ? 'dark' : ''; localStorage.setItem('cm_theme', theme) }, [theme])
  const slKey = 'cm_shortlist_' + profileId
  const [shortlist, setShortlist] = useState<string[]>(JSON.parse(localStorage.getItem(slKey) || '[]'))
  useEffect(() => { setShortlist(JSON.parse(localStorage.getItem(slKey) || '[]')) }, [slKey])
  useEffect(() => { localStorage.setItem(slKey, JSON.stringify(shortlist)) }, [shortlist, slKey])
  const toggleShortlist = (id: string) => setShortlist(l => l.includes(id) ? l.filter(x => x !== id) : [...l, id].slice(-3))
  const conv = useRef<string | null>(null)
  const tt = useRef<number>()

  const toast = useCallback((m: string) => { setToast(m); window.clearTimeout(tt.current); tt.current = window.setTimeout(() => setToast(''), 3200) }, [])
  const bump = useCallback(() => setVersion(v => v + 1), [])
  const refreshProfiles = useCallback(async () => { setProfiles(await api('/profiles')) }, [])
  const refreshProfile = useCallback(async () => { try { setProfile(await api('/profiles/' + profileId)) } catch { setPid('demo') } }, [profileId])
  const refreshStatus = useCallback(async () => { setStatus(await api('/status')) }, [])
  useEffect(() => { refreshStatus().catch(() => {}); api('/meta').then(setMeta).catch(() => {}); refreshProfiles().catch(() => {}) }, [])
  useEffect(() => { refreshProfile() }, [profileId, version])
  useEffect(() => { localStorage.setItem('cm_tray', JSON.stringify(tray)) }, [tray])

  const setProfileId = (id: string) => { localStorage.setItem('cm_profile', id); setPid(id); conv.current = null; setMsgs([]); setOv({}); bump() }
  const newChat = () => { conv.current = null; setMsgs([]) }
  const send = useCallback(async (text: string) => {
    if (!text.trim() || running) return
    setMsgs(m => [...m, { role: 'user', text }]); setRunning(true)
    try {
      const r = await api<ChatResult>('/chat', { method: 'POST', body: { profile_id: profileId, message: text, conversation_id: conv.current } })
      conv.current = r.conversation_id
      setMsgs(m => [...m, { role: 'assistant', text: r.response.intro, result: r }])
    } catch (e: any) {
      setMsgs(m => [...m, { role: 'assistant', text: 'Request failed: ' + e.message, error: true }])
    } finally { setRunning(false) }
  }, [profileId, running])
  const setState: Ctx['setState'] = async (m, state, value) => {
    const r = await api(`/movies/${m.id}/state`, { method: 'POST', body: { profile_id: profileId, state, value } })
    setOv(o => ({ ...o, [m.id]: r.state })); bump()
    const label: Record<string, string> = { liked: 'Liked', disliked: 'Disliked', watched: 'Marked watched', watchlist: 'Watchlist' }
    toast(`${m.title}: ${value ? label[state] : label[state] + ' removed'}`)
  }
  const toggleTray = (id: string) => setTray(t => t.includes(id) ? t.filter(x => x !== id) : [...t.slice(-2), id])
  const lastResult = useMemo(() => [...msgs].reverse().find(m => m.result)?.result || null, [msgs])
  const value: Ctx = { profileId, setProfileId, profiles, refreshProfiles, profile, refreshProfile, status, refreshStatus, meta, msgs, running, send, newChat, lastResult,
    setState, version, bump, ov, tray, toggleTray, clearTray: () => setTray([]), toast, toastMsg,
    theme, toggleTheme: () => setTheme(t => t === 'dark' ? 'warm' : 'dark'), shortlist, toggleShortlist, clearShortlist: () => setShortlist([]) }
  return <C.Provider value={value}>{children}</C.Provider>
}
