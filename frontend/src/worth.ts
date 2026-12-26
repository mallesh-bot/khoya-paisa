export type Answer = 'yes' | 'no' | 'unknown'
export type Verdict = { kind: 'empty' | 'noMarket' | 'likely' | 'small' | 'smallUnsure'; paise?: number }

/** An estimate only: the count on the paper times a price the family typed. `quickPaise` is SEBI's limit for the short form. */
export function judge(shares: number, pricePaise: number, changed: Answer | undefined, listed: boolean, quickPaise: number): Verdict {
  if (!listed) return { kind: 'noMarket' }
  if (!(shares > 0 && shares < 1e9) || !(pricePaise > 0 && pricePaise <= 1e11) || !changed) return { kind: 'empty' }
  const paise = shares * pricePaise
  if (paise > quickPaise) return { kind: 'likely', paise }
  return { kind: changed === 'no' ? 'small' : 'smallUnsure', paise } // a split can turn a small amount into a large one
}

/** Today's name for a company that was renamed, so people search for the right one. */
export function newName(typed: string, renamed: Record<string, string>) {
  const plain = (s: string) => s.toLowerCase().replaceAll('&', 'and').replace(/\s+/g, ' ')
  return Object.entries(renamed).find(([old]) => plain(typed).includes(plain(old)))?.[1]
}
