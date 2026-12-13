import { useId, type SelectHTMLAttributes } from 'react'

interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label: string
}

export function Select({ label, ...props }: SelectProps) {
  const id = useId()
  return (
    <div className="min-w-0">
      <label htmlFor={id} className="font-semibold">
        {label}
      </label>
      <select
        {...props}
        id={id}
        className="mt-1.5 min-h-11 w-full rounded-[3px] border border-muted/60 bg-sheet px-3 py-2.5"
      />
    </div>
  )
}
