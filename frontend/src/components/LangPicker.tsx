import { byComputer, LANGUAGES, useText, type Lang } from '../i18n'

export function LangPicker({ bare = false }: { bare?: boolean }) {
  const { t, lang, setLang } = useText()
  return (
    <label className="select lang">{bare ? <span className="hidden">{t('start.language')}</span> : t('start.language')}
      <select value={lang} onChange={(e) => setLang(e.target.value as Lang)}>{LANGUAGES.map(([code, name]) => <option key={code} value={code}>{name}</option>)}</select>
    </label>
  )
}

export function ComputerNote() {
  const { t, lang } = useText()
  return byComputer(lang) ? <p className="soft computer-note">{t('lang.machine')}</p> : null
}
