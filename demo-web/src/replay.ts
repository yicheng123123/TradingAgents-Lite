import { useEffect, useReducer } from 'react'
import { replayFor, type CaseKey, type Replay } from './data'

// A future event source can populate the same Replay envelope. The player owns only presentation state.
export type ReplaySource = (scenario: CaseKey) => Replay
type State = { scenario: CaseKey; step: number; playing: boolean; selected: number; inspecting: boolean }
type Action = { type: 'case'; scenario: CaseKey } | { type: 'inspect'; index: number }
  | { type: 'run' | 'tick' | 'forward'; length: number } | { type: 'pause' | 'reset' }
const empty = (scenario: CaseKey): State => ({ scenario, step: 0, playing: false, selected: 0, inspecting: false })
export function replayReducer(state: State, action: Action): State {
  switch (action.type) {
    case 'case': return action.scenario === state.scenario ? state : empty(action.scenario)
    case 'reset': return empty(state.scenario)
    case 'pause': return { ...state, playing: false }
    case 'inspect': return { ...state, selected: action.index, inspecting: true }
    case 'run': return { ...(state.step === action.length ? empty(state.scenario) : state), playing: true }
    case 'tick':
    case 'forward': {
      if ((action.type === 'tick' && !state.playing) || state.step >= action.length) return state
      const step = state.step + 1
      const inspecting = action.type === 'tick' && state.inspecting
      return { ...state, step, inspecting, selected: inspecting ? state.selected : state.step,
        playing: action.type === 'tick' && step < action.length }
    }
  }
}
export function useReplay(source: ReplaySource = replayFor) {
  const [state, dispatch] = useReducer(replayReducer, 'basic', empty)
  const replay = source(state.scenario)
  const length = replay.events.length
  useEffect(() => {
    if (!state.playing) return
    // Technical playback only. The public case report is available instantly.
    const timer = window.setTimeout(() => dispatch({ type: 'tick', length }), 360)
    return () => window.clearTimeout(timer)
  }, [state.playing, state.step, length])
  return { ...state, replay, selectCase: (scenario: CaseKey) => dispatch({ type: 'case', scenario }),
    setSelected: (index: number) => dispatch({ type: 'inspect', index }),
    run: () => dispatch({ type: 'run', length }), pause: () => dispatch({ type: 'pause' }),
    forward: () => dispatch({ type: 'forward', length }), reset: () => dispatch({ type: 'reset' }) }
}
export type Player = ReturnType<typeof useReplay>
