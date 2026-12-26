import { useState } from 'react'
import { call, inCase, type Doc } from '../api'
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
  const { t, lang } = useText()
  const { data, go } = useCase()
  const [language, setLanguage] = useState('en')
  const added = (s: Slot) => data.documents.find((d) => d.type === s.type && d.side === (s.side ?? 'front') && d.role === s.role)
  const [idType, setIdType] = useState(() => OWNER_IDS.find((x) => added({ type: x, role: 'holder' })) ?? OWNER_IDS[0])
  const tile = (s: Slot) => <Tile key={`${s.type}${s.side}${s.role}`} slot={s} doc={added(s)} language={language} />
  return (
    <div className="stack">
      <div className="title-row">
        <div><h1 tabIndex={-1}>{t('papers.title')}</h1><p className="lead">{t('papers.lead')}</p></div>
        <label className="select">{t('papers.language')}
          <select value={language} onChange={(e) => setLanguage(e.target.value)}>{LANGUAGES.map(([code, name]) => <option key={code} value={code}>{name}</option>)}</select>
        </label>
      </div>
      <section className="stack tight"><h2>{t('papers.owner')}</h2>
        <div className="tiles">
          {OWNER.map(tile)}
          <Tile slot={{ type: idType, role: 'holder', help: 'paperHelp.ownerId' }} doc={added({ type: idType, role: 'holder' })} language={language}>
            <select aria-label={t('paper.photo_id')} value={idType} onChange={(e) => setIdType(e.target.value)}>{OWNER_IDS.map((x) => <option key={x} value={x}>{t(`paper.${x}`)}</option>)}</select>
          </Tile>
        </div>
      </section>
      <section className="stack tight"><h2>{t('papers.claimant')}</h2><div className="tiles">{CLAIMANT.map(tile)}</div></section>
      <details open={MORE.some(added)}><summary>{t('papers.more')}</summary><div className="tiles">{MORE.map(tile)}</div></details>
      <button className="primary big self-start" lang={lang} onClick={() => go('/case/confirm')}>{t('papers.next')}</button>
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
  return (
    <div className={`tile ${doc ? 'has' : ''}`}>
      {doc?.has_image ? <PaperCrop id={doc.id} box={null} whole alt={t(`paper.${key}`)} /> : <span className="tile-empty"><Icon name={doc ? 'check' : 'camera'} size={34} /></span>}
      <div className="stack tight">
        <h3>{t(`paper.${key}`)}</h3>
        {!doc && t(help) !== help && <p className="soft">{t(help)}</p>}
        {children}
        {status && <p className={status === 'done' ? 'ok' : 'hint'} role="status"><Icon name={status === 'done' ? 'check' : 'info'} /> {t(`papers.${status}`)}</p>}
        {doc?.error && <p className="soft">{t(`error.${doc.error}`)}</p>}
        <div className="row">
          {!data.is_sample && <label className="quiet small file"><input type="file" accept="image/jpeg,image/png,application/pdf" disabled={sending} onChange={(e) => { upload(e.target.files?.[0]); e.target.value = '' }} />{t(doc ? 'papers.replace' : 'papers.add')}</label>}
          {ready && <button className="primary small" onClick={() => act(() => call('POST', inCase(`/sample-papers/${ready.paper}`)))}>{t('papers.useSample')}</button>}
          {doc && !data.is_sample && <button className="quiet small" onClick={() => act(() => call('DELETE', `/documents/${doc.id}`))}>{t('common.remove')}</button>}
        </div>
      </div>
    </div>
  )
}
