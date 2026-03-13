import React from 'react'
import ReactDOM from 'react-dom/client'
import { SplitLayout } from '@/components/layout/split-layout'
import { ThemeProvider } from '@/lib/theme.jsx'
import '@/index.css'

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <ThemeProvider>
      <SplitLayout />
    </ThemeProvider>
  </React.StrictMode>,
) 