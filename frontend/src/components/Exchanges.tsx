import { useText } from '../i18n'

/** Links only: the exchanges' terms don't allow us to copy their prices. */
export function Exchanges() {
  const { t } = useText()
  return <span className="soft exchanges">{t('q.price.find')} <a href="https://www.nseindia.com/" target="_blank" rel="noreferrer">NSE</a> · <a href="https://www.bseindia.com/" target="_blank" rel="noreferrer">BSE</a></span>
}
