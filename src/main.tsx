import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import { useSessionStore } from './features/auth/session.store'

// The Telegram Mini App (/tg) signs in with initData and loads only what it needs.
if (!window.location.pathname.startsWith('/tg')) {
  void useSessionStore.getState().restore()
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
