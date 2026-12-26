import { useEffect, useState } from 'react'
import { useText } from '../i18n'
import { Icon } from './Icon'

const manifest: Promise<string[]> = fetch('/audio/manifest.json').then((r) => r.json()).catch(() => [])
let playing: { stop: () => void } | null = null

/** Plays the exact text on screen: a prepared Bulbul recording if there is one, otherwise the browser's own voice. */
export function useSpeech(id: string, lang: string, text: string) {
  const [source, setSource] = useState<'file' | 'browser' | null>(null)
  const [on, setOn] = useState(false)
  useEffect(() => {
    let live = true
    const pick = () => manifest.then((files) => {
      if (!live) return
      const browser = 'speechSynthesis' in window && speechSynthesis.getVoices().some((v) => v.lang.toLowerCase().startsWith(lang))
      setSource(files.includes(`${lang}/${id}`) ? 'file' : browser ? 'browser' : null)
    })
    pick()
    window.speechSynthesis?.addEventListener?.('voiceschanged', pick)
    return () => {
      live = false
      window.speechSynthesis?.removeEventListener?.('voiceschanged', pick)
    }
  }, [id, lang])
  useEffect(() => () => playing?.stop(), [id])

  const toggle = () => {
    const wasOn = on
    playing?.stop()
    if (wasOn || !source) return
    const done = () => {
      setOn(false)
      playing = null
    }
    if (source === 'file') {
      const audio = new Audio(`/audio/${lang}/${id}.mp3`)
      audio.onended = audio.onerror = done
      playing = { stop: () => { audio.pause(); done() } }
      audio.play().catch(done)
    } else {
      const words = new SpeechSynthesisUtterance(text)
      words.lang = `${lang}-IN`
      words.voice = speechSynthesis.getVoices().find((v) => v.lang.toLowerCase().startsWith(lang)) ?? null
      words.rate = 0.92
      words.onend = words.onerror = done
      playing = { stop: () => { speechSynthesis.cancel(); done() } }
      speechSynthesis.speak(words)
    }
    setOn(true)
  }
  return { can: source !== null, on, toggle }
}

export function Listen({ id }: { id: string }) {
  const { t, lang } = useText()
  const { can, on, toggle } = useSpeech(id, lang, t(id))
  if (!can) return null
  return <button className="listen" aria-pressed={on} onClick={toggle}><Icon name={on ? 'square' : 'sound'} /> {t(on ? 'common.stop' : 'common.listen')}</button>
}
