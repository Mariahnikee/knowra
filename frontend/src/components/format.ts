import type { Passage } from '../api/documents'

const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' })

export const formatDate = (iso: string) => dateFormat.format(new Date(iso))

export function formatSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export function formatCount(count: number, noun: string) {
  return `${count.toLocaleString()} ${noun}${count === 1 ? '' : 's'}`
}

export function formatPages({ page_start, page_end }: Pick<Passage, 'page_start' | 'page_end'>) {
  if (page_start === null) return null
  return page_end === null || page_end === page_start
    ? `Page ${page_start}`
    : `Pages ${page_start}–${page_end}`
}
