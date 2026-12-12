import { useId, type InputHTMLAttributes, type TextareaHTMLAttributes } from 'react'

interface FieldProps {
  label: string
  hint?: string
  error?: string | false
}

type InputFieldProps = FieldProps & { multiline?: false } & InputHTMLAttributes<HTMLInputElement>
type TextareaFieldProps = FieldProps & {
  multiline: true
} & TextareaHTMLAttributes<HTMLTextAreaElement>

export function Field({ label, hint, error, ...control }: InputFieldProps | TextareaFieldProps) {
  const id = useId()
  const note = error || hint
  const shared = {
    id,
    'aria-invalid': error ? true : undefined,
    'aria-describedby': note ? `${id}-note` : undefined,
    className: `mt-1.5 w-full rounded-[3px] border bg-sheet px-3 py-2.5 ${error ? 'border-danger' : 'border-muted/60'}`,
  }

  let input
  if (control.multiline) {
    const { multiline: _, ...rest } = control
    input = <textarea rows={3} {...rest} {...shared} />
  } else {
    const { multiline: _, ...rest } = control
    input = <input {...rest} {...shared} />
  }

  return (
    <div>
      <label htmlFor={id} className="font-semibold">
        {label}
      </label>
      {input}
      {note && (
        <p id={`${id}-note`} className={`mt-1.5 text-sm ${error ? 'text-danger' : 'text-muted'}`}>
          {note}
        </p>
      )}
    </div>
  )
}
