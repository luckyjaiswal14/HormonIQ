import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
const T = createContext<{ dark: boolean; toggle: () => void }>({ dark: false, toggle: () => {} })
export const useTheme = () => useContext(T)
export function ThemeProvider({ children }: { children: ReactNode }) {
  const [dark, setDark] = useState(() => document.documentElement.classList.contains('dark'))
  useEffect(() => { document.documentElement.classList.toggle('dark', dark); localStorage.setItem('hq-theme', dark ? 'dark' : 'light') }, [dark])
  return <T.Provider value={{ dark, toggle: () => setDark((d) => !d) }}>{children}</T.Provider>
}
