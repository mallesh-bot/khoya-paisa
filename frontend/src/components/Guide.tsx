import { useState } from 'react'
import { useText } from '../i18n'
import { Icon } from './Icon'

/** The how-to video in the family's own language. It loads only when someone opens it. */
export function Guide() {
  const { t, lang } = useText()
  const [open, setOpen] = useState(false)
  if (!open) return <button className="ask-card guide-card" onClick={() => setOpen(true)}><span className="mic-dot"><Icon name="play" size={26} /></span><span>{t('guide.watch')}</span></button>
  return <video className="guide" key={lang} src={`/guide/${lang}.mp4`} aria-label={t('guide.watch')} controls autoPlay playsInline />
}
