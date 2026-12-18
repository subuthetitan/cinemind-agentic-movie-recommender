import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowLeft, ArrowRight, ChevronDown, GitCompare, RotateCcw, Sparkles } from 'lucide-react'
import { Answers, api, CurateResult, DEFAULT_ANSWERS, Options, PickCard, sse, TraceEvent } from '../api'
import { useApp } from '../state'
import { useMedia } from '../media'
import Poster from '../components/Poster'
import DNAChart from '../components/DNAChart'
import RatingsPanel from '../components/RatingsPanel'
import { CuratorActions, TmdbNotice, TrailerButton } from '../components/FilmBits'
import { Marquee, Reel } from '../components/Art'

const DURATIONS: [string, number | null][] = [['Under 100 min', 100], ['Under 120', 120], ['Under 150', 150], ['Under 180', 180], ['Any length', null]]
const CTX_LABEL: Record<string, string> = { solo: 'Just me', friends: 'Friends', date: 'A date', family: 'Family', parents: 'My parents', background: 'Background comfort', marathon: 'A marathon night' }
const INTENSITY = ['', 'Keep it gentle', 'Mostly light', 'Some weight is fine', 'Bring the intensity', 'Hit me with everything']
const SCENES = ['How you feel', 'How you want to feel', 'Tonight', 'Time & energy']

function Chips({ items, sel, max, onChange, label }: { items: { id: string; label: string }[]; sel: string[]; max: number; onChange: (v: string[]) => void; label: string }) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap gap-2.5">
      {items.map(i => {
        const on = sel.includes(i.id)
        return <button key={i.id} type="button" className="chip chip-btn" aria-pressed={on} data-testid={`opt-${i.id}`} disabled={!on && sel.length >= max}
          onClick={() => onChange(on ? sel.filter(x => x !== i.id) : [...sel, i.id])}>{i.label}</button>
      })}
    </div>
  )
}

export default function Tonight() {
  const { profileId, profile, status, version, bump } = useApp()
  const nav = useNavigate()
  const key = (k: string) => `cm_${k}_${profileId}`
  const [opts, setOpts] = useState<Options | null>(null)
  const [answers, setAnswers] = useState<Answers>(DEFAULT_ANSWERS)
  const [stage, setStage] = useState<'init' | 'welcome' | 0 | 1 | 2 | 3 | 'curating' | 'reveal'>('init')
  const [events, setEvents] = useState<TraceEvent[]>([])
  const [result, setResult] = useState<CurateResult | null>(null)
  const [err, setErr] = useState('')
  const returning = useRef(false)

  useEffect(() => { api<Options>('/onboarding/options').then(setOpts).catch(e => setErr(e.message)) }, [])
  useEffect(() => {
    let live = true
    const saved = localStorage.getItem(key('answers')); const run = localStorage.getItem(key('run'))
    returning.current = localStorage.getItem(key('onboarded')) === '1'
    setAnswers(saved ? { ...DEFAULT_ANSWERS, ...JSON.parse(saved) } : DEFAULT_ANSWERS); setResult(null)
    if (run && returning.current) api<CurateResult>('/curate/' + run).then(r => { if (live) { setResult(r); setStage('reveal') } }).catch(() => live && setStage('welcome'))
    else setStage('welcome')
    return () => { live = false }
  }, [profileId])  // eslint-disable-line

  const set = useCallback(<K extends keyof Answers>(k: K, v: Answers[K]) => setAnswers(a => { const n = { ...a, [k]: v }; localStorage.setItem(key('answers'), JSON.stringify(n)); return n }), [profileId])  // eslint-disable-line

  const curate = useCallback(async () => {
    setStage('curating'); setEvents([]); setErr(''); localStorage.setItem(key('onboarded'), '1'); localStorage.setItem(key('answers'), JSON.stringify(answers))
    try {
      await sse('/curate/stream', { profile_id: profileId, answers }, (kind, data) => {
        if (kind === 'node') setEvents(e => [...e, ...data.events])
        else if (kind === 'result') { setResult(data); localStorage.setItem(key('run'), data.run_id); setStage('reveal') }
        else if (kind === 'error') throw new Error(data.message)
      })
    } catch (e: any) { setErr(e.message); setStage(3) }
  }, [answers, profileId])  // eslint-disable-line

  if (stage === 'init' || !opts) return <div className="skeleton h-[60vh]" aria-busy="true">{err && <p className="p-4 text-bad">Could not reach the API: {err}</p>}</div>
  if (stage === 'reveal' && result) return <Reveal result={result} onAgain={() => setStage('welcome')} onEdit={() => setStage(0)} />

  const immersive = stage !== 'curating'
  return (
    <div className="fixed inset-0 z-40 overflow-y-auto bg-ink page-in" data-testid="immersive" role="region" aria-label="Movie night questionnaire">
      <div className="curtain h-3" aria-hidden />
      <div className="mx-auto flex min-h-[calc(100vh-12px)] max-w-[820px] flex-col px-5 py-6">
        <div className="flex items-center justify-between">
          <Link to="/library" className="flex items-center gap-2 font-display text-lg"><Reel className="h-6 w-6 text-ember" /> CineMind</Link>
          <div className="flex gap-2"><button className="chip chip-btn !py-1" onClick={() => nav('/library')}>Skip to the library</button></div>
        </div>
        {stage === 'welcome' && (
          <div className="my-auto grid items-center gap-8 py-8 md:grid-cols-[1fr_340px]">
            <div>
              <div className="hand text-2xl">{returning.current ? `Welcome back${profile && !profile.is_demo ? ', ' + profile.name : ''}.` : 'Come in, take a seat.'}</div>
              <h1 className="mt-1 text-4xl leading-[1.05] sm:text-5xl" data-testid="welcome-title">Tonight, I'll be your film curator.</h1>
              <p className="mt-4 max-w-[46ch] text-lg text-mute">No endless rows to scroll. Tell me how you feel, how you'd like to feel afterwards, and who's on the sofa — I'll lay out a small screening, and show you exactly how I chose it.</p>
              <div className="mt-6 flex flex-wrap gap-3">
                <button className="btn btn-primary !min-h-12 !px-6 !text-base" onClick={() => setStage(0)} data-testid="begin" autoFocus>{returning.current ? 'Replay the questions' : 'Begin'} <ArrowRight size={16} /></button>
                {returning.current && <button className="btn !min-h-12" onClick={curate} data-testid="skip-questions"><Sparkles size={15} /> Use my last answers</button>}
              </div>
              <p className="mt-4 text-xs text-mute">{status?.mode === 'live' ? 'Live AI mode.' : 'Offline demo mode: the curator is rule-based and runs entirely on this machine.'} Your answers stay in this browser and the local database.</p>
            </div>
            <Marquee className="w-full" />
          </div>
        )}
        {typeof stage === 'number' && (
          <Scene n={stage} answers={answers} set={set} opts={opts} err={err}
            onBack={() => setStage(stage === 0 ? 'welcome' : ((stage - 1) as 0 | 1 | 2))} onNext={() => stage === 3 ? curate() : setStage((stage + 1) as 1 | 2 | 3)} goto={s => setStage(s as 0 | 1 | 2 | 3)} />)}
        {stage === 'curating' && <Curating events={events} />}
      </div>
    </div>
  )
}

function Scene({ n, answers, set, opts, onBack, onNext, goto, err }: { n: number; answers: Answers; set: <K extends keyof Answers>(k: K, v: Answers[K]) => void; opts: Options; onBack: () => void; onNext: () => void; goto: (n: number) => void; err: string }) {
  const h = useRef<HTMLHeadingElement>(null); useEffect(() => { h.current?.focus() }, [n])
  const titles = ['How are you feeling right now?', 'How do you want to feel when the credits roll?', "Who's watching tonight, and what's off the table?", 'How much time and energy do you have?']
  const hints = ['Pick up to four, or none. This is where you are now.', 'Up to three. This is where you want to land — it is a separate question from your mood, and it steers the picks differently.',
    'Content limits are hard rules: anything that breaks one is never shown. I will not assume anything you do not tick.', 'These are limits and dials, not a quiz.']
  return (
    <div className="my-auto py-6" key={n}>
      <nav aria-label="Questionnaire progress" className="mb-6">
        <ol className="flex gap-2" role="list">
          {SCENES.map((s, i) => <li key={s} className="flex-1"><button type="button" onClick={() => goto(i)} aria-current={i === n ? 'step' : undefined} className="block w-full text-left" data-testid={`step-${i}`}>
            <span className={`block h-1.5 rounded-full ${i <= n ? 'bg-ember' : 'bg-line'}`} /><span className={`mt-1 hidden text-xs sm:block ${i === n ? 'text-text' : 'text-mute'}`}>{i + 1}. {s}</span></button></li>)}
        </ol>
        <div role="progressbar" aria-valuemin={1} aria-valuemax={4} aria-valuenow={n + 1} aria-label={`Scene ${n + 1} of 4`} className="mt-2 text-xs text-mute sm:hidden">Scene {n + 1} of 4</div>
      </nav>
      <div className="page-in">
        <h2 ref={h} tabIndex={-1} className="text-3xl leading-tight outline-none sm:text-4xl" data-testid="scene-title">{titles[n]}</h2>
        <p className="mb-6 mt-2 max-w-[56ch] text-mute">{hints[n]}</p>
        {n === 0 && <Chips items={opts.moods} sel={answers.moods} max={4} onChange={v => set('moods', v)} label="Current mood" />}
        {n === 1 && <Chips items={opts.feelings} sel={answers.feelings} max={3} onChange={v => set('feelings', v)} label="Desired aftertaste" />}
        {n === 2 && <div className="space-y-6">
          <div role="radiogroup" aria-label="Who is watching" className="flex flex-wrap gap-2.5">{opts.contexts.map(c => <button key={c} type="button" role="radio" aria-checked={answers.context === c} aria-pressed={answers.context === c} className="chip chip-btn" data-testid={`ctx-${c}`} onClick={() => set('context', c)}>{CTX_LABEL[c]}</button>)}</div>
          {(answers.context === 'family' || answers.context === 'parents') && <p className="hand text-lg">I won't assume anyone's age. If kids are watching, tick “Family-friendly only” below.</p>}
          <div><div className="label mb-2">Hard content limits (optional)</div>
            <Chips items={opts.content_limits} sel={answers.content_limits} max={6} onChange={v => set('content_limits', v)} label="Content limits" /></div></div>}
        {n === 3 && <div className="space-y-7">
          <div><div className="label mb-2">Time available</div><div role="radiogroup" aria-label="Maximum runtime" className="flex flex-wrap gap-2.5">{DURATIONS.map(([l, v]) => <button key={l} type="button" role="radio" aria-checked={answers.max_runtime === v} aria-pressed={answers.max_runtime === v} className="chip chip-btn" onClick={() => set('max_runtime', v)}>{l}</button>)}</div></div>
          <div><div className="label mb-2">Pacing</div><div role="radiogroup" aria-label="Pacing" className="flex flex-wrap gap-2.5">{(['slow', 'balanced', 'brisk'] as const).map(p => <button key={p} type="button" role="radio" aria-checked={answers.pacing === p} aria-pressed={answers.pacing === p} className="chip chip-btn" onClick={() => set('pacing', p)}>{p === 'slow' ? 'Slow burn' : p === 'brisk' ? 'Brisk' : 'Balanced'}</button>)}</div></div>
          <div><label htmlFor="int" className="label mb-2 block">Emotional intensity I can take: <b className="text-text">{INTENSITY[answers.intensity_tolerance]}</b> ({answers.intensity_tolerance}/5)</label>
            <input id="int" type="range" min={1} max={5} value={answers.intensity_tolerance} onChange={e => set('intensity_tolerance', +e.target.value)} className="w-full accent-[var(--c-ember)]" data-testid="intensity" /></div>
          <div><label htmlFor="nov" className="label mb-2 flex justify-between"><span>Something familiar</span><span>Something experimental</span></label>
            <input id="nov" type="range" min={0} max={100} value={Math.round(answers.novelty * 100)} onChange={e => set('novelty', +e.target.value / 100)} className="w-full accent-[var(--c-ember)]" /></div>
          <label className="flex cursor-pointer items-center gap-3"><input type="checkbox" className="h-5 w-5 accent-[var(--c-ember)]" checked={answers.surprise} onChange={e => set('surprise', e.target.checked)} data-testid="surprise" /><span>Surprise me <span className="text-mute">— the headline pick leans toward the unexpected</span></span></label>
          <div><label htmlFor="note" className="label mb-1 block">Anything else? (optional)</label><input id="note" className="input" maxLength={200} value={answers.note} onChange={e => set('note', e.target.value)} placeholder="e.g. something by the sea, rainy-day vibes" /></div></div>}
      </div>
      {err && <p className="mt-4 rounded-lg border border-bad p-3 text-sm text-bad" role="alert">The curator could not finish: {err}</p>}
      <div className="mt-8 flex items-center justify-between">
        <button className="btn" onClick={onBack} data-testid="back"><ArrowLeft size={15} /> Back</button>
        <button className="btn btn-primary !min-h-11 !px-5" onClick={onNext} data-testid="next">{n === 3 ? <>Curate my night <Sparkles size={15} /></> : <>Next <ArrowRight size={15} /></>}</button>
      </div>
    </div>
  )
}

function Curating({ events }: { events: TraceEvent[] }) {
  return (
    <div className="my-auto py-8" role="status" aria-live="polite" data-testid="curating">
      <div className="flex items-center gap-3"><Reel className="h-10 w-10 text-ember" spin /><h2 className="text-3xl">The curator is at work…</h2></div>
      <p className="mt-2 text-sm text-mute">Each line below is a LangGraph node that has actually just finished, streamed live from the server. Nothing is staged.</p>
      <ol className="mt-5 space-y-2">{events.map((e, i) => <li key={i} className="panel flex items-baseline justify-between gap-3 px-4 py-2.5 text-sm" data-testid="curate-event"><span><b className="font-display">{e.node.replace(/_/g, ' ')}</b> <span className="text-mute">{e.summary}</span></span><span className="shrink-0 tabular-nums text-xs text-mute">{e.duration_ms} ms</span></li>)}</ol>
    </div>
  )
}

function Hero({ c }: { c: PickCard }) {
  const m = c.movie; const { media, loading } = useMedia(m.id, true); const { toggleTray, tray } = useApp()
  return (
    <article className="panel relative overflow-hidden" data-testid="top-pick" data-movie-id={m.id}>
      {media?.backdrop && <img src={media.backdrop.src} alt="" aria-hidden className="absolute inset-0 h-full w-full object-cover opacity-15" loading="lazy" />}
      <div className="relative grid gap-6 p-5 sm:p-7 md:grid-cols-[240px_1fr]">
        <div><Link to={`/movie/${m.id}`} aria-label={`Open ${m.title}`}><Poster m={m} priority className="w-full max-w-[240px]" /></Link></div>
        <div className="min-w-0">
          <div className="hand">{c.section_title}</div>
          <h2 className="text-4xl leading-[1.05] sm:text-5xl"><Link to={`/movie/${m.id}`}>{m.title}</Link></h2>
          <div className="mt-1 text-sm text-mute">{m.year} · {m.runtime_min ? `${m.runtime_min} min (editorial est.)` : 'runtime unknown'} · {m.genres.join(', ')} · {m.language}</div>
          <p className="mt-3 max-w-[60ch] text-lg leading-relaxed">{m.synopsis}</p>
          <div className="mt-4 grid gap-5 lg:grid-cols-2">
            <div data-testid="why-tonight"><div className="label mb-1">Why this, tonight</div>
              <ul className="list-disc space-y-1 pl-5 text-sm">{c.why.map((w, i) => <li key={i}>{w}</li>)}</ul>
              {c.might_not_fit.length > 0 && <><div className="label mb-1 mt-3 text-amber">Reasons it might not fit</div><ul className="list-disc space-y-1 pl-5 text-sm text-mute" data-testid="might-not-fit">{c.might_not_fit.map((w, i) => <li key={i}>{w}</li>)}</ul></>}
              <p className="mt-2 text-xs text-mute">Every reason cites a dataset field (mood tags, intensity, runtime) and was re-verified by the verification node. {c.criterion && `Picked by: ${c.criterion}.`}</p></div>
            <div className="flex flex-col items-start gap-3"><DNAChart dna={c.dna} name={m.title} size={230} /></div>
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-2"><TrailerButton m={m} /><CuratorActions m={m} />
            <button className="btn" aria-pressed={tray.includes(m.id)} onClick={() => toggleTray(m.id)} data-testid={`compare-${m.id}`}><GitCompare size={14} /> Compare</button></div>
          <div className="mt-4"><RatingsPanel media={media} m={m} loading={loading} /></div>
        </div>
      </div>
    </article>
  )
}

function Small({ c }: { c: PickCard }) {
  const m = c.movie
  return (
    <article className={`panel flex gap-3 p-3 ${c.deferred ? 'opacity-90' : ''}`} data-testid="pick-card" data-section={c.section} data-movie-id={m.id}>
      <Link to={`/movie/${m.id}`} className="block w-[96px] shrink-0" aria-label={`Open ${m.title}`}><Poster m={m} /></Link>
      <div className="min-w-0 flex-1">
        <div className="hand leading-none">{c.section_title}</div>
        <h3 className="text-lg leading-tight"><Link to={`/movie/${m.id}`} className="hover:text-amber">{m.title}</Link> <span className="text-sm text-mute">{m.year}</span></h3>
        <p className="mt-1 line-clamp-2 text-sm text-mute">{c.why[0]}</p>
        <p className="mt-0.5 text-xs text-mute">{c.section_blurb}</p>
        {c.section === 'outside' && <p className="mt-1 text-xs text-mute">Novelty {c.novelty.score.toFixed(2)} (decade {c.novelty.components.decade}, genre {c.novelty.components.genre}, international {c.novelty.components.international}).</p>}
        {c.deferred && <p className="mt-1 text-xs text-amber">Not tonight: {c.defer_reasons.join('; ')}</p>}
        <div className="mt-2 flex flex-wrap gap-1.5"><TrailerButton m={m} small /><CuratorActions m={m} small /></div>
      </div>
    </article>
  )
}

function Reveal({ result, onAgain, onEdit }: { result: CurateResult; onAgain: () => void; onEdit: () => void }) {
  const recs = result.response.recommendations; const { status } = useApp()
  const hero = recs.find(r => r.section === 'perfect'); const rest = recs.filter(r => r !== hero)
  const order = ['comforting', 'outside', 'gem', 'more', 'later']; const groups = order.map(s => [s, rest.filter(r => r.section === s)] as const).filter(([, l]) => l.length)
  const [panel, setPanel] = useState(false)
  return (
    <div className="space-y-8 page-in" data-testid="reveal">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div><div className="hand text-2xl">tonight's screening</div><h1 className="text-3xl sm:text-4xl">Your night, curated</h1>
          <p className="mt-1 max-w-[62ch] text-mute" data-testid="intro">{result.response.intro}</p></div>
        <div className="flex gap-2"><button className="btn" onClick={onEdit} data-testid="revise"><ArrowLeft size={14} /> Revise answers</button><button className="btn" onClick={onAgain} data-testid="replay"><RotateCcw size={14} /> Replay</button></div>
      </header>
      {status?.mode !== 'live' && <div className="rounded-lg border border-dashed border-amber p-2.5 text-sm text-mute" data-testid="offline-banner">Offline demo mode — rule-based curator, no LLM called. Everything below is computed from the local editorial dataset.</div>}
      {!hero && <div className="panel p-6" data-testid="no-results"><h2 className="text-2xl">Nothing fits all of your limits</h2><ul className="mt-2 list-disc pl-5 text-mute">{result.response.limitations.map((l, i) => <li key={i}>{l}</li>)}</ul></div>}
      {hero && <Hero c={hero} />}
      {groups.length > 0 && <section aria-label="More picks for tonight"><h2 className="text-2xl">The rest of the programme</h2><p className="mb-3 text-sm text-mute">Each pick below was chosen by a different rule — the rule is named on the card.</p>
        <div className="grid gap-4 md:grid-cols-2">{groups.flatMap(([, l]) => l).map(c => <Small key={c.movie.id} c={c} />)}</div></section>}
      <section className="panel" aria-label="How we found your movies">
        <button className="flex w-full items-center justify-between p-4 text-left" aria-expanded={panel} onClick={() => setPanel(!panel)} data-testid="workflow-toggle"><h2 className="text-xl">How we found your movies</h2><ChevronDown className={panel ? 'rotate-180' : ''} /></button>
        {panel && <Workflow r={result} />}
      </section>
      <ul className="list-disc space-y-0.5 pl-5 text-xs text-mute">{result.response.limitations.map((l, i) => <li key={i}>{l}</li>)}</ul>
      <TmdbNotice />
    </div>
  )
}

function Workflow({ r }: { r: CurateResult }) {
  const p = r.panel
  return (
    <div className="grid gap-6 border-t border-line p-4 lg:grid-cols-2" data-testid="workflow-panel">
      <div className="space-y-3 text-sm">
        <div><div className="label mb-1">Your preferences (as the agent read them)</div><div className="flex flex-wrap gap-1.5">{[...p.preferences.moods.map(m => 'mood: ' + m), ...p.preferences.feelings.map(m => 'want to feel: ' + m), 'with: ' + p.preferences.context, ...p.preferences.content_limits, p.preferences.max_runtime ? `≤ ${p.preferences.max_runtime} min` : 'any length', `intensity ≤ ${p.preferences.intensity_tolerance}`].map(x => <span key={x} className="chip">{x}</span>)}</div></div>
        <div><div className="label mb-1">Retrieval</div><p className="text-mute">{p.retrieved} candidates via {p.tools.join(', ')}; {p.queries.length} tool call(s); {p.attempts} attempt(s) (refine loop max 2).</p></div>
        <div><div className="label mb-1">Hard filters</div><p className="text-mute">{p.filters?.runtime_max ? `runtime ≤ ${p.filters.runtime_max} min; ` : ''}{p.filters?.content_limits?.join(', ') || 'no content limits'}; {p.filters?.exclude_ids?.length || 0} watched/disliked excluded; {p.excluded} candidate(s) removed.</p></div>
        <div><div className="label mb-1">Ranking criteria (weights)</div><ul className="grid grid-cols-2 gap-x-4 text-xs">{Object.entries(p.ranking_weights).map(([k, w]) => <li key={k} className="flex justify-between"><span className="text-mute">{k.replace(/_/g, ' ')}</span><span className="tabular-nums">{w > 0 ? '+' : ''}{w}</span></li>)}</ul></div>
        <div><div className="label mb-1">Verification</div><p className="text-mute">{p.checks?.claims_passed}/{p.checks?.claims_checked} explanation claims re-checked against the dataset; {p.checks?.rejected?.length || 0} pick(s) rejected. Taste used: {p.taste.liked} liked, {p.taste.journal} journal entries.</p></div>
      </div>
      <div><div className="label mb-1">Real node events ({r.total_ms} ms total)</div>
        <ol className="space-y-1.5 text-xs">{r.trace.map((e, i) => <li key={i} className="flex gap-2"><span className={e.status === 'ok' ? 'text-ok' : e.status === 'skipped' ? 'text-amber' : 'text-bad'}>{e.status}</span><span><b>{e.node}</b>{e.tool ? <span className="text-mute"> [{e.tool}]</span> : null} <span className="text-mute">{e.summary}</span></span></li>)}</ol></div>
    </div>
  )
}
