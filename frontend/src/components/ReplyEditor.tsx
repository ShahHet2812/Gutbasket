import { AlertTriangle, Check, Copy, RotateCcw } from 'lucide-react'
import { useState } from 'react'

import { Button } from './ui'

type CopyState = 'idle' | 'copied' | 'error'

export function ReplyEditor({ initialReply, warnings }: { initialReply: string; warnings: string[] }) {
  const [text, setText] = useState(initialReply)
  const [copyState, setCopyState] = useState<CopyState>('idle')
  const edited = text !== initialReply

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text)
      setCopyState('copied')
    } catch {
      setCopyState('error')
    }
    window.setTimeout(() => setCopyState('idle'), 2500)
  }

  return (
    <div>
      {warnings.length > 0 && (
        <ul className="mb-3 space-y-1.5" aria-label="Check before sending">
          {warnings.map((w) => (
            <li
              key={w}
              className="flex items-start gap-2 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900"
            >
              <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden />
              {w}
            </li>
          ))}
        </ul>
      )}
      <div className="mb-1 flex items-center justify-between">
        <label htmlFor="reply-editor" className="text-xs font-medium text-ink-600">
          Suggested reply (editable)
        </label>
        {edited && <span className="text-xs text-brew-700">Edited</span>}
      </div>
      <textarea
        id="reply-editor"
        value={text}
        onChange={(e) => setText(e.target.value)}
        rows={8}
        className="w-full resize-y rounded-lg border border-ink-200 bg-white p-3 text-sm leading-relaxed text-ink-800"
      />
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <Button onClick={copy} disabled={!text.trim()}>
          {copyState === 'copied' ? (
            <Check className="size-4" aria-hidden />
          ) : (
            <Copy className="size-4" aria-hidden />
          )}
          {copyState === 'copied' ? 'Copied' : 'Copy reply'}
        </Button>
        <Button variant="secondary" onClick={() => setText(initialReply)} disabled={!edited}>
          <RotateCcw className="size-4" aria-hidden /> Reset to suggestion
        </Button>
        <span aria-live="polite" className="text-sm">
          {copyState === 'copied' && <span className="text-emerald-700">Reply copied to clipboard.</span>}
          {copyState === 'error' && (
            <span className="text-red-700">
              Couldn't access the clipboard. Select the text and copy it manually.
            </span>
          )}
        </span>
      </div>
      <p className="mt-2 text-xs text-ink-500">
        Nothing is sent from here. Paste the reply into WhatsApp, email or Instagram yourself.
      </p>
    </div>
  )
}
