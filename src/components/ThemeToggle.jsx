import React from 'react'
import { useAppState } from '../state/AppState'

export default function ThemeToggle(){
  const { state, actions } = useAppState()

  return (
    <button 
      className="btn"
      onClick={() => actions.setTheme(state.theme === 'light' ? 'dark' : 'light')}
      style={{
        padding: '8px',
        width: '40px',
        height: '40px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center'
      }}
      aria-label={`Switch to ${state.theme === 'light' ? 'dark' : 'light'} theme`}
    >
      {state.theme === 'light' ? '🌙' : '☀️'}
    </button>
  )
}