import { createContext, useContext } from 'react'
import en from './text/en.json'

export type Lang = 'en' | 'hi' | 'te' | 'ta' | 'kn' | 'ml' | 'mr' | 'bn' | 'gu' | 'pa' | 'od'
export type TextKey = keyof typeof en
const texts: Partial<Record<Lang, Record<string, string>>> = { en }
const files = import.meta.glob<Record<string, string>>(['./text/*.json', '!./text/en.json'], { import: 'default' })

/** Fetches a language the first time it is needed. English is always here, and fills any gap. */
export async function loadLang(lang: Lang) {
  texts[lang] ??= await files[`./text/${lang}.json`]()
}

export function translate(lang: Lang, key: string, vars: Record<string, string | number> = {}) {
  const text = texts[lang]?.[key] ?? (en as Record<string, string>)[key] ?? key
  return text.replace(/\{(\w+)\}/g, (_, name) => String(vars[name] ?? ''))
}
export const hasText = (key: string) => key in en

export const LangContext = createContext<{ lang: Lang; setLang: (l: Lang) => void }>({ lang: 'en', setLang: () => {} })
export function useText() {
  const { lang, setLang } = useContext(LangContext)
  return { lang, setLang, t: (key: TextKey | (string & {}), vars?: Record<string, string | number>) => translate(lang, key, vars) }
}

/** Languages of the app, of the family's answers and of the papers. */
export const LANGUAGES: [Lang, string][] = [
  ['en', 'English'], ['hi', 'हिन्दी'], ['te', 'తెలుగు'], ['ta', 'தமிழ்'], ['kn', 'ಕನ್ನಡ'], ['ml', 'മലയാളം'], ['mr', 'मराठी'], ['bn', 'বাংলা'], ['gu', 'ગુજરાતી'], ['pa', 'ਪੰਜਾਬੀ'], ['od', 'ଓଡ଼ିଆ'],
]
export const rupees = (paise: number, digits = 0) => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', minimumFractionDigits: digits, maximumFractionDigits: digits }).format(paise / 100)

/** Only English and Hindi were written by a person. */
export const byComputer = (lang: Lang) => lang !== 'en' && lang !== 'hi'
export const savedLang = () => LANGUAGES.find(([code]) => code === localStorage.getItem('lang'))?.[0] ?? 'en'
