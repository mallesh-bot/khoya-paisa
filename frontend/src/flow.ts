import type { Facts } from './api'

const NEEDS_EXPERT = ['certificate_lost', 'dispute', 'minor_heir', 'foreign', 'nominee']

/** Every question whose answer can change the papers. People can open any of them from the list of answers. */
export function every(facts: Facts) {
  const alive = facts.owner_alive
  if (alive === 'yes') return ['owner_alive', 'signature_changed', 'name_changed_by_marriage', 'dispute', 'certificate_lost', 'company_changed', 'location']
  if (alive !== 'no') return ['owner_alive']
  if (facts.joint_holder_alive === 'yes') return ['owner_alive', 'joint_holder_alive', 'dispute', 'certificate_lost', 'foreign']
  return ['owner_alive', 'joint_holder_alive', 'nominee', 'dispute', 'certificate_lost', 'minor_heir', 'foreign', 'name_changed_by_marriage', 'company_changed', 'shares_changed', 'succession_paper', 'location', 'price', 'heirs']
}

/** What we ask, one at a time: only what the forms can't be chosen without. It ends early when an expert is needed. */
export function asked(facts: Facts, oneOwner: boolean) {
  const alive = facts.owner_alive
  if (alive !== 'yes' && alive !== 'no') return ['owner_alive']
  const list = alive === 'yes' ? ['owner_alive', 'certificate_lost', 'dispute', 'signature_changed', 'name_changed_by_marriage']
    : facts.joint_holder_alive === 'yes' ? ['owner_alive', 'joint_holder_alive', 'certificate_lost', 'dispute', 'foreign']
    : ['owner_alive', ...(oneOwner ? [] : ['joint_holder_alive']), 'certificate_lost', 'dispute', 'minor_heir', 'foreign', 'nominee', 'shares_changed', 'price', 'heirs']
  const stop = list.findIndex((q) => NEEDS_EXPERT.includes(q) && facts[q] === 'yes')
  return stop < 0 ? list : list.slice(0, stop + 1)
}
