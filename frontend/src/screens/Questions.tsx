import { useState } from 'react'
import { call, inCase, type Facts, type Heir } from '../api'
import { Exchanges } from '../components/Exchanges'
import { Icon } from '../components/Icon'
import { SharesNow } from '../components/SharesNow'
import { hasText, rupees, useText } from '../i18n'
import { useCase } from '../state'
import { fromTicks, short, ticked, ticksFor } from '../ticks'

const PAPERS = ['none', 'will', 'legal_heirship', 'succession_certificate', 'probate', 'letter_of_administration', 'court_decree', 'family_settlement', 'unknown']
const RELATIONS = ['spouse', 'child', 'parent', 'parent_in_law', 'sibling', 'grandchild', 'other']

function order(facts: Facts) {
  const alive = facts.owner_alive
  if (alive === 'yes') return ['owner_alive', 'signature_changed', 'name_changed_by_marriage', 'dispute', 'certificate_lost', 'company_changed', 'location']
  if (alive !== 'no') return ['owner_alive']
  if (facts.joint_holder_alive === 'yes') return ['owner_alive', 'joint_holder_alive', 'dispute', 'certificate_lost', 'foreign']
  return ['owner_alive', 'joint_holder_alive', 'nominee', 'dispute', 'certificate_lost', 'minor_heir', 'foreign', 'name_changed_by_marriage', 'company_changed', 'shares_changed', 'succession_paper', 'location', 'price', 'heirs']
}
const answered = (q: string, facts: Facts, heirs: Heir[]) => (q === 'ticks' ? ticksFor(facts).every((x) => facts[x] !== undefined)
  : q === 'price' ? facts.traded === 'no' || !!(facts.price_paise && facts.price_date) : q === 'heirs' ? facts.heirs_complete === 'yes' && heirs.some((h) => h.is_claimant) : facts[q] !== undefined && !(q === 'succession_paper' && facts[q] === 'unknown'))

export function Questions() {
  const { t } = useText()
  const { data, act, go } = useCase()
  const { facts, heirs } = data
  const [oneByOne, setOneByOne] = useState(false)
  const flow = oneByOne ? order : short
  const list = flow(facts)
  const [at, setAt] = useState<string | null>(() => list.find((q) => !answered(q, facts, heirs)) ?? null)
  const save = (part: Facts) => act(() => call('PUT', inCase('/facts'), { ...facts, ...part }))
  const next = (from: string, latest: Facts) => {
    const after = flow(latest)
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
        <dl className="answers">{order(facts).map((q) => <div key={q}><dt>{t(`q.${q}`)}</dt><dd>{say(q)}</dd><button className="quiet small" aria-label={`${t('common.change')}: ${t(`q.${q}`)}`} onClick={() => setAt(q)}>{t('common.change')}</button></div>)}</dl>
        <div className="bar"><button className="primary big" onClick={() => go('/case/match')}>{t('common.next')}</button></div>
      </div>
    )
  const n = Math.max(0, list.indexOf(at))
  const back = () => (n > 0 ? setAt(list[n - 1]) : go('/case/confirm'))
  if (at === 'ticks')
    return <Ticks facts={facts} onBack={back} onSave={(part) => save(part).then((ok) => ok && next('ticks', ok.facts))} onEach={() => { setOneByOne(true); setAt(order(facts)[1]) }} />
  return (
    <div className="stack medium" key={at}>
      <h1 tabIndex={-1}>{t(`q.${at}`)}</h1>
      {hasText(`help.${at}`) && <p className="lead">{t(`help.${at}`)}</p>}
      {at === 'price' ? <Price facts={facts} onSave={(part) => save(part).then((ok) => ok && next(at, ok.facts))} onLater={() => next(at, facts)} />
        : at === 'heirs' ? <Heirs start={heirs} onDone={() => go('/case/match')} />
        : <Choices name={at} value={facts[at] as string} options={at === 'succession_paper' ? PAPERS : at === 'location' ? ['company', 'iepf', 'unknown'] : ['yes', 'no', 'unknown']}
            onPick={(v) => save({ [at]: v }).then((ok) => ok && v !== 'unknown' && !(at === 'shares_changed' && v === 'yes') && next(at, ok.facts))} onNext={() => next(at, facts)}>{at === 'shares_changed' && facts.shares_changed && facts.shares_changed !== 'no' && <SharesNow />}</Choices>}
      <div className="row"><button className="link" onClick={back}>{t('common.back')}</button></div>
    </div>
  )
}

function Ticks({ facts, onSave, onEach, onBack }: { facts: Facts; onSave: (f: Facts) => void; onEach: () => void; onBack: () => void }) {
  const { t } = useText()
  const { busy } = useCase()
  const names = ticksFor(facts)
  const [on, setOn] = useState<string[]>(() => ticked(facts))
  return (
    <div className="stack medium">
      <h1 tabIndex={-1}>{t('ticks.title')}</h1>
      <div className="choices">{names.map((q) => <label key={q}><input type="checkbox" checked={on.includes(q)} onChange={(e) => setOn(e.target.checked ? [...on, q] : on.filter((x) => x !== q))} />{t(`tick.${q}`)}</label>)}</div>
      <div className="row between"><button className="link" onClick={onBack}>{t('common.back')}</button><button className="link" onClick={onEach}>{t('ticks.unsure')}</button></div>
      {/* Not fixed to the screen: every line should be seen before "None of these" is pressed. */}
      <div className="bar last"><button className="primary big" disabled={busy} onClick={() => onSave(fromTicks(facts, on))}>{t(on.length ? 'common.next' : 'ticks.none')}</button></div>
    </div>
  )
}

function Choices({ name, value, options, onPick, onNext, children }: { name: string; value?: string; options: string[]; onPick: (v: string) => void; onNext: () => void; children?: React.ReactNode }) {
  const { t } = useText()
  const { busy } = useCase()
  const hint = value === 'unknown' && hasText(`hint.${name}`) ? t(`hint.${name}`) : null
  return (
    <>
      <fieldset className="choices large"><legend className="hidden">{t(`q.${name}`)}</legend>
        {options.map((o) => <label key={o}><input type="radio" name={name} checked={value === o} onChange={() => onPick(o)} onClick={() => value === o && onNext()} />{hasText(`q.${name}.${o}`) ? t(`q.${name}.${o}`) : t(`common.${o}`)}</label>)}
      </fieldset>
      {hint && <p className="hint" role="status"><Icon name="info" /> {hint}</p>}
      {children}
      {value && <button className="primary big self-start" disabled={busy} onClick={onNext}>{t('common.next')}</button>}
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
