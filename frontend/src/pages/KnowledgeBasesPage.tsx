import { useRef, useState } from 'react'
import { ApiError } from '../api/client'
import {
  useDeleteKnowledgeBase,
  useKnowledgeBases,
  useSaveKnowledgeBase,
  type KnowledgeBase,
} from '../api/knowledgeBases'
import { Button } from '../components/Button'
import { Dialog } from '../components/Dialog'
import { Field } from '../components/Field'
import { FormError } from '../components/FormError'
import { LoadError } from '../components/LoadError'

type OpenDialog =
  | { kind: 'create' }
  | { kind: 'edit'; item: KnowledgeBase }
  | { kind: 'delete'; item: KnowledgeBase }

const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' })

export function KnowledgeBasesPage() {
  const { data: items, isPending, error, refetch, isFetching } = useKnowledgeBases()
  const [dialog, setDialog] = useState<OpenDialog | null>(null)
  const heading = useRef<HTMLHeadingElement>(null)
  const close = () => setDialog(null)

  return (
    <section className="py-10 sm:py-14">
      <title>Knowledge bases | Knowra</title>
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-4">
        <div>
          <h1 ref={heading} tabIndex={-1} className="text-4xl font-bold tracking-tight outline-none">
            Knowledge bases
          </h1>
          <p className="mt-2 max-w-[38rem] text-muted">
            Group related documents, such as contracts or policies. Only you can see yours.
          </p>
        </div>
        <Button onClick={() => setDialog({ kind: 'create' })}>New knowledge base</Button>
      </div>

      {isPending && <p className="mt-10 text-muted">Loading knowledge bases…</p>}
      {error && !items && (
        <LoadError error={error} onRetry={() => void refetch()} retrying={isFetching} />
      )}
      {items?.length === 0 && (
        <div className="mt-10 border border-line bg-sheet px-6 py-12 sm:px-10">
          <h2 className="text-xl font-bold">You have no knowledge bases yet</h2>
          <p className="mt-2 max-w-[34rem] text-muted">
            Create one now to set up how you want to organise your work. You’ll be able to add
            documents when uploads open.
          </p>
        </div>
      )}
      {items && items.length > 0 && (
        <ul className="mt-10 divide-y divide-line border border-line bg-sheet">
          {items.map((item) => (
            <li
              key={item.id}
              className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3 px-5 py-5 sm:px-7"
            >
              <div className="min-w-0 flex-[1_1_20rem]">
                <h2 className="text-lg font-bold wrap-anywhere">{item.name}</h2>
                {item.description && <p className="mt-1 wrap-anywhere">{item.description}</p>}
                <p className="mt-1.5 text-sm text-muted">
                  Created {dateFormat.format(new Date(item.created_at))}
                </p>
              </div>
              <div className="-ml-2 flex gap-2 sm:ml-0">
                <Button
                  variant="text"
                  aria-label={`Edit ${item.name}`}
                  onClick={() => setDialog({ kind: 'edit', item })}
                >
                  Edit
                </Button>
                <Button
                  variant="text"
                  aria-label={`Delete ${item.name}`}
                  onClick={() => setDialog({ kind: 'delete', item })}
                >
                  Delete
                </Button>
              </div>
            </li>
          ))}
        </ul>
      )}

      {dialog?.kind === 'create' && <EditDialog onClose={close} />}
      {dialog?.kind === 'edit' && <EditDialog item={dialog.item} onClose={close} />}
      {dialog?.kind === 'delete' && (
        <DeleteDialog
          item={dialog.item}
          onClose={close}
          onDeleted={() => {
            close()
            // The button that opened the dialog is gone, so give focus somewhere sensible.
            requestAnimationFrame(() => heading.current?.focus())
          }}
        />
      )}
    </section>
  )
}

function EditDialog({ item, onClose }: { item?: KnowledgeBase; onClose: () => void }) {
  const save = useSaveKnowledgeBase(item?.id)
  const rejected = (field: string) =>
    save.error instanceof ApiError && save.error.fields.includes(field)
  const nameTaken = save.error instanceof ApiError && save.error.code === 'name_taken'
  const shownInField = nameTaken || rejected('name') || rejected('description')

  return (
    <Dialog title={item ? 'Edit knowledge base' : 'New knowledge base'} onClose={onClose}>
      <form
        className="mt-6 space-y-5"
        onSubmit={(event) => {
          event.preventDefault()
          const data = new FormData(event.currentTarget)
          save.mutate(
            {
              name: String(data.get('name') ?? ''),
              description: String(data.get('description') ?? ''),
            },
            { onSuccess: onClose },
          )
        }}
      >
        {!shownInField && <FormError error={save.error} />}
        <Field
          label="Name"
          name="name"
          defaultValue={item?.name}
          required
          maxLength={100}
          autoComplete="off"
          error={nameTaken ? save.error?.message : rejected('name') && 'Enter a name.'}
        />
        <Field
          multiline
          label="Description (optional)"
          name="description"
          defaultValue={item?.description}
          maxLength={500}
          error={rejected('description') && 'Use up to 500 characters.'}
        />
        <div className="flex flex-wrap justify-end gap-3">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={save.isPending}>
            {save.isPending ? 'Saving…' : item ? 'Save changes' : 'Create knowledge base'}
          </Button>
        </div>
      </form>
    </Dialog>
  )
}

interface DeleteDialogProps {
  item: KnowledgeBase
  onClose: () => void
  onDeleted: () => void
}

function DeleteDialog({ item, onClose, onDeleted }: DeleteDialogProps) {
  const remove = useDeleteKnowledgeBase(item.id)
  return (
    <Dialog title={`Delete “${item.name}”?`} onClose={onClose}>
      <p className="mt-3 mb-6 text-muted">This can’t be undone.</p>
      <FormError error={remove.error} />
      <div className="mt-6 flex flex-wrap justify-end gap-3">
        <Button variant="secondary" onClick={onClose}>
          Cancel
        </Button>
        <Button
          variant="danger"
          disabled={remove.isPending}
          onClick={() => remove.mutate(undefined, { onSuccess: onDeleted })}
        >
          {remove.isPending ? 'Deleting…' : 'Delete knowledge base'}
        </Button>
      </div>
    </Dialog>
  )
}
