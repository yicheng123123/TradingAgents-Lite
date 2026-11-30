import { Activity, ArrowLeft, ArrowRight, BookOpenText, Bot, BrainCircuit, ChartNoAxesCombined, ChevronDown, CircleHelp, Database, GitFork, ExternalLink, GraduationCap, Layers3, Menu, Moon, Network, RotateCcw, Search, ShieldCheck, Sun, X } from 'lucide-react'
import { lazy, StrictMode, Suspense, useEffect, useMemo, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { caseLabels, replayFor, repo, type CaseKey, type T } from './data'
import { interview } from './interview'
import './styles.css'

const Benchmark = lazy(() => import('./benchmark').then((m) => ({ default: m.Benchmark })))
const Harness = lazy(() => import('./harness').then((m) => ({ default: m.Harness })))
const Context = lazy(() => import('./labs').then((m) => ({ default: m.Context })))
const Debate = lazy(() => import('./labs').then((m) => ({ default: m.Debate })))
const Memory = lazy(() => import('./labs').then((m) => ({ default: m.Memory })))
const Retrieval = lazy(() => import('./labs').then((m) => ({ default: m.Retrieval })))
const Overview = lazy(() => import('./overview').then((m) => ({ default: m.Overview })))
const Research = lazy(() => import('./research').then((m) => ({ default: m.Research })))

const pages = [
  { id: 'overview', zh: '项目概览', en: 'Overview', icon: Layers3 },
  { id: 'research', zh: '研究工作区', en: 'Research', icon: Activity },
  { id: 'trace', zh: '执行轨迹', en: 'Agent Trace', icon: Network },
  { id: 'retrieval', zh: '检索实验室', en: 'Retrieval Lab', icon: Search },
  { id: 'context', zh: '上下文工程', en: 'Context Engineering', icon: BookOpenText },
  { id: 'memory', zh: '记忆实验室', en: 'Memory Lab', icon: BrainCircuit },
  { id: 'debate', zh: '条件辩论', en: 'Debate', icon: GitFork },
  { id: 'harness', zh: 'Agent Harness', en: 'Agent Harness', icon: ShieldCheck },
  { id: 'benchmark', zh: '基准评测', en: 'Benchmark', icon: ChartNoAxesCombined },
] as const
type Route = typeof pages[number]['id']
const routeOf = () => {
  const path = location.hash.replace(/^#\/?/, '').split(/[?/]/)[0]
  return pages.find((page) => page.id === path)?.id ?? 'overview'
}
const go = (route: Route) => { location.hash = '/' + route }

function App() {
  const [route, setRoute] = useState(routeOf)
  const [lang, setLang] = useState(() => localStorage.getItem('talite-demo-lang') === 'en' ? 'en' : 'zh')
  const [theme, setTheme] = useState(() => localStorage.getItem('talite-demo-theme') === 'light' ? 'light' : 'dark')
  const [mobile, setMobile] = useState(false)
  const [scenario, setScenario] = useState<CaseKey>('basic')
  const [step, setStep] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [selected, setSelected] = useState(0)
  const [inspection, setInspection] = useState(false)
  const [tour, setTour] = useState<number | null>(null)
  const replay = useMemo(() => replayFor(scenario), [scenario])
  const t: T = (zh, en) => lang === 'zh' ? zh : en
  const labels = caseLabels(t)
  const currentPage = pages.find((page) => page.id === route)!
  const guide = tour === null ? null : interview[tour]
  const activeReplay = playing && step < replay.events.length

  useEffect(() => {
    const read = () => {
      setRoute(routeOf())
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
  useEffect(() => {
    if (!activeReplay) return
    const timer = window.setTimeout(() => {
      const next = step + 1
      setStep(next)
      if (!inspection) setSelected(step)
      if (next === replay.events.length) setPlaying(false)
    }, 430)
    return () => window.clearTimeout(timer)
  }, [activeReplay, step, replay.events.length, inspection])

  function resetReplay() { setStep(0); setPlaying(false); setSelected(0); setInspection(false) }
  function selectCase(key: CaseKey) {
    setScenario(key)
    resetReplay()
    if (route !== 'research' && route !== 'trace') go('research')
  }
  function changeTour(index: number) {
    setTour(index)
    go(interview[index].route)
  }
  const play = {
    t, scenario, replay, step, playing: activeReplay, selected,
    setSelected: (index: number) => { setSelected(index); setInspection(true) },
    run: () => {
      if (step >= replay.events.length) resetReplay()
      setPlaying(true)
    },
    pause: () => setPlaying(false),
    forward: () => {
      setPlaying(false)
      setInspection(false)
      setSelected(Math.min(step, replay.events.length - 1))
      setStep((n) => Math.min(n + 1, replay.events.length))
    },
    reset: resetReplay,
  }
  const content = {
    overview: () => <Overview t={t} begin={() => changeTour(0)}/>,
    research: () => <Research key={scenario} {...play} trace={false}/>,
    trace: () => <Research key={scenario} {...play} trace/>,
    retrieval: () => <Retrieval t={t}/>,
    context: () => <Context t={t}/>,
    memory: () => <Memory t={t}/>,
    debate: () => <Debate t={t}/>,
    harness: () => <Harness t={t} openArchived={() => selectCase('archived')}/>,
    benchmark: () => <Benchmark t={t}/>,
  }
  return <div className="app-shell">
    <a href="#content" className="skip" onClick={(e) => { e.preventDefault(); document.getElementById('content')?.focus() }}>{t('跳到内容', 'Skip to content')}</a>
    {mobile && <button type="button" className="mobile-overlay" onClick={() => setMobile(false)} aria-label={t('关闭导航', 'Close navigation')}/>}
    <aside className={'sidebar ' + (mobile ? 'mobile-open' : '')} id="workspace-nav">
      <a className="brand" href="#/overview"><div className="brand-icon"><Activity size={20}/></div>
        <div><strong>TradingAgents<span>-Lite</span></strong><small>{t('金融研究终端', 'Research Terminal')}</small></div>
      </a>
      <nav aria-label={t('工作区导航', 'Workspace navigation')}>
        <p className="nav-label">{t('工作区', 'Workspaces')}</p>
        {pages.map(({ id, zh, en, icon: Icon }) => <a href={'#/' + id} key={id} aria-current={route === id ? 'page' : undefined} onClick={() => setMobile(false)}>
          <Icon size={17}/><span>{t(zh, en)}</span>
        </a>)}
      </nav>
      <div className="sidebar-footer">
        <button type="button" className={'tour-button ' + (guide ? 'active' : '')} onClick={() => { changeTour(tour ?? 0); setMobile(false) }}>
          <GraduationCap size={19}/><span>{t('面试模式', 'Interview Mode')}<small>{t('5 分钟导览', '5-minute walkthrough')}</small></span><ArrowRight size={15}/>
        </button>
        <a href={repo} target="_blank" rel="noreferrer" className="source-repo"><ExternalLink size={16}/> GitHub <span>v1.0.0</span></a>
      </div>
    </aside>
    <div className="main-shell">
      <header className="topbar">
        <button type="button" className="icon-button menu-button" aria-label={t('打开导航', 'Open navigation')} aria-expanded={mobile} aria-controls="workspace-nav" onClick={() => setMobile(!mobile)}><Menu size={20}/></button>
        <div className="breadcrumb"><span>{t('研究终端', 'Terminal')}</span><span className="sep">/</span><strong>{t(currentPage.zh, currentPage.en)}</strong></div>
        <div className="topbar-utilities">
          <span className="offline"><span className="status-dot"/>{t('离线 · 0 API', 'Offline · 0 API')}</span>
          <label className="case-picker"><Bot size={16}/><select aria-label={t('演示案例', 'Demo case')} value={scenario}
            onChange={(e) => selectCase(e.currentTarget.value as CaseKey)}>
            {Object.entries(labels).map(([key, label]) => <option value={key} key={key}>{label}</option>)}
          </select><ChevronDown size={14} className="picker-chevron"/></label>
          <button type="button" className="icon-button language-button" onClick={() => setLang(lang === 'zh' ? 'en' : 'zh')} aria-label={lang === 'zh' ? 'Switch to English' : '切换为中文'}>{lang === 'zh' ? 'EN' : '中'}</button>
          <button type="button" className="icon-button" aria-label={theme === 'dark' ? t('切换浅色主题', 'Switch to light theme') : t('切换深色主题', 'Switch to dark theme')}
            onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}>{theme === 'dark' ? <Sun size={18}/> : <Moon size={18}/>}</button>
        </div>
      </header>
      <main id="content" tabIndex={-1}>
        {guide && tour !== null && <section className="interview" aria-label={t('面试模式', 'Interview Mode')}>
          <div className="interview-icon"><GraduationCap size={21}/></div>
          <div className="interview-copy"><strong>{t('面试模式', 'Interview Mode')} <span>{tour + 1} / {interview.length} · {guide.duration}s</span></strong>
            <p>{t(guide.zh, guide.en)}</p></div>
          <div className="interview-controls">
            <button type="button" className="icon-button" aria-label={t('上一步', 'Previous')} disabled={tour === 0} onClick={() => changeTour(tour - 1)}><ArrowLeft size={17}/></button>
            <button type="button" className="icon-button" aria-label={t('下一步', 'Next')} disabled={tour === interview.length - 1} onClick={() => changeTour(tour + 1)}><ArrowRight size={17}/></button>
            <button type="button" className="icon-button" aria-label={t('重置导览', 'Reset tour')} onClick={() => changeTour(0)}><RotateCcw size={16}/></button>
            <button type="button" className="icon-button" aria-label={t('退出导览', 'Exit tour')} onClick={() => setTour(null)}><X size={17}/></button>
          </div>
        </section>}
        <div className="page stack" key={route}><Suspense fallback={<p role="status" className="muted">{t('正在载入工作区…', 'Loading workspace…')}</p>}>{content[route]()}</Suspense></div>
        <footer><span><Database size={13}/>{t('静态实验数据与离线回放', 'Static evidence and offline playback')}</span>
          <a href={repo + '/blob/v1.0.0/docs/limitations.md'} target="_blank" rel="noreferrer"><CircleHelp size={14}/>{t('评测局限', 'Evaluation limits')}</a></footer>
      </main>
    </div>
  </div>
}

createRoot(document.getElementById('root')!).render(<StrictMode><App/></StrictMode>)
