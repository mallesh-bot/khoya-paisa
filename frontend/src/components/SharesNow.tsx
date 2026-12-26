import { useState } from 'react'
import { call, inCase } from '../api'
import { useText } from '../i18n'
import { useCase } from '../state'

/** The count the registrar confirmed after a split, bonus or merger. */
export function SharesNow() {
  const { t } = useText()
  const { data, act, busy } = useCase()
  const [count, setCount] = useState(String(data.facts.shares_now ?? ''))
  return (
    <form className="shares-now" onSubmit={(e) => { e.preventDefault(); act(() => call('PUT', inCase('/facts'), { ...data.facts, shares_now: Number(count) || undefined })) }}>
      <label>{t('q.shares_now')}<input inputMode="numeric" maxLength={9} value={count} onChange={(e) => setCount(e.target.value.replace(/\D/g, ''))} /></label>
      <button className="quiet" disabled={busy}>{t('common.save')}</button>
    </form>
  )
}
