import { useState } from 'react'
import { call, download, forgetPictures, inCase } from '../api'
import { Icon } from '../components/Icon'
import { Listen } from '../components/Listen'
import { useText } from '../i18n'
import { useCase } from '../state'

export function ClaimFile() {
  const { t } = useText()
  const { data, go, fail } = useCase()
  const [asking, setAsking] = useState(false)
  const [gone, setGone] = useState(false)
  const [saving, setSaving] = useState<string>()
  const get = async (code: string) => {
    setSaving(code)
    await download(code).catch(fail)
    setSaving(undefined)
  }
  const remove = async () => {
    try {
      await call('DELETE', inCase())
      forgetPictures()
      history.replaceState(null, '', '/case/file')
      setGone(true)
    } catch (e) {
      fail(e)
    }
  }
  if (gone)
    return <div className="stack medium"><h1 tabIndex={-1}>{t('file.deleted')}</h1><p className="lead">{t('file.deletedText')}</p><button className="primary big self-start" onClick={() => go('/', '')}>{t('file.home')}</button></div>
  return (
    <div className="stack">
      <h1 tabIndex={-1}>{t('file.title')}</h1>
      <p className="lead">{data.ready ? t('file.lead') : t('file.notReady')}</p>
      {!data.ready && <button className="primary big self-start" onClick={() => go('/case/match')}>{data.open_items === 1 ? t('match.one') : t('match.many', { n: data.open_items })} <Icon name="arrow" /></button>}
      {!data.ready && data.drafts.length > 0 && <h2>{t('file.early')}</h2>}
      <div className={data.ready ? 'file' : ''}>
        <ul className="drafts">
          {data.drafts.map(({ code }) => (
            <li key={code}>
              <div><h3>{t(`draft.${code}`)}</h3><p>{t(`${code}.say`)}</p></div>
              <div className="row"><Listen id={`${code}.say`} /><button className="primary small" disabled={saving === code} aria-label={`${t('file.download')}: ${t(`draft.${code}`)}`} onClick={() => get(code)}><Icon name="down" /> {t('file.download')}</button></div>
            </li>
          ))}
        </ul>
        {data.ready && <aside><h2>{t('file.sign')}</h2><ol className="signing">{[1, 2, 3, 4].map((n) => <li key={n}>{t(`file.next${n}`)}</li>)}</ol></aside>}
      </div>
      <section className="delete stack tight">
        <h2>{t('file.delete')}</h2><p>{t('file.deleteText')}</p>
        {asking ? <div className="row"><button className="danger" onClick={remove}>{t('file.deleteSure')}</button><button className="quiet" onClick={() => setAsking(false)}>{t('file.deleteNo')}</button></div> : <button className="quiet self-start" onClick={() => setAsking(true)}>{t('file.delete')}</button>}
      </section>
    </div>
  )
}
