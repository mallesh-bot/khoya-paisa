import { useEffect, useMemo, useRef, useState } from 'react'
import { call, inCase, type Item, type Side } from '../api'
import { PaperCrop } from '../components/Crop'
import { Icon } from '../components/Icon'
import { Listen } from '../components/Listen'
import { SharesNow } from '../components/SharesNow'
import { rupees, useText } from '../i18n'
import { useCase } from '../state'

const tone = (i: Item) => (i.done ? 'ok' : i.severity === 'BLOCK' ? 'stop' : 'warn')

export function Match() {
  const { t } = useText()
  const { data, go } = useCase()
  // Items keep their place after a fix, so people see the same line turn green.
  const wasOpen = useRef<string[]>([])
  const order = useMemo(() => {
    for (const i of data.items) if (!i.done && i.severity !== 'INFO' && !wasOpen.current.includes(i.key)) wasOpen.current.push(i.key)
    return [...wasOpen.current]
  }, [data.items])
  const [picked, setPicked] = useState<string>()
  const byKey = new Map(data.items.map((i) => [i.key, i]))
  const main = order.map((k) => byKey.get(k)).filter((i): i is Item => !!i)
  const advice = data.items.filter((i) => i.severity === 'INFO' && i.code !== 'NAME_OK')
  const good = data.items.filter((i) => i.done && !order.includes(i.key) && !advice.includes(i))
  const current = byKey.get(picked ?? '') ?? main.find((i) => !i.done) ?? main[0] ?? good.find((i) => i.left) ?? good[0]
  const next = main.find((i) => !i.done && i.key !== current?.key)
  const show = (key: string) => {
    setPicked(key)
    scrollTo({ top: 0, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })
  }
  useEffect(() => {
    if (current && !picked) setPicked(current.key)
  }, [current, picked])

  return (
    <div className="stack">
      <div className={`verdict ${data.ready ? 'ready' : ''}`}>
        <div>
          <h1 tabIndex={-1} aria-live="polite">{data.ready ? t('match.ready') : data.open_items === 1 ? t('match.one') : t('match.many', { n: data.open_items })}</h1>
          <p>{data.ready ? t('match.readyText') : t(`route.${data.route.code}`)}{!data.ready && data.route.reason ? `: ${t(data.route.code === 'PROFESSIONAL' ? `reason.${data.route.reason}` : `q.${data.route.reason}`)}` : ''}</p>
          {data.route.value_paise && <p className="soft">{data.ready && `${t(`route.${data.route.code}`)} · `}{t('match.value', { value: rupees(data.route.value_paise) })}</p>}
          {!data.ready && <p className="how-to">{t('match.how')}</p>}
        </div>
        {data.ready && <button className="primary big" onClick={() => go('/case/file')}>{t('match.toFile')} <Icon name="arrow" /></button>}
      </div>
      {current && <Board item={current} />}
      {main.length > 0 && (
        <ol className="items">
          {main.map((i) => <Line key={i.key} item={i} open={i.key === current?.key} onPick={() => show(i.key)} onNext={next && i.done ? () => show(next.key) : undefined} />)}
        </ol>
      )}
      {advice.length > 0 && <section className="stack tight"><h2>{t('match.advice')}</h2>{advice.map((i) => <div className="advice" key={i.key}><Icon name="info" /><div><strong>{t(`${i.code}.title`)}</strong><p>{t(`${i.code}.say`)}</p></div></div>)}</section>}
      {good.length > 0 && <section className="stack tight"><h2>{t('match.right')}</h2><ul className="good">{good.map((i) => <li key={i.key}><button onClick={() => show(i.key)}><Icon name="check" /> <Title item={i} /></button></li>)}</ul></section>}
    </div>
  )
}

function Title({ item }: { item: Item }) {
  const { t } = useText()
  const { data } = useCase()
  const doc = data.documents.find((d) => d.id === item.document_id)
  const paper = item.paper ? t(`paper.${item.paper}`) : doc ? t(`paper.${doc.type}${doc.side === 'back' ? '.back' : ''}`) : ''
  return <>{t(`${item.code}.${item.done ? 'done' : 'title'}`, { paper })}{['R01', 'R17'].includes(item.code) && paper && `: ${paper}`}</>
}

/** The two papers side by side, with the place marked on each. */
function Board({ item }: { item: Item }) {
  const { t } = useText()
  const { data } = useCase()
  const doc = data.documents.find((d) => d.id === item.document_id)
  const colour = tone(item)
  const panel = (side: Side) => (
    <figure key={side.document_id}>
      <figcaption>{t(`paper.${side.type}`)}</figcaption>
      {data.documents.find((d) => d.id === side.document_id)?.has_image ? <PaperCrop id={side.document_id} box={side.bbox} alt={side.value} tone={colour} ratio={3.3} /> : <span className="crop blank">{side.value}</span>}
      <strong className="typed">{side.value}</strong>
    </figure>
  )
  let body
  if (item.left && item.right) body = <>{panel(item.left)}{panel(item.right)}</>
  else if (item.code === 'R08' && doc) {
    const ranges = (doc.fields.distinctive_ranges?.value ?? []) as { from: string; to: string }[]
    body = (
      <>
        <figure><figcaption>{t('match.sumRead')}</figcaption><PaperCrop id={doc.id} box={item.bbox ?? null} alt={String(item.shares ?? '')} tone={colour} ratio={3.3} minWidth={0.26} /><strong className="typed">{t('match.shares', { n: item.shares ?? '?' })}</strong></figure>
        <figure><figcaption>{t('match.sum')}</figcaption><span className="sum">{ranges.map((r) => <span key={r.from}>{r.to}<br />− {r.from}<br />+ 1</span>)}</span><strong className="typed">{t('match.shares', { n: item.counted ?? '?' })}</strong></figure>
      </>
    )
  } else if (item.code === 'R22' && doc) {
    body = [['worth.shares', doc.fields.number_of_shares?.value], ['q.shares_now', data.facts.shares_now]].map(([key, n]) => (
      <figure key={String(key)}><figcaption>{t(String(key))}</figcaption><strong className="typed">{t('match.shares', { n: Number(n) || '?' })}</strong></figure>
    ))
  } else if (item.paper && ['R11'].includes(item.code)) {
    const found = data.documents.find((d) => d.type === item.paper)
    body = <figure className="one"><figcaption>{t(`paper.${item.paper}`)}</figcaption>{found?.has_image ? <PaperCrop id={found.id} box={found.fields.name?.bbox ?? null} alt={t(`paper.${item.paper}`)} tone={colour} ratio={5} minWidth={0.6} /> : <span className="crop blank dashed">{item.done ? t('match.attach') : t('match.notAdded')}</span>}</figure>
  } else if (doc?.has_image) body = <figure className="one"><figcaption>{t(`paper.${doc.type}${doc.side === 'back' ? '.back' : ''}`)}</figcaption><PaperCrop id={doc.id} box={Object.entries(doc.fields).find(([k]) => k === (item.fields?.[0] ?? item.key.split(':')[1] ?? 'transfers') || k === 'transfers')?.[1].bbox ?? null} alt="" tone={colour} ratio={5} minWidth={0.6} /></figure>
  else return null
  return <section className={`board ${colour}`} aria-label={t('step.match')}>{body}{item.done && <span className="stamp" key={item.key}>{t('match.fixed')}</span>}</section>
}

function Line({ item, open, onPick, onNext }: { item: Item; open: boolean; onPick: () => void; onNext?: () => void }) {
  const { t } = useText()
  const colour = tone(item)
  return (
    <li className={`item ${colour} ${open ? 'open' : ''}`}>
      <button className="item-head" aria-expanded={open} onClick={onPick}>
        <span className="badge"><Icon name={item.done ? 'check' : item.severity === 'BLOCK' ? 'stop' : 'alert'} size={26} /></span>
        <span className="item-title"><Title item={item} /></span>
        {item.name_class && item.code !== 'NAME_OK' && <span className="tag">{item.reviewed ? t('match.decided') : t(`class.${item.name_class}`)}</span>}
      </button>
      {open && (
        <div className="item-body">
          {item.reasons && item.reasons.length > 0 && <ul className="why">{item.reasons.map((r) => <li key={r}>{t(`why.${r}`)}</li>)}</ul>}
          {item.reason && <p><strong>{t(item.code === 'R21' ? `reason.${item.reason}` : `q.${item.reason}`)}</strong></p>}
          {item.code === 'R17' && item.value && <p><strong className="typed">{item.value}</strong></p>}
          {!item.done && <p>{t(`${item.code}.say`)}</p>}
          <div className="row">{!item.done && <Listen id={`${item.code}.say`} />}{item.source && <span className="source"><Icon name="info" /> {t('match.rule')}: {item.source}</span>}</div>
          {!item.done && <Fix item={item} />}
          {item.done && onNext && <button className="quiet self-start" onClick={onNext}>{t('common.next')} <Icon name="arrow" /></button>}
        </div>
      )}
    </li>
  )
}

function Fix({ item }: { item: Item }) {
  const { t } = useText()
  const { data, act, go, busy } = useCase()
  const [typing, setTyping] = useState(false)
  const [number, setNumber] = useState('')
  const setShares = (n: number) => act(() => call('PATCH', `/fields/${item.field_id}`, { value: n }))
  const wanted = item.code === 'R02' ? data.sample_papers.find((p) => p.role === item.person) : item.code === 'R11' ? data.sample_papers.find((p) => p.type === item.paper) : undefined
  const attach = item.paper && !['share_certificate', 'death_certificate'].includes(item.paper) && (
    <label className="attach"><input type="checkbox" checked={data.attached.includes(item.paper)} disabled={busy} onChange={(e) => act(() => call('PUT', inCase('/attached'), { paper: item.paper, on: e.target.checked }))} />{t('match.attach')}</label>
  )
  const to = (path: string, key: string, main = true) => <button className={main ? 'primary' : 'quiet'} onClick={() => go(path)}>{t(key)}</button>

  const letter = data.drafts.some((d) => d.code === 'D1') && to('/case/file', 'match.goLetter', item.code === 'R23')

  switch (item.code) {
    case 'R08':
      return (
        <div className="row">
          {item.counted && <button className="primary" disabled={busy} onClick={() => setShares(item.counted!)}>{t('match.itIs', { n: item.counted })}</button>}
          {typing ? <form className="row" onSubmit={(e) => { e.preventDefault(); if (Number(number) > 0) setShares(Number(number)) }}><input className="short" aria-label={t('field.number_of_shares')} autoFocus inputMode="numeric" value={number} onChange={(e) => setNumber(e.target.value.replace(/\D/g, ''))} /><button className="quiet">{t('common.save')}</button></form>
            : <button className="quiet" onClick={() => setTyping(true)}>{t('match.otherNumber')}</button>}
          {to('/case/confirm', 'match.goConfirm', false)}
        </div>
      )
    case 'R05':
      return <div className="row">{(['same', 'different'] as const).map((d) => <button key={d} className={d === 'same' ? 'primary' : 'quiet'} disabled={busy} onClick={() => act(() => call('POST', inCase('/reviews'), { subject: item.key.slice(4), decision: d }))}>{t(`match.${d}`)}</button>)}</div>
    case 'R01': case 'R09': case 'R17':
      return <div className="row">{to('/case/confirm', 'match.goConfirm')}</div>
    case 'R12': case 'R18': case 'R20': case 'R21': case 'R13':
      return <div className="row">{to('/case/questions', 'match.goQuestions', item.code !== 'R21' && item.code !== 'R13')}</div>
    case 'R22':
      return <><SharesNow />{letter}</>
    case 'R23':
      return <div className="row">{letter}{to('/case/questions', 'match.goQuestions', false)}</div>
    case 'R07': case 'R14':
      return <div className="row">{attach}</div>
    default:
      return (
        <div className="row">
          {wanted ? <button className="primary" disabled={busy} onClick={() => act(() => call('POST', inCase(`/sample-papers/${wanted.paper}`)))}>{t('match.useSample', { name: t(`paper.${wanted.type}`) })}</button> : to('/case/papers', 'match.goPapers')}
          {item.code === 'R11' && attach}
        </div>
      )
  }
}
