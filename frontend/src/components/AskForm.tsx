import { useId, useState } from 'react'
import { useAsk, type Turn } from '../api/conversations'
import { Button } from './Button'
import { FormError } from './FormError'

interface AskFormProps {
  kbId: string
  conversationId?: string
  label: string
  onAnswered: (turn: Turn) => void
}

export function AskForm({ kbId, conversationId, label, onAnswered }: AskFormProps) {
  const id = useId()
  const [question, setQuestion] = useState('')
  const ask = useAsk(kbId, conversationId)

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault()
        const text = question.trim()
        if (!text || ask.isPending) return
        ask.mutate(text, {
          onSuccess: (turn) => {
            setQuestion('')
            onAnswered(turn)
          },
        })
      }}
    >
      <label htmlFor={id} className="text-xl font-bold">
        {label}
      </label>
      <textarea
        id={id}
        value={question}
        onChange={(event) => setQuestion(event.target.value)}
        onKeyDown={(event) => {
          // Not while an input method is composing, where Enter picks a character.
          if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
            event.preventDefault()
            event.currentTarget.form?.requestSubmit()
          }
        }}
        required
        rows={2}
        maxLength={1000}
        readOnly={ask.isPending}
        className="mt-3 block w-full resize-y rounded-[3px] border border-muted/60 bg-sheet px-4 py-3 text-lg leading-snug read-only:text-muted"
      />
      <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2">
        <Button type="submit" disabled={ask.isPending}>
          Ask
        </Button>
        <p role="status" className="text-muted">
          {ask.isPending && 'Reading the documents and checking quotes…'}
        </p>
      </div>
      {ask.error && (
        <div className="mt-4">
          <FormError error={ask.error} />
        </div>
      )}
    </form>
  )
}
