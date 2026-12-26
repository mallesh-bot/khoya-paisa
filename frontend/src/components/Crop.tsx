import { useEffect, useState, type CSSProperties } from 'react'
import { picture, type Box } from '../api'

/** Shows one part of a paper up close, with a mark around the detail. `box` is in fractions of the page. */
export function Crop({ src, box, alt, ratio = 2.6, whole = false, tone = 'stop', minWidth = 0.34 }: { src: string; box: Box | null; alt: string; ratio?: number; whole?: boolean; tone?: string; minWidth?: number }) {
  const [shape, setShape] = useState(0) // width / height of the picture
  const [x1, y1, x2, y2] = box ?? [0, 0, 1, 1]
  const view = whole || !box ? 1 : Math.min(1, Math.max((x2 - x1) * 1.35, minWidth))
  const frame = whole || !box ? shape || 1.4 : ratio
  const clamp = (value: number, most: number) => Math.max(0, Math.min(value, Math.max(0, most)))
  const left = clamp((x1 + x2) / 2 - view / 2, 1 - view) / view
  const high = shape ? 1 / view / shape : 0 // picture height, measured in frame widths
  const top = clamp(((y1 + y2) / 2) * high - 1 / frame / 2, high - 1 / frame)
  const pct = (n: number) => `${n * 100}%`
  const [padX, padY] = [0.005, 0.009]
  const mark: CSSProperties = { left: pct((x1 - padX) / view - left), top: pct((y1 * high - top - padY) * frame), width: pct((x2 - x1 + padX * 2) / view), height: pct(((y2 - y1) * high + padY * 2) * frame) }
  return (
    <span className="crop" style={{ aspectRatio: String(frame) }}>
      <img src={src} alt={alt} onLoad={(e) => setShape(e.currentTarget.naturalWidth / e.currentTarget.naturalHeight)} style={{ width: pct(1 / view), left: pct(-left), top: pct(-top * frame), opacity: shape ? 1 : 0 }} />
      {box && shape > 0 && <span className={`mark ${tone}`} style={mark} />}
    </span>
  )
}

export function PaperCrop({ id, ...rest }: { id: string; box: Box | null; alt: string; ratio?: number; whole?: boolean; tone?: string; minWidth?: number }) {
  const [src, setSrc] = useState<string>()
  useEffect(() => {
    let live = true
    setSrc(undefined)
    picture(id).then((url) => live && setSrc(url), () => {})
    return () => {
      live = false
    }
  }, [id])
  return src ? <Crop src={src} {...rest} /> : <span className="crop waiting" style={{ aspectRatio: String(rest.ratio ?? 2.6) }} />
}
