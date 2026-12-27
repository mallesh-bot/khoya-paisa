import { useState } from 'react'
import front from '../../../samples/certificate_front.jpg'
import { call } from '../api'
import { Guide } from '../components/Guide'
import { Icon } from '../components/Icon'
import { ComputerNote, LangPicker } from '../components/LangPicker'
import { Pencil } from '../components/Pencil'
import { useText } from '../i18n'
import type { Go } from '../state'

export function Home({ go }: { go: Go }) {
  const { t, lang } = useText()
  const [busy, setBusy] = useState(false)
  const [failed, setFailed] = useState(false)
  const sample = async () => {
    setBusy(true)
    setFailed(false)
    try {
      const made = await call<{ id: string; token: string }>('POST', `/sample?language=${lang}`)
      go('/case/match', `${made.id}.${made.token}`)
    } catch {
      setFailed(true)
      setBusy(false)
    }
  }
  const actions = (
    <div className="row">
      <button className="primary big" onClick={() => go('/start', '')}>{t('home.start')}</button>
      <button className="quiet big" onClick={sample} disabled={busy}>{busy ? t('common.loading') : t('home.sample')}</button>
    </div>
  )
  return (
    <main className="home">
      <header className="masthead">
        <span>{t('app.name')}</span>
        <LangPicker bare />
      </header>
      <ComputerNote />
      <section className="opening">
        <h1 tabIndex={-1}>{t('home.title')}</h1>
        <div>
          <p>{t('home.lead')}</p>
          {actions}
          <Guide />
          {failed && <p className="error" role="alert"><Icon name="alert" /> {t('error.offline')}</p>}
        </div>
      </section>
      <section className="marked" aria-label={t('home.paperAlt')}>
        <div className="marked-paper"><img src={front} width="1600" height="1130" alt={t('home.paperAlt')} /><Pencil marks={['company', 'tick', 'holder', 'shares', 'serials']} /></div>
        <ul>
          <li className="on-name">{t('note.name')}</li>
          <li className="on-count">{t('note.count')}</li>
          <li className="on-sum"><b>500 × ₹412.50 = <u>₹2,06,250</u></b> {t('note.sum')}</li>
        </ul>
      </section>
      <section className="compare" aria-labelledby="compare">
        <h2 id="compare">{t('names.title')}</h2>
        <table>
          <tbody>
            <tr><th colSpan={3} scope="colgroup">{t('names.old')}</th></tr>
            <tr className="typed"><td>K.</td><td>VENKAT</td><td>RAO</td></tr>
            <tr><th colSpan={3} scope="colgroup">{t('names.new')}</th></tr>
            <tr className="typed"><td>K<i>ONDAPALLI</i></td><td>VENKAT<i>A</i></td><td>RAO</td></tr>
            <tr className="remarks"><td>{t('names.initial')}</td><td>{t('names.letter')}</td><td>{t('names.same')}</td></tr>
          </tbody>
        </table>
        <p>{t('names.text')}</p>
      </section>
      <section className="how" aria-labelledby="how">
        <h2 id="how">{t('home.how')}</h2>
        <ol>{(['camera', 'alert', 'check'] as const).map((icon, i) => <li key={icon}><Icon name={icon} size={34} /><span>{t(`how.${i + 1}`)}</span></li>)}</ol>
        {actions}
      </section>
      <section className="plain" aria-labelledby="plain">
        <h2 id="plain">{t('home.asked')}</h2>
        <div>{[1, 2, 4, 5, 6].map((n) => <details key={n}><summary>{t(`ask.${n}q`)}</summary><p>{t(`ask.${n}`)}</p></details>)}</div>
      </section>
      <footer><button className="link" onClick={() => go('/worth', '')}>{t('home.worth')}</button><p>{t('home.fiction')} {t('app.disclaimer')}</p></footer>
    </main>
  )
}
