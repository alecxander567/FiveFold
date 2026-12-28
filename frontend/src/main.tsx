// src/main.tsx

import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App'
import BackendWakeGate from './components/ui/BackendWakeGate'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BackendWakeGate>
      <App />
    </BackendWakeGate>
  </StrictMode>,
)
