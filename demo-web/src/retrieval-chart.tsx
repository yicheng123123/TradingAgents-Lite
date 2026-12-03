import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { archives, number, type T } from './data'
import { axis, Chart, tooltip } from './ui'

export const recall = [
  ...Object.entries(archives.retrieval.recall_at_5_percent).map(([version, value]) => ({ version: version.split('/')[0], value })),
  { version: 'V7', value: archives.retrieval_v7.public.recallAt5 * 100 },
]
export function RecallChart({ t }: { t: T }) {
  return <Chart label={t('六个版本的页级 Recall@5', 'Page Recall@5 across six revisions')}>
    <ResponsiveContainer width="100%" height="100%" minWidth={0}>
      <LineChart data={recall} margin={{ top: 12, right: 18, bottom: 4, left: 0 }}>
        <CartesianGrid vertical={false} stroke="var(--border)" strokeDasharray="3 5"/>
        <XAxis dataKey="version" tick={axis} axisLine={false} tickLine={false} tickMargin={8}/>
        <YAxis width={47} domain={[30, 75]} ticks={[30, 40, 50, 60, 70]} tickFormatter={(x) => x + '%'} tick={axis} axisLine={false} tickLine={false}/>
        <Tooltip contentStyle={tooltip} formatter={(value) => [number(Number(value), 2) + '%', 'Recall@5']}/>
        <Line type="linear" dataKey="value" stroke="var(--accent)" strokeWidth={2.6} dot={{ r: 4 }} isAnimationActive={false}/>
      </LineChart>
    </ResponsiveContainer>
  </Chart>
}
