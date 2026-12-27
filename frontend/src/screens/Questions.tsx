import { useState } from 'react'
import { call, inCase, type Facts, type Heir } from '../api'
import { Exchanges } from '../components/Exchanges'
import { Listen } from '../components/Listen'
import { asked, every } from '../flow'
import { Icon } from '../components/Icon'
import { SharesNow } from '../components/SharesNow'
import { hasText, rupees, useText } from '../i18n'
import { useCase } from '../state'

const PAPERS = ['none', 'will', 'legal_heirship', 'succession_certificate', 'probate', 'letter_of_administration', 'court_decree', 'family_settlement', 'unknown']
const RELATIONS = ['spouse', 'child', 'parent', 'parent_in_law', 'sibling', 'grandchild', 'other']

const answered = (q: string, facts: Facts, heirs: Heir[]) => (q === 'price' ? facts.traded === 'no' || !!(facts.price_paise && facts.price_date) : q === 'heirs' ? facts.heirs_complete === 'yes' && heirs.some((h) => h.is_claimant) : facts[q] !== undefined)

export function Questions() {
  const { t } = useText()
  const { data, act, go } = useCase()
  const { facts, heirs } = data
  // The family has already checked the certificate, so don't ask again what it shows.
  const second = data.documents.find((d) => d.type === 'share_certificate' && d.side === 'front')?.fields.joint_holder_names
  const oneOwner = !!second?.confirmed && Array.isArray(second.value) && second.value.length === 0
  const list = asked(facts, oneOwner)
  const [at, setAt] = useState<string | null>(() => list.find((q) => !answered(q, facts, heirs)) ?? null)
  const save = (part: Facts) => act(() => call('PUT', inCase('/facts'), { ...facts, ...part }))
  const next = (from: string, latest: Facts) => {
    const after = asked(latest, oneOwner)
    const q = after.slice(after.indexOf(from) + 1).find((x) => !answered(x, latest, heirs))
    scrollTo(0, 0)
    if (q) setAt(q)
    else go('/case/match')
  }
  const say = (q: string) => {
    if (q === 'price') return facts.traded === 'no' ? t('q.price.notFound') : facts.price_paise ? `${rupees(Number(facts.price_paise), 2)}, ${facts.exchange ?? ''} ${facts.price_date ?? ''}` : '–'
    if (q === 'heirs') return heirs.map((h) => h.name).join(', ') || '–'
    const v = facts[q]
    if (v === undefined) return '–'
    if (q === 'shares_changed' && v !== 'no' && facts.shares_now) return `${t(`common.${v}`)}: ${t('match.shares', { n: facts.shares_now })}`
    return hasText(`q.${q}.${v}`) ? t(`q.${q}.${v}`) : t(`common.${v}`)
  }

  if (!at)
    return (
      <div className="stack medium">
        <h1 tabIndex={-1}>{t('questions.review')}</h1>
        <dl className="answers">{every(facts).map((q) => <div key={q}><dt>{t(`q.${q}`)}</dt><dd>{say(q)}</dd><button className="quiet small" aria-label={`${t('common.change')}: ${t(`q.${q}`)}`} onClick={() => setAt(q)}>{t('common.change')}</button></div>)}</dl>
        <div className="bar"><button className="primary big" onClick={() => go('/case/match')}>{t('common.next')}</button></div>
      </div>
    )
  const n = Math.max(0, list.indexOf(at))
  const back = () => (n > 0 ? setAt(list[n - 1]) : go('/case/confirm'))
  return (
    <div className="stack medium" key={at}>
      <p className="soft">{list.length > 1 && list.includes(at) && <><strong>{t('questions.count', { n: n + 1, total: list.length })}</strong> · </>}{t('questions.why')}</p>
      <h1 tabIndex={-1}>{t(`q.${at}`)}</h1>
      {hasText(`help.${at}`) && <p className="lead">{t(`help.${at}`)}</p>}
      {at === 'price' ? <Price facts={facts} onSave={(part) => save(part).then((ok) => ok && next(at, ok.facts))} onLater={() => next(at, facts)} />
        : at === 'heirs' ? <Heirs start={heirs} onDone={() => go('/case/match')} />
        : <Choices name={at} value={facts[at] as string} options={at === 'succession_paper' ? PAPERS : at === 'location' ? ['company', 'iepf', 'unknown'] : ['yes', 'no', 'unknown']}
            onPick={(v) => save({ [at]: v, ...(at === 'owner_alive' && v === 'no' && oneOwner ? { joint_holder_alive: 'no' } : {}) }).then((ok) => ok && v !== 'unknown' && !(at === 'shares_changed' && v === 'yes') && next(at, ok.facts))} onNext={() => next(at, facts)}>{at === 'shares_changed' && facts.shares_changed && facts.shares_changed !== 'no' && <SharesNow />}</Choices>}
      <div className="row between"><button className="link" onClick={back}>{t('common.back')}</button><Listen id={`q.${at}`} /></div>
    </div>
  )
}

function Choices({ name, value, options, onPick, onNext, children }: { name: string; value?: string; options: string[]; onPick: (v: string) => void; onNext: () => void; children?: React.ReactNode }) {
  const { t } = useText()
  const { busy } = useCase()
  const hint = value === 'unknown' && hasText(`hint.${name}`) ? t(`hint.${name}`) : null
  return (
    <>
      <div className={options.length === 3 && options[0] === 'yes' ? 'answers-big' : 'answers-list'} role="group" aria-label={t(`q.${name}`)}>
        {options.map((o) => <button key={o} aria-pressed={value === o} disabled={busy} onClick={() => (value === o ? onNext() : onPick(o))}>{hasText(`q.${name}.${o}`) ? t(`q.${name}.${o}`) : t(`common.${o}`)}</button>)}
      </div>
      {hint && <p className="hint" role="status"><Icon name="info" /> {hint}</p>}
      {children}
      {(hint || children) && value && <button className="primary big" disabled={busy} onClick={onNext}>{t('common.next')}</button>}
    </>
  )
}

function Price({ facts, onSave, onLater }: { facts: Facts; onSave: (f: Facts) => void; onLater: () => void }) {
  const { t } = useText()
  const { busy } = useCase()
  const today = new Date().toLocaleDateString('en-CA')
  const [amount, setAmount] = useState(facts.price_paise ? String(Number(facts.price_paise) / 100) : '')
  const [day, setDay] = useState(String(facts.price_date ?? ''))
  const [exchange, setExchange] = useState(String(facts.exchange ?? 'NSE'))
  const paise = Math.round(Number(amount) * 100)
  return (
    <form className="stack" onSubmit={(e) => { e.preventDefault(); onSave({ price_paise: paise, price_date: day, exchange, traded: 'yes' }) }}>
      <p className="lead">{t('q.price.help')}</p>
      <Exchanges />
      <div className="grid3">
        <label>{t('q.price.amount')}<input type="number" min="0.01" step="0.01" required inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} /></label>
        <label>{t('q.price.date')}<input type="date" required max={today} value={day} onChange={(e) => setDay(e.target.value)} /></label>
        <label>{t('q.price.exchange')}<select value={exchange} onChange={(e) => setExchange(e.target.value)}><option>NSE</option><option>BSE</option></select></label>
      </div>
      <div className="row"><button className="primary big" disabled={!(paise > 0) || !day || busy}>{t('common.next')}</button><button type="button" className="quiet big" onClick={onLater}>{t('q.price.unknown')}</button></div>
      <button type="button" className="link" disabled={busy} onClick={() => onSave({ traded: 'no', price_paise: undefined, price_date: undefined, exchange: undefined })}>{t('q.price.notFound')}</button>
    </form>
  )
}

function Heirs({ start, onDone }: { start: Heir[]; onDone: () => void }) {
  const { t } = useText()
  const { data, act, busy } = useCase()
  const blank: Heir = { name: '', age: null, relation: 'child', address: '', is_claimant: false }
  const [rows, setRows] = useState<Heir[]>(start.length ? start : [{ ...blank, is_claimant: true }])
  const [complete, setComplete] = useState(data.facts.heirs_complete === 'yes')
  const set = (i: number, part: Partial<Heir>) => setRows(rows.map((r, j) => (j === i ? { ...r, ...part } : part.is_claimant ? { ...r, is_claimant: false } : r)))
  const save = async (e: React.FormEvent) => {
    e.preventDefault()
    const saved = await act(async () => {
      await call('PUT', inCase('/heirs'), rows)
      return call('PUT', inCase('/facts'), { ...data.facts, heirs_complete: complete ? 'yes' : 'no' })
    })
    if (saved) onDone()
  }
  return (
    <form className="stack" onSubmit={save}>
      <p className="lead">{t('q.heirs.help')}</p>
      {rows.map((r, i) => (
        <fieldset className="heir" key={i}>
          <legend>{r.name || `${i + 1}`}</legend>
          <label>{t('q.heirs.name')}<input required minLength={2} maxLength={100} value={r.name} onChange={(e) => set(i, { name: e.target.value })} /></label>
          <label>{t('q.heirs.age')}<input type="number" min="0" max="120" value={r.age ?? ''} onChange={(e) => set(i, { age: e.target.value === '' ? null : Number(e.target.value) })} /></label>
          <label>{t('q.heirs.relation')}<select value={r.relation} onChange={(e) => set(i, { relation: e.target.value })}>{RELATIONS.map((x) => <option key={x} value={x}>{t(`relation.${x}`)}</option>)}</select></label>
          <label className="wide">{t('q.heirs.address')}<input maxLength={200} value={r.address} onChange={(e) => set(i, { address: e.target.value })} /></label>
          <label className="check"><input type="radio" name="claimant" checked={r.is_claimant} onChange={() => set(i, { is_claimant: true })} />{t('q.heirs.claimant')}</label>
          {rows.length > 1 && <button type="button" className="quiet small" onClick={() => setRows(rows.filter((_, j) => j !== i))}>{t('common.remove')}</button>}
        </fieldset>
      ))}
      <button type="button" className="quiet self-start" disabled={rows.length >= 15} onClick={() => setRows([...rows, blank])}><Icon name="plus" /> {t('q.heirs.add')}</button>
      <div className="choices"><label><input type="checkbox" checked={complete} onChange={(e) => setComplete(e.target.checked)} />{t('q.heirs.complete')}</label></div>
      <div className="bar"><button className="primary big" disabled={busy}>{t('common.next')}</button></div>
    </form>
  )
}
