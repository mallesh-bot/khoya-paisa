import { useState } from 'react'
import front from '../../../samples/certificate_front.jpg'
import { call } from '../api'
import { Icon } from '../components/Icon'
import { Pencil } from '../components/Pencil'
import { useText } from '../i18n'
import type { Go } from '../state'

export function Home({ go }: { go: Go }) {
  const { t, lang, setLang } = useText()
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
      <button className="primary big" onClick={() => go('/worth', '')}>{t('home.start')}</button>
      <button className="link" onClick={sample} disabled={busy}>{busy ? t('common.loading') : t('home.sample')}</button>
    </div>
  )
  return (
    <main className="home">
      <header className="masthead">
        <span>{t('app.name')}</span>
        <button className="link" lang={lang === 'en' ? 'hi' : 'en'} onClick={() => setLang(lang === 'en' ? 'hi' : 'en')}>{lang === 'en' ? 'हिन्दी' : 'English'}</button>
      </header>
      <section className="opening">
        <h1 tabIndex={-1}>{t('home.title')}</h1>
        <div>
          <p>{t('home.lead')}</p>
          {actions}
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
      <section className="answer" aria-labelledby="answer">
        <div>
          <h2 id="answer">{t('letter.title')}</h2>
          <p>{t('letter.text')}</p>
          <p>{t('letter.rest')}</p>
        </div>
        {/* Taken from the letter the server really makes for the sample family (draft D5). */}
        <article className="letter" lang="en">
          <p>To:<br />BHARAT LOOM MILLS LIMITED<br />Registrar and Share Transfer Agent</p>
          <p><u>Subject: Name difference, folio K-00417, certificate 08231</u></p>
          <p>Dear Sir or Madam,</p>
          <p>The name of the late KONDAPALLI VENKATA RAO is written differently in two papers. Both names belong to the same person.</p>
          <p>In support, I enclose a self-attested copy of the driving licence, which carries the name KONDAPALLI VENKATA RAO.</p>
          <p>Yours faithfully,</p>
          <p className="sign"><span className="remark" lang={lang}>{t('letter.sign')}</span>Kondapalli Arun</p>
        </article>
      </section>
      <section className="plain" aria-labelledby="plain">
        <h2 id="plain">{t('home.asked')}</h2>
        <dl>{[1, 2, 4, 5, 6].map((n) => <div key={n}><dt>{t(`ask.${n}q`)}</dt><dd>{t(`ask.${n}`)}</dd></div>)}</dl>
      </section>
      <section className="closing"><p>{t('home.last')}</p>{actions}</section>
      <footer><p>{t('home.fiction')} {t('app.disclaimer')}</p></footer>
    </main>
  )
}
