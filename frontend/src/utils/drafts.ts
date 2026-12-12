// Reply drafts contain customer details: tab-scoped storage only, never localStorage, and
// cleared on sign-out.
const PREFIX = 'daily-brew:reply-draft:'

export interface Draft {
  text: string
  /** The suggestion the draft was edited from, to detect a changed order underneath it. */
  base: string
}

const storage = (): Storage | null => {
  try {
    return window.sessionStorage
  } catch {
    return null
  }
}

export function readDraft(ticketId: string): Draft | null {
  const raw = storage()?.getItem(PREFIX + ticketId)
  if (!raw) return null
  try {
    const parsed = JSON.parse(raw) as Draft
    return typeof parsed.text === 'string' && typeof parsed.base === 'string' ? parsed : null
  } catch {
    return null
  }
}

export function writeDraft(ticketId: string, draft: Draft) {
  try {
    storage()?.setItem(PREFIX + ticketId, JSON.stringify(draft))
  } catch {
    // Storage full or blocked: the draft still lives in memory for this page view.
  }
}

export function removeDraft(ticketId: string) {
  storage()?.removeItem(PREFIX + ticketId)
}

function draftKeys(): string[] {
  const s = storage()
  if (!s) return []
  return Array.from({ length: s.length }, (_, i) => s.key(i)).filter(
    (k): k is string => !!k && k.startsWith(PREFIX),
  )
}

export const countDrafts = () => draftKeys().length

export function clearAllDrafts() {
  const s = storage()
  for (const key of draftKeys()) s?.removeItem(key)
}
