import { createContext, useContext } from 'react'
import type { CaseData } from './api'

export type Go = (path: string, key?: string) => void
export type CaseState = {
  data: CaseData
  busy: boolean
  /** Runs a change, stores the fresh case it returns, and shows any error. Returns null if it failed. */
  act: (work: () => Promise<CaseData>) => Promise<CaseData | null>
  fail: (error: unknown) => void
  go: Go
}
export const CaseContext = createContext<CaseState | null>(null)
export const useCase = () => useContext(CaseContext)!
