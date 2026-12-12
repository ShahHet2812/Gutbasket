import { Check, Copy, RotateCcw, TriangleAlert } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { readDraft, removeDraft, writeDraft } from '../utils/drafts'
import { Button, Notice } from './ui'

type CopyState = 'idle' | 'copying' | 'copied' | 'error'

/**
 * Editable suggested reply. Drafts persist per ticket for the tab session; nothing is sent
 * from here. Mount with `key={ticketId}` so each ticket gets its own state.
 */
export function ReplyEditor({
  ticketId,
  initialReply,
  warnings,
}: {
  ticketId: string
  initialReply: string
  warnings: string[]
}) {
  const [saved] = useState(() => readDraft(ticketId))
  const [text, setText] = useState(saved?.text ?? initialReply)
  const [base, setBase] = useState(saved?.base ?? initialReply)
  const [copyState, setCopyState] = useState<CopyState>('idle')
  const [confirmReset, setConfirmReset] = useState(false)
  const editor = useRef<HTMLTextAreaElement>(null)
  const timer = useRef<number | undefined>(undefined)
  const edited = text !== initialReply
  const stale = edited && base !== initialReply

  useEffect(() => () => window.clearTimeout(timer.current), [])

  const change = (value: string) => {
    setText(value)
    setCopyState('idle')
    if (value === initialReply) removeDraft(ticketId)
    else writeDraft(ticketId, { text: value, base })
  }

  const reset = () => {
    setText(initialReply)
    setBase(initialReply)
    removeDraft(ticketId)
    setConfirmReset(false)
    setCopyState('idle')
  }

  const copy = async () => {
    window.clearTimeout(timer.current)
    setCopyState('copying')
    try {
      if (!navigator.clipboard?.writeText) throw new Error('Clipboard API unavailable')
      await navigator.clipboard.writeText(text)
      setCopyState('copied')
      timer.current = window.setTimeout(() => setCopyState('idle'), 4000)
    } catch {
      setCopyState('error')
      editor.current?.focus()
      editor.current?.select()
    }
  }

  return (
    <div>
      {warnings.length > 0 && (
        <ul className="mb-3 space-y-2" aria-label="Check before sending">
          {warnings.map((w) => (
            <li
              key={w}
              className="flex items-start gap-2 rounded-lg border border-warn/30 bg-warn-soft px-3 py-2 text-sm text-warn"
            >
              <TriangleAlert className="mt-1 size-4 shrink-0" aria-hidden />
              {w}
            </li>
          ))}
        </ul>
      )}
      {stale && (
        <Notice tone="warn" className="mb-3">
          The order changed after this draft was started. Check the draft, or reset it to load the new
          suggestion.
        </Notice>
      )}
      <div className="mb-1 flex items-center justify-between gap-2">
        <label htmlFor={`reply-${ticketId}`} className="text-xs font-semibold text-muted">
          Suggested reply (editable)
        </label>
        {edited && (
          <span className="text-xs font-semibold text-accent">Edited · draft saved in this tab</span>
        )}
      </div>
      <textarea
        ref={editor}
        id={`reply-${ticketId}`}
        value={text}
        onChange={(e) => change(e.target.value)}
        rows={9}
        className="w-full resize-y rounded-lg border border-line-strong bg-surface p-3 text-sm leading-relaxed"
      />
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <Button onClick={copy} disabled={!text.trim() || copyState === 'copying'}>
          {copyState === 'copied' ? (
            <Check className="size-4" aria-hidden />
          ) : (
            <Copy className="size-4" aria-hidden />
          )}
          Copy reply
        </Button>
        {!confirmReset && (
          <Button variant="secondary" onClick={() => setConfirmReset(true)} disabled={!edited}>
            <RotateCcw className="size-4" aria-hidden /> Reset to suggestion
          </Button>
        )}
      </div>
      {confirmReset && (
        <div
          role="group"
          aria-label="Discard your edits?"
          className="mt-3 flex flex-wrap items-center gap-2 rounded-lg border border-line bg-sunken px-3 py-2 text-sm"
        >
          <span className="mr-auto">Discard your edits and restore the suggestion?</span>
          <Button variant="secondary" onClick={() => setConfirmReset(false)} autoFocus>
            Keep editing
          </Button>
          <Button variant="primary" onClick={reset}>
            Discard edits
          </Button>
        </div>
      )}
      <p aria-live="polite" className="mt-2 min-h-6 text-sm">
        {copyState === 'copied' && <span className="text-primary">Reply copied to clipboard.</span>}
        {copyState === 'error' && (
          <span className="text-error">
            Couldn't access the clipboard. The reply is selected: press Ctrl+C (⌘C on Mac) to copy it.
          </span>
        )}
      </p>
      <p className="mt-1 text-xs text-muted">
        Nothing is sent from here. Paste the reply into WhatsApp, email or Instagram yourself.
      </p>
    </div>
  )
}
