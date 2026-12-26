import { useEffect, useRef, useState } from 'react'
import { call, inCase } from '../api'
import { Icon } from '../components/Icon'
import { useSpeech } from '../components/Listen'
import { LANGUAGES, loadLang, translate, useText, type Lang } from '../i18n'
import { useCase } from '../state'

const QUESTIONS = ['Q1', 'Q2', 'Q3', 'Q4', 'Q5']
const MOST_SECONDS = 28 // Sarvam's direct speech service takes at most 30

export function Talk() {
  const { t, lang } = useText()
  const { data, act, fail, go, busy } = useCase()
  const [n, setN] = useState(0)
  const [speak, setSpeak] = useState<Lang>(lang)
  const [state, setState] = useState<'idle' | 'recording' | 'thinking'>('idle')
  const [seconds, setSeconds] = useState(0)
  const [typing, setTyping] = useState(false)
  const [text, setText] = useState('')
  const [blocked, setBlocked] = useState(false)
  const [note, setNote] = useState<string | null>()
  const [replay, setReplay] = useState<Record<string, string>>({})
  const recorder = useRef<MediaRecorder | null>(null)
  const question = QUESTIONS[n]
  const words = translate(speak, question)
  const speech = useSpeech(question, speak, words)
  const turns = data.turns.filter((x) => x.question_id === question)
  const leads = data.leads.filter((x) => x.status !== 'dismissed')

  useEffect(() => {
    if (state !== 'recording') return
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000)
    return () => clearInterval(timer)
  }, [state])
  useEffect(() => {
    if (seconds >= MOST_SECONDS) recorder.current?.stop()
  }, [seconds])
  useEffect(() => () => {
    recorder.current?.stream.getTracks().forEach((x) => x.stop())
  }, [])

  const save = async (form: FormData, blob?: Blob) => {
    form.set('question_id', question)
    form.set('language', speak)
    setState('thinking')
    const fresh = await act(() => call('POST', inCase('/turns'), form))
    setState('idle')
    if (!fresh) return
    setNote(fresh.note)
    setText('')
    setTyping(false)
    if (blob) setReplay((r) => ({ ...r, [fresh.turns[fresh.turns.length - 1].id]: URL.createObjectURL(blob) }))
  }
  const record = async () => {
    if (state === 'recording') return recorder.current?.stop()
    let stream: MediaStream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })
    } catch {
      setBlocked(true)
      setTyping(true)
      return
    }
    const type = ['audio/webm;codecs=opus', 'audio/mp4'].find((x) => MediaRecorder.isTypeSupported(x))
    const machine = new MediaRecorder(stream, type ? { mimeType: type } : undefined)
    const parts: Blob[] = []
    machine.ondataavailable = (e) => parts.push(e.data)
    machine.onstop = () => {
      stream.getTracks().forEach((x) => x.stop())
      const blob = new Blob(parts, { type: machine.mimeType.split(';')[0] })
      const form = new FormData()
      form.set('audio', blob, 'answer')
      save(form, blob).catch(fail)
    }
    recorder.current = machine
    setSeconds(0)
    setState('recording')
    machine.start()
  }
  const move = (to: number) => {
    setN(to)
    setNote(null)
    setText('')
  }

  return (
    <div className="stack">
      <div className="title-row">
        <div><h1 tabIndex={-1}>{t('talk.title')}</h1><p className="lead">{data.is_sample ? t('talk.sample') : t('talk.lead')}</p></div>
        <label className="select">{t('talk.speakIn')}
          <select value={speak} onChange={(e) => { const next = e.target.value as Lang; loadLang(next).catch(() => {}).then(() => setSpeak(next)) }} disabled={state !== 'idle'}>{LANGUAGES.map(([code, name]) => <option key={code} value={code}>{name}</option>)}</select>
        </label>
      </div>
      <div className="talk">
        <section className="ask">
          <p className="soft">{t('talk.count', { n: n + 1 })}</p>
          <h2 lang={speak}>{words}</h2>
          {speech.can && <button className="listen" aria-pressed={speech.on} onClick={speech.toggle}><Icon name={speech.on ? 'square' : 'sound'} /> {t(speech.on ? 'common.stop' : 'common.listen')}</button>}
          <button className={`mic ${state}`} onClick={record} disabled={state === 'thinking'}>
            <span className="mic-dot"><Icon name={state === 'recording' ? 'square' : 'mic'} size={44} /></span>
            <span>{t(state === 'recording' ? 'talk.recording' : state === 'thinking' ? 'talk.thinking' : 'talk.record')}{state === 'recording' && ` · ${MOST_SECONDS - seconds}`}</span>
          </button>
          {blocked && <p className="error" role="alert"><Icon name="alert" /> {t('talk.micBlocked')}</p>}
          {note && <p className="hint"><Icon name="info" /> {t(`error.${note}`)}</p>}
          {typing ? (
            <form className="stack tight" onSubmit={(e) => { e.preventDefault(); const form = new FormData(); form.set('text', text); save(form).catch(fail) }}>
              <label>{t('talk.typed')}<textarea rows={3} value={text} maxLength={3000} onChange={(e) => setText(e.target.value)} /></label>
              <button className="primary" disabled={!text.trim() || busy}>{t('talk.useTyped')}</button>
            </form>
          ) : <button className="link" onClick={() => setTyping(true)}>{t('talk.type')}</button>}
          {turns.map((turn) => (
            <blockquote key={turn.id}>
              <p className="soft">{t('talk.heard')}</p><p>{turn.transcript}</p>
              <div className="row">
                {replay[turn.id] && <button className="quiet small" onClick={() => new Audio(replay[turn.id]).play()}>{t('talk.play')}</button>}
                <button className="quiet small" onClick={() => act(() => call('DELETE', `/turns/${turn.id}`))}>{t('common.remove')}</button>
              </div>
            </blockquote>
          ))}
          <div className="row between">
            <button className="quiet" disabled={n === 0} onClick={() => move(n - 1)}>{t('common.back')}</button>
            {n < 4 ? <button className={turns.length ? 'primary' : 'quiet'} onClick={() => move(n + 1)}>{t(turns.length ? 'common.next' : 'common.skip')}</button> : <button className="primary" onClick={() => go('/case/papers')}>{t('talk.done')}</button>}
          </div>
        </section>
        <aside aria-labelledby="leads">
          <h2 id="leads">{t('talk.leads')}</h2>
          {leads.length === 0 && <p className="soft">{t('talk.noLeads')}</p>}
          <ul className="leads">
            {leads.map((x) => (
              <li key={x.id}>
                <span className="soft">{t(`lead.${x.kind}`)}{!x.certain && ` · ${t('talk.unsure')}`}</span>
                <strong>{x.value}</strong>
                <q>{x.quote}</q>
                {x.today && <span className="hint"><Icon name="info" /> {t('talk.today', { name: x.today })}</span>}
                {x.status === 'kept' ? <span className="ok"><Icon name="check" /> {t('talk.kept')}</span> : (
                  <span className="row">
                    <button className="quiet small" onClick={() => act(() => call('PATCH', `/leads/${x.id}`, { status: 'kept' }))}>{t('talk.keep')}</button>
                    <button className="quiet small" onClick={() => act(() => call('PATCH', `/leads/${x.id}`, { status: 'dismissed' }))}>{t('talk.dismiss')}</button>
                  </span>
                )}
              </li>
            ))}
          </ul>
          <button className="link" onClick={() => go('/case/papers')}>{t('talk.done')}</button>
        </aside>
      </div>
    </div>
  )
}
