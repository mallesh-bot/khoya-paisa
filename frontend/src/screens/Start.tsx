import { useState } from 'react'
import { ApiError, call, type Facts } from '../api'
import { Icon } from '../components/Icon'
import { LangPicker, ComputerNote } from '../components/LangPicker'
import { hasText, useText } from '../i18n'
import type { Go } from '../state'

export function Start({ go, estimate }: { go: Go; estimate: Facts }) {
  const { t, lang } = useText()
  const [agree, setAgree] = useState(false)
  const [mine, setMine] = useState(false)
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)
  const begin = async () => {
    setBusy(true)
    setError(undefined)
    try {
      const made = await call<{ id: string; token: string }>('POST', '/cases', { language: lang, consent: true, consent_version: '2026-12-25', estimate })
      go('/case/talk', `${made.id}.${made.token}`)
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
      <LangPicker />
      <ComputerNote />
      <dl className="notice">
        {(['what', 'why', 'who', 'when'] as const).map((k) => <div key={k}><dt>{t(`start.${k}`)}</dt><dd>{t(`start.${k}Text`)}</dd></div>)}
      </dl>
      <div className="choices">
        <label><input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} />{t('start.agree')}</label>
        <label><input type="checkbox" checked={mine} onChange={(e) => setMine(e.target.checked)} />{t('start.mine')}</label>
      </div>
      <p className="soft"><Icon name="alert" /> {t('start.warning')}</p>
      {error && <p className="error" role="alert"><Icon name="alert" /> {t(error)}</p>}
      <button className="primary big" disabled={!agree || !mine || busy} onClick={begin}>{t('start.go')}</button>
    </main>
  )
}
