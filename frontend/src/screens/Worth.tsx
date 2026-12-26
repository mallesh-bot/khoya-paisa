import { useState } from 'react'
import front from '../../../samples/certificate_front.jpg'
import limits from '../../../backend/app/core/limits.json'
import renamed from '../../../backend/app/core/old_companies.json'
import type { Facts } from '../api'
import { Exchanges } from '../components/Exchanges'
import { Icon } from '../components/Icon'
import { Pencil } from '../components/Pencil'
import { rupees, useText } from '../i18n'
import type { Go } from '../state'
import { judge, newName, type Answer } from '../worth'

const QUICK = limits.transmission.quick_paise

/** Runs only on this device. The answers reach the server when the family agrees and starts a claim. */
export function Worth({ go, onStart }: { go: Go; onStart: (facts: Facts) => void }) {
  const { t } = useText()
  const [company, setCompany] = useState('')
  const [shares, setShares] = useState('')
  const [changed, setChanged] = useState<Answer>()
  const [price, setPrice] = useState('')
  const [listed, setListed] = useState(true)
  const pricePaise = Math.round(Number(price) * 100)
  const { kind, paise } = judge(Number(shares), pricePaise, changed, listed, QUICK)
  const today = newName(company, renamed)
  const start = () => {
    onStart(kind === 'empty' ? {} : listed ? { shares_changed: changed, traded: 'yes', price_paise: pricePaise } : { shares_changed: changed, traded: 'no' })
    go('/start', '')
  }
  return (
    <main className="stack">
      <button className="brand" onClick={() => go('/', '')}><img src="/favicon.svg" alt="" width="28" height="28" />{t('app.name')}</button>
      <div className="stack tight">
        <h1 tabIndex={-1}>{t('worth.title')}</h1>
        <p className="lead">{t('worth.lead')}</p>
      </div>
      <div className="worth">
        <figure className="look">
          <figcaption>{t('worth.look')}</figcaption>
          <div className="marked-paper"><img src={front} alt={t('home.paperAlt')} width="1600" height="1130" /><Pencil marks={['company', 'shares']} /><span className="remark" style={{ left: '87%', top: '14%' }}>1</span><span className="remark" style={{ left: '20%', top: '57%' }}>2</span></div>
          <p className="soft">{t('worth.lookNote')}</p>
        </figure>
        <ol className="asks">
          <li>
            <label>{t('worth.company')}<input maxLength={100} autoComplete="off" value={company} onChange={(e) => setCompany(e.target.value)} /></label>
            {today && <p className="hint" role="status"><Icon name="info" /> {t('talk.today', { name: today })}</p>}
          </li>
          <li><label>{t('worth.shares')}<input className="short" inputMode="numeric" maxLength={9} value={shares} onChange={(e) => setShares(e.target.value.replace(/\D/g, ''))} /></label></li>
          <li><fieldset className="choices three"><legend>{t('q.shares_changed')}</legend>
            {(['yes', 'no', 'unknown'] as const).map((a) => <label key={a}><input type="radio" name="changed" checked={changed === a} onChange={() => setChanged(a)} />{t(`common.${a}`)}</label>)}
          </fieldset></li>
          <li className="stack tight">
            <label>{t('worth.price')}<input className="short" type="number" min="0.01" step="0.01" inputMode="decimal" disabled={!listed} value={price} onChange={(e) => setPrice(e.target.value)} /></label>
            <Exchanges />
            <label className="attach"><input type="checkbox" checked={!listed} onChange={(e) => setListed(!e.target.checked)} />{t('q.price.notFound')}</label>
          </li>
        </ol>
        <section className={`estimate ${kind}`} aria-labelledby="verdict">
          <h2 id="verdict" aria-live="polite">{t(`worth.${kind}`)}</h2>
          {paise && <p className="amount">{rupees(paise)}</p>}
          <p>{t(`worth.${kind}Text`, { limit: rupees(QUICK) })}</p>
          {kind === 'likely' && changed !== 'no' && <p className="warn-text">{t('worth.changed')}</p>}
          {kind !== 'empty' && <p className="soft">{t('worth.estimate')}</p>}
          <button className={kind === 'empty' ? 'link' : 'primary big'} onClick={start}>{t(kind === 'empty' ? 'worth.skip' : 'worth.start')}</button>
        </section>
      </div>
    </main>
  )
}
