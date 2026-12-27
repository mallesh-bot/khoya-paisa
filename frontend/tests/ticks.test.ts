import assert from 'node:assert/strict'
import { test } from 'node:test'
import { fromTicks, short, ticked } from '../src/ticks.ts'

const died = { owner_alive: 'no' }

test('nothing ticked: every legal question is answered no, and the place stays unknown', () => {
  const facts = fromTicks(died, [])
  for (const q of ['joint_holder_alive', 'nominee', 'dispute', 'certificate_lost', 'minor_heir', 'foreign', 'shares_changed']) assert.equal(facts[q], 'no', q)
  assert.equal(facts.location, 'unknown')
  assert.equal(facts.succession_paper, 'none')
  assert.deepEqual(short({ ...died, ...facts }), ['owner_alive', 'ticks', 'price', 'heirs'])
})
test('"I don\'t know" never turns into "no"', () => {
  assert.equal(fromTicks({ ...died, nominee: 'unknown' }, []).nominee, 'unknown')
})
test('a problem that needs a professional skips the price and the heirs', () => {
  assert.deepEqual(short({ ...died, ...fromTicks(died, ['dispute']) }), ['owner_alive', 'ticks'])
})
test('a will or court paper leads to one more question', () => {
  assert.ok(short({ ...died, ...fromTicks(died, ['succession_paper']) }).includes('succession_paper'))
})
test('going back shows the same ticks', () => {
  const on = ['foreign', 'succession_paper', 'location']
  assert.deepEqual(ticked({ ...died, ...fromTicks(died, on) }), on)
})
