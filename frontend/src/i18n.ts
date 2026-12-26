import { createContext, useContext } from 'react'
import en from './text/en.json'
import hi from './text/hi.json'

export type Lang = 'en' | 'hi'
export type TextKey = keyof typeof en
const texts: Record<Lang, Record<string, string>> = { en, hi }

export function translate(lang: Lang, key: string, vars: Record<string, string | number> = {}) {
  const text = texts[lang][key] ?? texts.en[key] ?? key
  return text.replace(/\{(\w+)\}/g, (_, name) => String(vars[name] ?? ''))
}
export const hasText = (key: string) => key in en

export const LangContext = createContext<{ lang: Lang; setLang: (l: Lang) => void }>({ lang: 'en', setLang: () => {} })
export function useText() {
  const { lang, setLang } = useContext(LangContext)
  return { lang, setLang, t: (key: TextKey | (string & {}), vars?: Record<string, string | number>) => translate(lang, key, vars) }
}

/** Languages the family can speak in, or that papers can be written in. */
export const SPOKEN: [string, string][] = [
  ['en', 'English'], ['hi', 'हिन्दी'], ['te', 'తెలుగు'], ['ta', 'தமிழ்'], ['kn', 'ಕನ್ನಡ'], ['ml', 'മലയാളം'], ['mr', 'मराठी'], ['bn', 'বাংলা'], ['gu', 'ગુજરાતી'], ['pa', 'ਪੰਜਾਬੀ'], ['od', 'ଓଡ଼ିଆ'],
]
export const rupees = (paise: number, digits = 0) => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', minimumFractionDigits: digits, maximumFractionDigits: digits }).format(paise / 100)
