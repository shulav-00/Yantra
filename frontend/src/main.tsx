import {createRoot} from 'react-dom/client'
import {BrowserRouter} from 'react-router-dom'
import {AuthProvider} from './core/auth/AuthProvider'
import {App} from './app/App'
import './shared/theme/global.css'
createRoot(document.getElementById('root')!).render(<BrowserRouter><AuthProvider><App/></AuthProvider></BrowserRouter>)
