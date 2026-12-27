import { useState } from 'react'
import { ApiError, call, type Facts } from '../api'
import { Guide } from '../components/Guide'
import { Icon } from '../components/Icon'
import { hasText, useText } from '../i18n'
import type { Go } from '../state'

export function Start({ go, estimate }: { go: Go; estimate: Facts }) {
  const { t, lang } = useText()
  const [agree, setAgree] = useState(false)
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)
  const begin = async () => {
    setBusy(true)
    setError(undefined)
    try {
      const made = await call<{ id: string; token: string }>('POST', '/cases', { language: lang, consent: true, consent_version: '2026-12-25', estimate })
      go('/case/papers', `${made.id}.${made.token}`)
    } catch (e) {
      const key = `error.${e instanceof ApiError ? e.code : 'offline'}`
      setError(hasText(key) ? key : 'error.offline')
      setBusy(false)
    }
  }
  return (
    <main className="narrow stack">
      <button className="brand" onClick={() => go('/', '')}><img src="/favicon.svg" alt="" width="28" height="28" />{t('app.name')}</button>
      <h1 tabIndex={-1}>{t('start.title')}</h1>
      <ul className="promise">{[1, 2, 3].map((n) => <li key={n}><Icon name="check" /> {t(`start.p${n}`)}</li>)}</ul>
      <Guide />
      <details><summary>{t('start.more')}</summary><dl className="notice">
        {(['what', 'why', 'who', 'when'] as const).map((k) => <div key={k}><dt>{t(`start.${k}`)}</dt><dd>{t(`start.${k}Text`)}</dd></div>)}
      </dl></details>
      <div className="choices"><label><input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} />{t('start.agree')}</label></div>
      {error && <p className="error" role="alert"><Icon name="alert" /> {t(error)}</p>}
      <div className="bar"><button className="primary big" disabled={!agree || busy} onClick={begin}>{t('start.go')}</button></div>
    </main>
  )
}
