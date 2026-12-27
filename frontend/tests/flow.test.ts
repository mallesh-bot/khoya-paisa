import assert from 'node:assert/strict'
import { test } from 'node:test'
import { asked } from '../src/flow.ts'

const died = { owner_alive: 'no' }
const BLOCKING = ['joint_holder_alive', 'certificate_lost', 'dispute', 'minor_heir', 'foreign', 'nominee', 'shares_changed', 'price', 'heirs']

test('asks everything the server needs before it can choose a form', () => {
  assert.deepEqual(asked(died, false), ['owner_alive', ...BLOCKING])
})
test('skips the second owner when the checked certificate shows only one', () => {
  assert.deepEqual(asked({ ...died, joint_holder_alive: 'no' }, true), ['owner_alive', ...BLOCKING.slice(1)])
})
test('stops at the first answer that needs an expert', () => {
  assert.deepEqual(asked({ ...died, joint_holder_alive: 'no', certificate_lost: 'no', dispute: 'yes' }, true), ['owner_alive', 'certificate_lost', 'dispute'])
})
test('a living second owner needs no price or heirs', () => {
  assert.ok(!asked({ ...died, joint_holder_alive: 'yes' }, false).some((q) => q === 'price' || q === 'heirs'))
})
test('nothing more is asked until we know if the owner is alive', () => {
  assert.deepEqual(asked({}, false), ['owner_alive'])
  assert.deepEqual(asked({ owner_alive: 'unknown' }, false), ['owner_alive'])
})
