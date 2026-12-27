import { useState } from 'react'
import { call, inCase, type Doc } from '../api'
import { Guide } from '../components/Guide'
import { Icon } from '../components/Icon'
import { PaperCrop } from '../components/Crop'
import { LANGUAGES, useText } from '../i18n'
import { useCase } from '../state'

type Slot = { type: string; side?: 'front' | 'back'; role: string; help?: string }
const OWNER: Slot[] = [{ type: 'share_certificate', role: 'holder' }, { type: 'share_certificate', side: 'back', role: 'holder' }, { type: 'death_certificate', role: 'holder' }]
const OWNER_IDS = ['driving_licence', 'pan', 'aadhaar', 'passport', 'photo_id']
const CLAIMANT: Slot[] = [{ type: 'pan', role: 'claimant' }, { type: 'client_master_list', role: 'claimant' }]
const MORE: Slot[] = [{ type: 'aadhaar', role: 'claimant' }, { type: 'marriage_certificate', role: 'holder' }, { type: 'gazette_notice', role: 'holder' }, { type: 'relationship_proof', role: 'claimant' }, { type: 'succession_document', role: 'claimant' }, { type: 'bank_proof', role: 'holder' }]

export function Papers() {
  const { t } = useText()
  const { data, go } = useCase()
  const [language, setLanguage] = useState('en')
  const added = (s: Slot) => data.documents.find((d) => d.type === s.type && d.side === (s.side ?? 'front') && d.role === s.role)
  const [idType, setIdType] = useState(() => OWNER_IDS.find((x) => added({ type: x, role: 'holder' })) ?? OWNER_IDS[0])
  const tile = (s: Slot) => <Tile key={`${s.type}${s.side}${s.role}`} slot={s} doc={added(s)} language={language} />
  return (
    <div className="stack">
      <div><h1 tabIndex={-1}>{t('papers.title')}</h1><p className="lead">{t('papers.lead')}</p></div>
      {data.documents.length === 0 && <Guide />}
      <section className="stack tight"><h2>{t('papers.owner')}</h2>
        <ul className="slots">
          {OWNER.map(tile)}
          <Tile slot={{ type: idType, role: 'holder', help: 'paperHelp.ownerId' }} doc={added({ type: idType, role: 'holder' })} language={language}>
            <select aria-label={t('paper.photo_id')} value={idType} onChange={(e) => setIdType(e.target.value)}>{OWNER_IDS.map((x) => <option key={x} value={x}>{t(`paper.${x}`)}</option>)}</select>
          </Tile>
        </ul>
      </section>
      <button className="ask-card" onClick={() => go('/case/talk')}><span className="mic-dot"><Icon name="mic" size={26} /></span><span>{t('talk.card')}</span><Icon name="arrow" /></button>
      <section className="stack tight"><h2>{t('papers.claimant')}</h2><ul className="slots">{CLAIMANT.map(tile)}</ul></section>
      <details open={MORE.some(added)}><summary>{t('papers.more')}</summary>
        <label className="select">{t('papers.language')}
          <select value={language} onChange={(e) => setLanguage(e.target.value)}>{LANGUAGES.map(([code, name]) => <option key={code} value={code}>{name}</option>)}</select>
        </label>
        <ul className="slots">{MORE.map(tile)}</ul>
      </details>
      {data.documents.length > 0 && <div className="bar"><button className="primary big" onClick={() => go('/case/confirm')}>{t('common.next')}</button></div>}
    </div>
  )
}

function Tile({ slot, doc, language, children }: { slot: Slot; doc?: Doc; language: string; children?: React.ReactNode }) {
  const { t } = useText()
  const { data, act } = useCase()
  const [sending, setSending] = useState(false)
  const key = slot.type + (slot.side === 'back' ? '.back' : '')
  const help = slot.help ?? `paperHelp.${key}`
  const ready = data.sample_papers.find((p) => p.type === slot.type && p.role === slot.role)
  const upload = async (file?: File) => {
    if (!file) return
    const form = new FormData()
    Object.entries({ type: slot.type, side: slot.side ?? 'front', role: slot.role, language }).forEach(([k, v]) => form.set(k, v))
    form.set('file', file)
    setSending(true)
    await act(() => call('POST', inCase('/documents'), form))
    setSending(false)
  }
  const status = sending ? 'uploading' : doc?.status
  const change = doc && !data.is_sample
  return (
    <li className={`slot ${doc ? 'has' : ''}`}>
      <span className="slot-pic">{doc?.has_image ? <PaperCrop id={doc.id} box={null} whole alt="" /> : <Icon name={doc ? 'check' : 'camera'} size={28} />}</span>
      <div>
        {children ?? <h3>{t(`paper.${key}`)}</h3>}
        {status ? <p className={status === 'done' ? 'ok' : 'warn-text'} role="status">{t(`papers.${status}`)}</p> : t(help) !== help && <p className="soft">{t(help)}</p>}
        {doc?.error && <p className="soft">{t(`error.${doc.error}`)}</p>}
        {change && <button className="link small" onClick={() => act(() => call('DELETE', `/documents/${doc.id}`))}>{t('common.remove')}</button>}
      </div>
      {!data.is_sample && <label className={`${doc ? 'quiet' : 'primary'} file`}><input type="file" accept="image/jpeg,image/png,application/pdf" disabled={sending} onChange={(e) => { upload(e.target.files?.[0]); e.target.value = '' }} />{t(doc ? 'papers.replace' : 'papers.add')}<span className="hidden"> {t(`paper.${key}`)}</span></label>}
      {ready && <button className="primary" onClick={() => act(() => call('POST', inCase(`/sample-papers/${ready.paper}`)))}>{t('papers.add')}</button>}
    </li>
  )
}
