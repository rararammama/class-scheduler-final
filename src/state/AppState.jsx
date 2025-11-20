import React, { createContext, useContext, useState, useEffect } from 'react'
import apiClient from '../utils/apiClient'

const AppState = createContext()
export function useAppState(){ return useContext(AppState) }

export function AppStateProvider({ children }){
  const [theme, setTheme] = useState(localStorage.getItem('theme') || 'light')
  const [token, setToken] = useState(localStorage.getItem('token') || null)
  const [user, setUser] = useState(JSON.parse(localStorage.getItem('user') || 'null'))

  // Apply theme to document
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
  }, [theme])

  useEffect(() => localStorage.setItem('theme', theme), [theme])
  useEffect(() => {
    if(token){ 
      localStorage.setItem('token', token); 
      apiClient.setToken(token) 
    } else { 
      localStorage.removeItem('token'); 
      apiClient.clearToken() 
    }
  }, [token])

  useEffect(() => { 
    if(user) localStorage.setItem('user', JSON.stringify(user)); 
    else localStorage.removeItem('user') 
  }, [user])

  const login = (t, u) => { 
    setToken(t); 
    setUser(u); 
    apiClient.setToken(t) 
  }
  
  const logout = () => { 
    setToken(null); 
    setUser(null); 
    apiClient.clearToken(); 
    window.location.href = '/login' 
  }

  return (
    <AppState.Provider value={{ 
      state: { theme, token, user }, 
      actions: { setTheme, login, logout } 
    }}>
      {children}
    </AppState.Provider>
  )
}