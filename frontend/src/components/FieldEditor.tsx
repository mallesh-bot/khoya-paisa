import { useState } from 'react'
import type { FieldValue, Range, Transfer } from '../api'
import { useText } from '../i18n'

const DATES = ['issue_date', 'date_of_death', 'date_of_birth']

/** A form control that suits the field. Calls onChange with a value the server accepts. */
export function FieldEditor({ name, value, onChange, label }: { name: string; value: FieldValue; onChange: (v: FieldValue) => void; label: string }) {
  const { t } = useText()
  if (name === 'distinctive_ranges') {
    const rows = (value as Range[] | null)?.length ? (value as Range[]) : [{ from: '', to: '' }]
    const set = (i: number, part: Partial<Range>) => onChange(rows.map((r, j) => (j === i ? { ...r, ...part } : r)))
    return (
      <div className="rows">
        {rows.map((r, i) => (
          <div className="pair" key={i}>
            <label>{t('field.from')}<input inputMode="numeric" value={r.from} onChange={(e) => set(i, { from: e.target.value.replace(/\D/g, '') })} /></label>
            <label>{t('field.to')}<input inputMode="numeric" value={r.to} onChange={(e) => set(i, { to: e.target.value.replace(/\D/g, '') })} /></label>
          </div>
        ))}
        <button type="button" className="quiet small" onClick={() => onChange([...rows, { from: '', to: '' }])}>{t('field.addRow')}</button>
      </div>
    )
  }
  if (name === 'transfers') {
    const rows = (value as Transfer[] | null) ?? []
    const set = (i: number, part: Partial<Transfer>) => onChange(rows.map((r, j) => (j === i ? { ...r, ...part } : r)))
    return (
      <div className="rows">
        {rows.length === 0 && <p className="soft">{t('field.noTransfers')}</p>}
        {rows.map((r, i) => (
          <div className="pair" key={i}>
            <label>{t('field.name')}<input value={r.new_holder_name ?? ''} onChange={(e) => set(i, { new_holder_name: e.target.value })} /></label>
            <button type="button" className="quiet small" onClick={() => onChange(rows.filter((_, j) => j !== i))}>{t('common.remove')}</button>
          </div>
        ))}
        <button type="button" className="quiet small" onClick={() => onChange([...rows, { new_holder_name: '' }])}>{t('field.addRow')}</button>
      </div>
    )
  }
  if (name === 'joint_holder_names') return <NameLines value={(value as string[] | null) ?? []} onChange={onChange} label={label} />
  if (name === 'number_of_shares') return <input aria-label={label} inputMode="numeric" value={value === null ? '' : String(value)} onChange={(e) => onChange(e.target.value.replace(/\D/g, '') ? Number(e.target.value.replace(/\D/g, '')) : null)} />
  return <input aria-label={label} type={DATES.includes(name) ? 'date' : 'text'} value={(value as string | null) ?? ''} onChange={(e) => onChange(e.target.value || null)} />
}

function NameLines({ value, onChange, label }: { value: string[]; onChange: (v: string[]) => void; label: string }) {
  const { t } = useText()
  const [text, setText] = useState(value.join('\n'))
  return <textarea aria-label={label} rows={2} placeholder={`${t('field.none')}. ${t('field.oneName')}`} value={text} onChange={(e) => { setText(e.target.value); onChange(e.target.value.split('\n').map((x) => x.trim()).filter(Boolean)) }} />
}
