import assert from 'node:assert/strict'
import { test } from 'node:test'
import { judge, newName } from '../src/worth.ts'

const LIMIT = 1_000_000 // ₹10,000

test('the sample family: 500 shares at ₹412.50', () => {
  assert.deepEqual(judge(500, 41250, 'no', true, LIMIT), { kind: 'likely', paise: 20_625_000 })
})
test('the limit itself still counts as small', () => {
  assert.equal(judge(100, 10_000, 'no', true, LIMIT).kind, 'small')
  assert.equal(judge(101, 10_000, 'no', true, LIMIT).kind, 'likely')
})
test('never calls it small when a split may have changed the count', () => {
  assert.equal(judge(10, 1000, 'yes', true, LIMIT).kind, 'smallUnsure')
  assert.equal(judge(10, 1000, 'unknown', true, LIMIT).kind, 'smallUnsure')
})
test('no market price is not the same as worthless', () => {
  assert.equal(judge(500, 0, undefined, false, LIMIT).kind, 'noMarket')
})
test('waits for real answers', () => {
  for (const [shares, price, changed] of [[0, 100, 'no'], [500, NaN, 'no'], [500, -1, 'no'], [1e9, 100, 'no'], [500, 100, undefined]] as const)
    assert.equal(judge(shares, price, changed, true, LIMIT).kind, 'empty')
})
test('finds the new name inside the full old one', () => {
  const renamed = { 'Tata Iron and Steel': 'Tata Steel' }
  assert.equal(newName('THE TATA IRON & STEEL COMPANY LTD', renamed), 'Tata Steel')
  assert.equal(newName('Bharat Loom Mills', renamed), undefined)
  assert.equal(newName('', renamed), undefined)
})
