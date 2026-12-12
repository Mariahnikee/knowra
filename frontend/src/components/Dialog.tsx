import { useId, useLayoutEffect, useRef, type ReactNode } from 'react'

interface DialogProps {
  title: string
  onClose: () => void
  children: ReactNode
}

/** A modal dialog, open for as long as it is rendered. The browser handles focus and Escape. */
export function Dialog({ title, onClose, children }: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()

  useLayoutEffect(() => {
    const dialog = ref.current
    dialog?.showModal()
    // Closing before removal is what returns focus to the button that opened it.
    return () => dialog?.close()
  }, [])

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      // The close event arrives late, so ignore one left over from before a reopening.
      onClose={(event) => !event.currentTarget.open && onClose()}
      className="m-auto w-[min(32rem,calc(100vw-2rem))] border border-line bg-sheet p-6 text-ink backdrop:bg-ink/50 sm:p-8"
    >
      <h2 id={titleId} className="text-2xl font-bold tracking-tight text-balance wrap-anywhere">
        {title}
      </h2>
      {children}
    </dialog>
  )
}
