import '@fontsource-variable/anek-latin/wght.css'
import '@fontsource-variable/anek-devanagari/wght.css'
import '@fontsource-variable/anek-telugu/wght.css'
import '@fontsource-variable/anek-tamil/wght.css'
import '@fontsource-variable/anek-kannada/wght.css'
import '@fontsource-variable/anek-malayalam/wght.css'
import '@fontsource-variable/anek-bangla/wght.css'
import '@fontsource-variable/anek-gujarati/wght.css'
import '@fontsource-variable/anek-gurmukhi/wght.css'
import '@fontsource-variable/anek-odia/wght.css'
import '@fontsource/kalam/400.css'
import '@fontsource/tiro-devanagari-hindi/400.css'
import { createRoot } from 'react-dom/client'
import { App } from './App'
import { loadLang, savedLang } from './i18n'
import './styles.css'

const start = savedLang()
const ready = await loadLang(start).then(() => start, () => 'en' as const)
createRoot(document.getElementById('root')!).render(<App start={ready} />)
