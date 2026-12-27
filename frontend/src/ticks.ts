import type { Facts } from './api'

const PROBLEMS = ['dispute', 'certificate_lost', 'minor_heir', 'foreign', 'nominee']

export const ticksFor = (facts: Facts) => (facts.owner_alive === 'yes'
  ? ['signature_changed', 'name_changed_by_marriage', 'dispute', 'certificate_lost', 'company_changed', 'location']
  : ['joint_holder_alive', 'nominee', 'dispute', 'certificate_lost', 'minor_heir', 'foreign', 'name_changed_by_marriage', 'company_changed', 'shares_changed', 'succession_paper', 'location'])

const hasPaper = (facts: Facts) => !!facts.succession_paper && facts.succession_paper !== 'none'

/** The short way: one list to tick, instead of one screen for each question. */
export function short(facts: Facts) {
  if (facts.owner_alive !== 'no') return ['owner_alive', ...(facts.owner_alive === 'yes' ? ['ticks'] : [])]
  const stop = facts.joint_holder_alive === 'yes' || PROBLEMS.some((q) => facts[q] === 'yes')
  return ['owner_alive', 'ticks', ...(hasPaper(facts) ? ['succession_paper'] : []), ...(stop ? [] : ['price', 'heirs'])]
}

export const ticked = (facts: Facts) => ticksFor(facts).filter((q) => (q === 'location' ? facts.location === 'iepf' : q === 'succession_paper' ? hasPaper(facts) : facts[q] === 'yes'))

/** A blank line means "no", but never overwrites "I don't know". Where the shares are is not assumed: our letter asks. */
export function fromTicks(facts: Facts, on: string[]): Facts {
  return Object.fromEntries(ticksFor(facts).map((q) => {
    const yes = on.includes(q)
    if (q === 'location') return [q, yes ? 'iepf' : facts.location === 'company' ? 'company' : 'unknown']
    if (q === 'succession_paper') return [q, yes ? (hasPaper(facts) ? facts[q] : 'unknown') : 'none']
    return [q, yes ? 'yes' : facts[q] === 'unknown' ? 'unknown' : 'no']
  }))
}
