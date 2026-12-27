import { useState } from 'react'
import { call, type Doc, type Field, type FieldValue } from '../api'
import { PaperCrop } from '../components/Crop'
import { FieldEditor } from '../components/FieldEditor'
import { Icon } from '../components/Icon'
import { useText } from '../i18n'
import { useCase } from '../state'

const empty = (v: FieldValue) => v === null || v === '' || v === undefined
const LISTS = ['transfers', 'joint_holder_names']

export function Confirm() {
  const { t } = useText()
  const { data, go } = useCase()
  const docs = data.documents.filter((d) => Object.keys(d.fields).length)
  const needed = new Map(data.items.filter((i) => i.code === 'R01').map((i) => [i.document_id, i.fields ?? []]))
  const shares = data.items.find((i) => i.code === 'R08' && !i.done)
  const left = [...needed.values()].flat().length + (shares && !docs.find((d) => d.id === shares.document_id)?.fields.number_of_shares?.confirmed ? 1 : 0)
  return (
    <div className="stack">
      <h1 tabIndex={-1}>{t('confirm.title')}</h1>
      <p className={left || !docs.length ? 'hint' : 'ok'} role="status"><Icon name={left || !docs.length ? 'info' : 'check'} /> {docs.length === 0 ? t('confirm.empty') : left ? t('confirm.left', { n: left }) : t('confirm.allDone')}</p>
      {docs.map((d) => <Paper key={d.id} doc={d} needed={needed.get(d.id) ?? []} />)}
      <div className="bar"><button className="primary big" onClick={() => go(docs.length ? '/case/questions' : '/case/papers')}>{t(docs.length ? 'common.next' : 'match.goPapers')}</button></div>
    </div>
  )
}

/** What needs a person comes first, line by line. Clear lines are one short list under the photo. */
function Paper({ doc, needed }: { doc: Doc; needed: string[] }) {
  const { t } = useText()
  const { act, busy } = useCase()
  const rows = Object.entries(doc.fields)
  const clear = rows.filter(([, f]) => !f.confirmed && f.confidence >= 0.8 && !empty(f.value))
  const doubt = rows.filter(([, f]) => !f.confirmed && !clear.some(([, c]) => c.id === f.id))
  const done = rows.filter(([, f]) => f.confirmed)
  const [each, setEach] = useState(false)
  const confirmAll = () => act(async () => {
    let fresh
    for (const [, f] of clear) fresh = await call('PATCH', `/fields/${f.id}`, { value: f.value })
    return fresh!
  })
  const list = (some: typeof rows) => <ul className="fields">{some.map(([name, f]) => <Row key={f.id + f.confirmed + JSON.stringify(f.value)} name={name} field={f} doc={doc} must={needed.includes(name)} />)}</ul>
  return (
    <section className="paper-check">
      <h2>{t(`paper.${doc.type}${doc.side === 'back' ? '.back' : ''}`)}</h2>
      {doc.status === 'reading' && <p className="hint" role="status"><Icon name="info" /> {t('confirm.reading')}</p>}
      {doc.error && <p className="hint"><Icon name="info" /> {t(`error.${doc.error}`)}</p>}
      {!doc.has_image && <p className="soft">{t('confirm.noImage')}</p>}
      {doc.status !== 'reading' && doubt.length > 0 && list(doubt)}
      {doc.status !== 'reading' && clear.length > 0 && (each ? list(clear) : (
        <div className="clear-list">
          {doc.has_image && <PaperCrop id={doc.id} box={null} whole alt={t(`paper.${doc.type}`)} />}
          <dl>{clear.map(([name, f]) => <div key={name}><dt>{t(`field.${name}`)}</dt><dd>{show(f.value, t)}</dd></div>)}</dl>
          <div className="row"><button className="primary" disabled={busy} onClick={confirmAll}><Icon name="check" /> {t('confirm.allRight')}</button><button className="quiet" onClick={() => setEach(true)}>{t('common.change')}</button></div>
        </div>
      ))}
      {done.length > 0 && <details><summary><span className="ok"><Icon name="check" /> {t('confirm.doneCount', { n: done.length })}</span></summary>{list(done)}</details>}
    </section>
  )
}

function Row({ name, field, doc, must }: { name: string; field: Field; doc: Doc; must: boolean }) {
  const { t } = useText()
  const { act, busy } = useCase()
  const [value, setValue] = useState<FieldValue>(field.value ?? (LISTS.includes(name) ? [] : null))
  const [open, setOpen] = useState(!field.confirmed)
  const label = t(`field.${name}`)
  const sure = field.confirmed ? 'done' : empty(field.read) ? 'unread' : field.confidence >= 0.8 ? 'clear' : 'check'
  return (
    <li className={`field ${sure}`}>
      {doc.has_image && field.bbox && <PaperCrop id={doc.id} box={field.bbox} alt={label} ratio={3.4} tone={field.confirmed ? 'ok' : sure === 'clear' ? 'plain' : 'warn'} minWidth={0.3} />}
      <div className="field-body">
        <span className="field-label">{label}{must && <em>{t('confirm.needed')}</em>}</span>
        {open ? <FieldEditor name={name} value={value} onChange={setValue} label={label} /> : <strong>{show(field.value, t)}</strong>}
      </div>
      <div className="field-act">
        <span className={sure === 'done' ? 'ok' : sure === 'clear' ? 'soft' : 'warn-text'}>{sure !== 'clear' && <Icon name={sure === 'done' ? 'check' : 'alert'} />} {t(`confirm.${sure}`)}</span>
        {open ? <button className="primary small" disabled={busy || (must && empty(value))} onClick={() => act(() => call('PATCH', `/fields/${field.id}`, { value }))}>{t('confirm.right')}</button>
          : <button className="quiet small" onClick={() => setOpen(true)}>{t('common.change')}</button>}
      </div>
    </li>
  )
}

function show(value: FieldValue, t: (k: string) => string) {
  if (Array.isArray(value)) {
    if (!value.length) return t('field.none')
    return value.map((v) => (typeof v === 'string' ? v : 'from' in v ? `${v.from} – ${v.to}` : (v as { new_holder_name?: string }).new_holder_name)).join(', ')
  }
  return empty(value) ? '–' : String(value)
}
