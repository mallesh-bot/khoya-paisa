import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { ApiError, call, inCase, readKey, type CaseData, type Facts } from './api'
import { Icon } from './components/Icon'
import { translate, hasText, LangContext, loadLang, type Lang } from './i18n'
import { CaseContext, type Go } from './state'
import { ClaimFile } from './screens/ClaimFile'
import { Confirm } from './screens/Confirm'
import { Home } from './screens/Home'
import { Match } from './screens/Match'
import { Papers } from './screens/Papers'
import { Questions } from './screens/Questions'
import { Start } from './screens/Start'
import { Talk } from './screens/Talk'
import { Worth } from './screens/Worth'

const STEPS = { talk: Talk, papers: Papers, confirm: Confirm, questions: Questions, match: Match, file: ClaimFile }
type Step = keyof typeof STEPS

export function App({ start }: { start: Lang }) {
  const [path, setPath] = useState(location.pathname)
  const [lang, setLangState] = useState(start)
  const [estimate, setEstimate] = useState<Facts>({})
  const setLang = useCallback(async (next: Lang) => {
    try {
      await loadLang(next)
    } catch {
      return // no internet: stay in the present language
    }
    localStorage.setItem('lang', next)
    setLangState(next)
  }, [])
  const go: Go = useCallback((to, key) => {
    history.pushState(null, '', to + (key !== undefined ? key && `#${key}` : location.hash))
    setPath(to)
    scrollTo(0, 0)
  }, [])

  useEffect(() => {
    const back = () => setPath(location.pathname)
    addEventListener('popstate', back)
    return () => removeEventListener('popstate', back)
  }, [])
  useEffect(() => {
    document.documentElement.lang = lang === 'od' ? 'or' : lang // the web's own code for Odia
  }, [lang])
  useEffect(() => {
    document.querySelector<HTMLElement>('h1')?.focus({ preventScroll: true })
  }, [path])

  const step = /^\/case\/(\w+)$/.exec(path)?.[1] as Step | undefined
  return (
    <LangContext value={useMemo(() => ({ lang, setLang }), [lang, setLang])}>
      {path === '/' ? <Home go={go} /> : path === '/worth' ? <Worth go={go} onStart={setEstimate} /> : path === '/start' ? <Start go={go} estimate={estimate} /> : step && step in STEPS && readKey() ? <Case step={step} go={go} lang={lang} /> : <Missing go={go} lang={lang} />}
    </LangContext>
  )
}

function Missing({ go, lang, code }: { go: Go; lang: Lang; code?: string }) {
  return (
    <main className="narrow stack">
      <h1 tabIndex={-1}>{translate(lang, code === 'CASE_NOT_FOUND' ? 'error.CASE_NOT_FOUND' : code ? 'error.offline' : 'missing.title')}</h1>
      {!code && <p>{translate(lang, 'missing.text')}</p>}
      <div className="row">
        {code && code !== 'CASE_NOT_FOUND' && <button className="primary" onClick={() => location.reload()}>{translate(lang, 'common.tryAgain')}</button>}
        <button className={code && code !== 'CASE_NOT_FOUND' ? 'quiet' : 'primary'} onClick={() => go('/', '')}>{translate(lang, 'file.home')}</button>
      </div>
    </main>
  )
}

function Case({ step, go, lang }: { step: Step; go: Go; lang: Lang }) {
  const [data, setData] = useState<CaseData | null>(null)
  const [broken, setBroken] = useState<string>()
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)
  const latest = useRef(0)

  const fail = useCallback((e: unknown) => {
    const code = e instanceof ApiError ? e.code : 'offline'
    if (code === 'CASE_NOT_FOUND') setBroken(code)
    else setError(hasText(`error.${code}`) ? `error.${code}` : 'error.offline')
  }, [])
  const act = useCallback(async (work: () => Promise<CaseData>) => {
    const turn = ++latest.current
    setBusy(true)
    setError(undefined)
    try {
      const fresh = await work()
      if (turn === latest.current) setData(fresh)
      return fresh
    } catch (e) {
      fail(e)
      return null
    } finally {
      if (turn === latest.current) setBusy(false)
    }
  }, [fail])

  useEffect(() => {
    call('GET', inCase()).then(setData, (e) => setBroken(e.code ?? 'offline'))
  }, [])
  const reading = data?.documents.some((d) => d.status === 'reading')
  useEffect(() => {
    if (!reading) return
    const timer = setInterval(() => {
      const turn = latest.current
      call('GET', inCase()).then((fresh) => turn === latest.current && setData(fresh), () => {})
    }, 2000)
    return () => clearInterval(timer)
  }, [reading])
  useEffect(() => {
    setError(undefined)
    document.querySelector('nav [aria-current]')?.scrollIntoView({ block: 'nearest', inline: 'center' })
  }, [step, data === null])

  const t = (key: string) => translate(lang, key)
  if (broken) return <Missing go={go} lang={lang} code={broken} />
  const Screen = STEPS[step]
  const names = Object.keys(STEPS) as Step[]
  const at = names.indexOf(step)
  return (
    <>
      <a className="skip" href="#content" onClick={(e) => { e.preventDefault(); document.getElementById('content')?.focus() }}>{t('nav.skip')}</a>
      <header className="case-head">
        <button className="brand" onClick={() => go('/', '')}><img src="/favicon.svg" alt="" width="28" height="28" />{t('app.name')}</button>
        <nav aria-label={t('nav.steps')}>
          <ol>
            {names.map((name, i) => (
              <li key={name} className={i < at ? 'past' : ''}><button aria-current={name === step ? 'step' : undefined} onClick={() => go(`/case/${name}`)}><span className="num">{i + 1}</span><span className="name">{t(`step.${name}`)}</span></button></li>
            ))}
          </ol>
          <p className="where" aria-hidden="true">{translate(lang, 'nav.where', { n: at + 1, total: names.length })}: <strong>{t(`step.${step}`)}</strong></p>
        </nav>
      </header>
      {data?.is_sample && <p className="sample-note"><Icon name="info" /> {t('sample.banner')} {step === 'match' && !data.ready && t('sample.try')}</p>}
      <main id="content" tabIndex={-1}>
        {error && <p className="error" role="alert"><Icon name="alert" /> {t(error)}<button className="quiet small" onClick={() => setError(undefined)}>{t('common.close')}</button></p>}
        {data ? <CaseContext value={{ data, busy, act, fail, go }}><Screen /></CaseContext> : <div className="skeleton" role="status" aria-label={t('common.loading')}><i /><i /><i /></div>}
      </main>
      <footer className="case-foot"><p>{t('app.disclaimer')}</p></footer>
    </>
  )
}
