import research from './data/research-cases.json'
import { repo, type T } from './data'

export const studies = research.cases
export const researchSource = research.source
export const scoresUrl = repo + '/blob/' + research.source.commit + '/' + research.source.scorePath
export const reportUrl = repo + '/blob/' + research.source.commit + '/' + research.source.reportPath
export type StudyId = keyof typeof studies
export type Study = (typeof studies)[StudyId]
export type FilingRow = Study['rows'][number]

export function localized(t: T, text: string[]) { return t(text[0], text[1]) }
export function filedRows(study: Study, focused: boolean) {
  return focused ? study.rows.filter((item) => item.topic !== 'related') : study.rows
}
export const armNames = (t: T) => [
  t('基础问答', 'Answer without retrieval'), t('固定查询检索', 'Fixed-query retrieval'),
  t('按需追加检索', 'Retrieval on demand'),
]
