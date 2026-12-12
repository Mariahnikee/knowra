import { Button } from './Button'
import { Dialog } from './Dialog'
import { FormError } from './FormError'

interface ConfirmDeleteProps {
  name: string
  warning: string
  action: string
  error: Error | null
  pending: boolean
  onConfirm: () => void
  onClose: () => void
}

export function ConfirmDelete(props: ConfirmDeleteProps) {
  return (
    <Dialog title={`Delete “${props.name}”?`} onClose={props.onClose}>
      <p className="mt-3 mb-6 text-muted">{props.warning}</p>
      <FormError error={props.error} />
      <div className="mt-6 flex flex-wrap justify-end gap-3">
        <Button variant="secondary" onClick={props.onClose}>
          Cancel
        </Button>
        <Button variant="danger" disabled={props.pending} onClick={props.onConfirm}>
          {props.pending ? 'Deleting…' : props.action}
        </Button>
      </div>
    </Dialog>
  )
}
