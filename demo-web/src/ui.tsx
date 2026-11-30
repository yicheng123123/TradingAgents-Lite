import { ArrowUpRight, CircleDot, FlaskConical, Info } from 'lucide-react'
import type { ReactNode } from 'react'
import { archives, number, type SourceKey, type T } from './data'

export function PageHeading({ title, description, children }: { title: string; description: string; children?: ReactNode }) {
  return <div className="page-heading">
    <div><h1>{title}</h1><p>{description}</p></div>{children && <div className="heading-actions">{children}</div>}
  </div>
}
export function Panel({ title, note, action, children, className = '' }: {
  title: string; note?: string; action?: ReactNode; children: ReactNode; className?: string
}) {
  return <section className={'panel ' + className}>
    <div className="panel-head"><div><h2>{title}</h2>{note && <p>{note}</p>}</div>{action}</div>
    {children}
  </section>
}
export function Badge({ children, tone = 'neutral' }: { children: ReactNode; tone?: 'neutral' | 'good' | 'warn' | 'bad' | 'accent' }) {
  return <span className={'badge ' + tone}>{children}</span>
}
export function Provenance({ synthetic, t, replay = false }: { synthetic: boolean; t: T; replay?: boolean }) {
  const Icon = synthetic ? FlaskConical : CircleDot
  return <Badge tone={synthetic ? 'warn' : 'accent'}><Icon size={13} />{
    synthetic ? 'Synthetic Simulation' : replay ? 'Archived Replay' : t('公开归档', 'Public archive')
  }</Badge>
}
export function Source({ id, t }: { id: SourceKey; t: T }) {
  const source = archives.sources[id]
  return <details className="source">
    <summary><Info size={13} />{t('来源与口径', 'Source and definition')}</summary>
    <p lang="en">{source.definition}</p>
    <a href={source.url} target="_blank" rel="noreferrer"><span>{source.path}</span><ArrowUpRight size={13}/></a>
    <dl className="source-meta"><dt>Commit</dt><dd>{source.commit}</dd><dt>SHA-256</dt><dd>{source.sha256}</dd></dl>
  </details>
}
export function Metric({ label, value, note, color }: { label: string; value: ReactNode; note?: ReactNode; color?: 'good' | 'accent' }) {
  return <div className="metric"><span>{label}</span><strong className={color ? 'text-' + color : ''}>{value}</strong>{note && <small>{note}</small>}</div>
}
export function Table({ headers, children, label }: { headers: string[]; children: ReactNode; label: string }) {
  return <div className="table-wrap" tabIndex={0} role="region" aria-label={label}>
    <table><thead><tr>{headers.map((item) => <th scope="col" key={item}>{item}</th>)}</tr></thead><tbody>{children}</tbody></table>
  </div>
}
export function Slider({ label, value, min, max, step = 1, unit = '', onChange }: {
  label: string; value: number; min: number; max: number; step?: number; unit?: string; onChange: (n: number) => void
}) {
  const decimals = step < 1 ? (step.toString().split('.')[1]?.length ?? 0) : 0
  return <label className="slider"><span>{label}<output>{number(value, decimals)}{unit}</output></span>
    <input type="range" aria-label={label} min={min} max={max} step={step} value={value} onChange={(e) => onChange(e.currentTarget.valueAsNumber)} />
  </label>
}
export function Flow({ nodes }: { nodes: string[] }) {
  return <ol className="flow">{nodes.map((node) => <li key={node}>{node}</li>)}</ol>
}
export function Chart({ label, children }: { label: string; children: ReactNode }) {
  return <div className="chart" role="img" aria-label={label}>{children}</div>
}
export const axis = { fill: 'var(--muted)', fontSize: 11 }
export const tooltip = { background: 'var(--raised)', border: '1px solid var(--border)', color: 'var(--text)', borderRadius: 8 }
