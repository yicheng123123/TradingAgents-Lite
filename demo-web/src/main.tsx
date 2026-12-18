import { Activity, ArrowLeft, ArrowRight, BookOpenText, ChartNoAxesCombined, CircleHelp, ExternalLink, GraduationCap, Layers3, Menu, Moon, RotateCcw, Search, Sun, X } from 'lucide-react'
import { lazy, StrictMode, Suspense, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { repo, type T } from './data'
import { interview } from './interview'
import { useReplay } from './replay'
import type { StudyId } from './studies'
import { href, legacy, resolveRoute, type PageId } from './routes'
import './styles.css'
import './product.css'
import './task-driven.css'
import './real-trace.css'

const Live = lazy(() => import('./live').then((m) => ({ default: m.Live })))
const Overview = lazy(() => import('./overview').then((m) => ({ default: m.Overview })))
const DecisionCase = lazy(() => import('./decision-case').then((m) => ({ default: m.DecisionCase })))
const QaTrace = lazy(() => import('./qa-trace').then((m) => ({ default: m.QaTrace })))
const Playground = lazy(() => import('./research').then((m) => ({ default: m.Playground })))
const RagExplorer = lazy(() => import('./rag-explorer').then((m) => ({ default: m.RagExplorer })))
const Engineering = lazy(() => import('./engineering').then((m) => ({ default: m.Engineering })))
const Evaluation = lazy(() => import('./evaluation').then((m) => ({ default: m.Evaluation })))

const pages = [
  { id: 'overview', zh: '产品概览', en: 'Overview', icon: Layers3 },
  { id: 'agent-playground', zh: 'Agent 工作台', en: 'Agent Playground', icon: Activity },
  { id: 'rag-explorer', zh: 'RAG 探索', en: 'RAG Explorer', icon: Search },
  { id: 'agent-engineering', zh: 'Agent 工程', en: 'Agent Engineering', icon: BookOpenText },
  { id: 'evaluation', zh: '实验评测', en: 'Evaluation', icon: ChartNoAxesCombined },
] as const

function App() {
  const [route, setRoute] = useState(() => resolveRoute(location.hash))
  const [lang, setLang] = useState(() => localStorage.getItem('talite-demo-lang') === 'en' ? 'en' : 'zh')
  const [theme, setTheme] = useState(() => localStorage.getItem('talite-demo-theme') === 'light' ? 'light' : 'dark')
  const [mobile, setMobile] = useState(false)
  const [tour, setTour] = useState<number | null>(null)
  const [caseId, setCaseId] = useState<StudyId>('nike')
  const player = useReplay()
  const t: T = (zh, en) => lang === 'zh' ? zh : en
  const page = pages.find((item) => item.id === route.page)!
  const guide = tour === null ? null : interview[tour]

  useEffect(() => {
    function canonical() {
      const initial = location.hash.replace(/^#\/?/, '').split(/[?/]/)[0]
      if (Object.hasOwn(legacy, initial)) {
        const next = resolveRoute(location.hash)
        history.replaceState(null, '', href(next.page, next.section))
      }
    }
    canonical()
    function read() {
      canonical()
      setRoute(resolveRoute(location.hash))
      setMobile(false)
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', read)
    return () => window.removeEventListener('hashchange', read)
  }, [])
  useEffect(() => {
    document.documentElement.lang = lang === 'zh' ? 'zh-CN' : 'en'
    localStorage.setItem('talite-demo-lang', lang)
  }, [lang])
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    localStorage.setItem('talite-demo-theme', theme)
  }, [theme])

  function go(id: PageId, section?: string) {
    location.hash = href(id, section)
    setMobile(false)
  }
  function changeTour(index: number) {
    setTour(index)
    go(interview[index].page, interview[index].section)
  }
  function openCase(caseId: 'pit' | 'archived') {
    player.selectCase(caseId)
    go('agent-playground', 'developer-trace')
  }

  return <div className="app-shell">
    <a href="#content" className="skip" onClick={(event) => {
      event.preventDefault()
      document.getElementById('content')?.focus()
    }}>{t('跳到内容', 'Skip to content')}</a>
    {mobile && <button type="button" className="mobile-overlay" onClick={() => setMobile(false)}
      aria-label={t('关闭导航', 'Close navigation')}/>}
    <aside className={'sidebar ' + (mobile ? 'mobile-open' : '')} id="workspace-nav">
      <a className="brand" href={href('overview')} onClick={() => setMobile(false)}>
        <div className="brand-icon"><Activity size={20}/></div>
        <div><strong>TradingAgents<span>-Lite</span></strong><small>{t('可审计金融研究', 'Auditable research')}</small></div>
      </a>
      <nav aria-label={t('工作区导航', 'Workspace navigation')}>
        <p className="nav-label">{t('研究终端', 'Research terminal')}</p>
        {pages.map(({ id, zh, en, icon: Icon }) => <a key={id} href={href(id)}
          aria-current={route.page === id ? 'page' : undefined} onClick={() => setMobile(false)}>
          <Icon size={17}/><span>{t(zh, en)}</span>
        </a>)}
      </nav>
      <div className="sidebar-footer">
        <button type="button" className={'tour-button ' + (guide ? 'active' : '')} onClick={() => changeTour(tour ?? 0)}>
          <GraduationCap size={19}/><span>{t('面试模式', 'Interview Mode')}<small>{t('实操导览 · 5 分钟', 'Hands-on · 5 minutes')}</small></span>
        </button>
        <a href={repo} target="_blank" rel="noreferrer" className="source-repo"><ExternalLink size={15}/> GitHub</a>
      </div>
    </aside>
    <div className="main-shell">
      <header className="topbar">
        <button type="button" className="icon-button menu-button" aria-label={t('打开导航', 'Open navigation')}
          aria-expanded={mobile} aria-controls="workspace-nav" onClick={() => setMobile(!mobile)}><Menu size={20}/></button>
        <div className="breadcrumb"><strong>{t(page.zh, page.en)}</strong></div>
        <div className="topbar-utilities">
          <span className="offline"><span className="status-dot"/>{route.page === 'agent-playground' && route.section === 'live'
            ? t('Live · 连接后运行', 'Live · connect to run')
            : t('离线 · 历史执行记录', 'Offline · recorded runs')}</span>
          <button type="button" className="icon-button language-button" onClick={() => setLang(lang === 'zh' ? 'en' : 'zh')}
            aria-label={lang === 'zh' ? 'Switch to English' : '切换为中文'}>{lang === 'zh' ? 'EN' : '中'}</button>
          <button type="button" className="icon-button" aria-label={theme === 'dark' ? t('切换浅色主题', 'Switch to light theme') : t('切换深色主题', 'Switch to dark theme')}
            onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}>{theme === 'dark' ? <Sun size={18}/> : <Moon size={18}/>}</button>
        </div>
      </header>
      <main id="content" tabIndex={-1}>
        {guide && tour !== null && <section className="interview" aria-label={t('面试模式', 'Interview Mode')}>
          <div className="interview-icon"><GraduationCap size={21}/></div>
          <div className="interview-copy"><strong>{t('面试模式', 'Interview Mode')} <span>{tour + 1} / {interview.length} · {guide.duration}s</span></strong>
            <p>{t(guide.zh, guide.en)}</p>
          </div>
          <div className="interview-controls">
            <button type="button" className="icon-button" aria-label={t('上一步', 'Previous')} disabled={tour === 0} onClick={() => changeTour(tour - 1)}><ArrowLeft size={17}/></button>
            <button type="button" className="icon-button" aria-label={t('下一步', 'Next')} disabled={tour === interview.length - 1} onClick={() => changeTour(tour + 1)}><ArrowRight size={17}/></button>
            <button type="button" className="icon-button" aria-label={t('重置导览', 'Reset tour')} onClick={() => changeTour(0)}><RotateCcw size={16}/></button>
            <button type="button" className="icon-button" aria-label={t('退出导览', 'Exit tour')} onClick={() => setTour(null)}><X size={17}/></button>
          </div>
        </section>}
        <div className={'page stack page-' + route.page}>
          <Suspense fallback={<p role="status" className="muted">{t('正在载入工作区…', 'Loading workspace…')}</p>}>
            {route.page === 'overview' && <Overview t={t} begin={() => changeTour(0)}/>}
            {route.page === 'agent-playground' && (route.section === 'live' ? <Live t={t}/> : route.section?.startsWith('developer-')
              ? <Playground t={t} player={player} section={route.section.slice('developer-'.length)}
                changeSection={(next) => go('agent-playground', 'developer-' + next)}/>
              : <DecisionCase t={t} section={route.section ?? 'report'}/>)}
            {route.page === 'rag-explorer' && (['optimization','technical','context-lab','filing-walkthrough','protocol'].includes(route.section ?? '')
              ? <RagExplorer t={t} caseId={caseId} select={setCaseId} section={route.section === 'context-lab' ? 'context'
                : route.section === 'filing-walkthrough' ? 'retrieval' : route.section === 'protocol' ? 'agentic' : route.section!}/>
              : <QaTrace key={route.section} t={t} section={route.section ?? 'retrieval'}/>)}
            {route.page === 'agent-engineering' && <Engineering t={t} section={route.section ?? 'workflow'}
              openCase={openCase} guided={guide?.section === 'reliability' && guide.page === route.page}/>}
            {route.page === 'evaluation' && <Evaluation t={t} section={route.section ?? 'qa'}/>}
          </Suspense>
        </div>
        <footer><span>{t('记录回放与公开实验归档', 'Recorded cases and public experiment archives')}</span>
          <a href={repo + '/blob/f90cdaca4ebc66be0815f958deb0c46308ee9759/docs/limitations.md'} target="_blank" rel="noreferrer"><CircleHelp size={15}/>{t('研究局限', 'Research limits')}</a>
        </footer>
      </main>
    </div>
  </div>
}

createRoot(document.getElementById('root')!).render(<StrictMode><App/></StrictMode>)
