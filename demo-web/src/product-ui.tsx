import type { ReactNode } from 'react'
import { href, type PageId } from './routes'

export function SectionNav({ page, active, label, items }: {
  page: PageId; active?: string; label: string; items: readonly (readonly [string, string])[]
}) {
  return <nav className="section-nav" aria-label={label}>{items.map(([id, title]) =>
    <a href={href(page, id)} key={id} aria-current={active === id ? 'page' : undefined}>{title}</a>
  )}</nav>
}

export function Brief({ items }: { items: readonly (readonly [string, ReactNode])[] }) {
  return <dl className="brief">{items.map(([label, value]) =>
    <div key={label}><dt>{label}</dt><dd>{value}</dd></div>
  )}</dl>
}

export function SourceLink({ url, children }: { url: string; children: ReactNode }) {
  return <a href={url} className="text-link" target="_blank" rel="noreferrer">{children}</a>
}
