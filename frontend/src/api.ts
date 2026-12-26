export type Box = [number, number, number, number]
export type Range = { from: string; to: string }
export type Transfer = { date?: string; new_holder_name?: string; new_folio_number?: string }
export type FieldValue = string | number | string[] | Range[] | Transfer[] | null
export type Field = { id: string; value: FieldValue; read: FieldValue; latin: string | null; confirmed: boolean; confidence: number; bbox: Box | null }
export type Doc = { id: string; type: string; side: 'front' | 'back'; role: string; status: 'reading' | 'done' | 'typing'; error: string | null; has_image: boolean; paper: string | null; fields: Record<string, Field> }
export type Side = { document_id: string; type: string; field: string; value: string; bbox: Box | null }
export type Item = {
  key: string; code: string; severity: 'BLOCK' | 'ACTION' | 'INFO'; done: boolean; source: string | null; person?: string; left?: Side; right?: Side; name_class?: string; reasons?: string[]
  support?: string | null; reviewed?: boolean; document_id?: string; type?: string; fields?: string[]; field_id?: string; shares?: number; counted?: number; bbox?: Box | null; paper?: string; reason?: string; value?: string
}
export type Heir = { name: string; age: number | null; relation: string; address: string; is_claimant: boolean }
export type Facts = Record<string, string | number | undefined>
export type Lead = { id: string; turn_id: string; kind: string; value: string; quote: string; certain: boolean; status: string; today: string | null }
export type CaseData = {
  id: string; language: string; is_sample: boolean; facts: Facts; heirs: Heir[]; attached: string[]; documents: Doc[]; route: { code: string; reason?: string; value_paise: number | null }
  items: Item[]; open_items: number; ready: boolean; turns: { id: string; question_id: string; transcript: string }[]; leads: Lead[]
  sample_papers: { paper: string; type: string; side: string; role: string }[]; drafts: { code: string; name: string }[]; note?: string | null
}

export class ApiError extends Error {
  code: string
  constructor(code: string, message: string) {
    super(message)
    this.code = code
  }
}

/** The case key lives after # in the address, so browsers never send it to any server log. */
export function readKey() {
  const [id, token] = location.hash.slice(1).split('.')
  return id && token ? { id, token } : null
}

async function send(method: string, path: string, body?: unknown): Promise<Response> {
  const headers: Record<string, string> = {}
  const key = readKey()
  if (key) headers['X-Case-Token'] = key.token
  if (body !== undefined && !(body instanceof FormData)) headers['Content-Type'] = 'application/json'
  let response: Response
  try {
    response = await fetch(`/api${path}`, { method, headers, body: body instanceof FormData ? body : body === undefined ? undefined : JSON.stringify(body) })
  } catch {
    throw new ApiError('offline', 'offline')
  }
  if (!response.ok) {
    const error = (await response.json().catch(() => null))?.error
    throw new ApiError(error?.code ?? 'offline', error?.message ?? 'offline')
  }
  return response
}

export const call = async <T = CaseData>(method: string, path: string, body?: unknown): Promise<T> => {
  const response = await send(method, path, body)
  return response.status === 204 ? (undefined as T) : response.json()
}
export const inCase = (path = '') => `/cases/${readKey()?.id}${path}`

const pictures = new Map<string, Promise<string>>()
export function picture(documentId: string) {
  if (!pictures.has(documentId)) {
    const loading = send('GET', `/documents/${documentId}/image`).then((r) => r.blob()).then(URL.createObjectURL)
    loading.catch(() => pictures.delete(documentId))
    pictures.set(documentId, loading)
  }
  return pictures.get(documentId)!
}
export function forgetPictures() {
  pictures.forEach((p) => p.then(URL.revokeObjectURL, () => {}))
  pictures.clear()
}

export async function download(code: string) {
  const response = await send('GET', inCase(`/drafts/${code}`))
  const name = /filename="(.+?)"/.exec(response.headers.get('Content-Disposition') ?? '')?.[1] ?? `${code}.docx`
  const url = URL.createObjectURL(await response.blob())
  const link = Object.assign(document.createElement('a'), { href: url, download: name })
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 10_000)
}
