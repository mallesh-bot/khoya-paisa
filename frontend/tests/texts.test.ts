import assert from 'node:assert/strict'
import { readdirSync, readFileSync } from 'node:fs'
import { test } from 'node:test'

const folder = new URL('../src/text/', import.meta.url)
const read = (name: string): Record<string, string> => JSON.parse(readFileSync(new URL(name, folder), 'utf8'))
const en = read('en.json')
const slots = (text: string) => (text.match(/\{\w+\}/g) ?? []).sort()

for (const name of readdirSync(folder)) {
  test(`${name} says every line, with the same blanks to fill`, () => {
    const texts = read(name)
    assert.deepEqual(Object.keys(texts).filter((k) => !(k in en)), [])
    assert.deepEqual(Object.keys(en).filter((k) => !texts[k]), [])
    for (const key in en) assert.deepEqual(slots(texts[key]), slots(en[key]), key)
  })
}
