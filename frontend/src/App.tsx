import { Navigate, Route, Routes } from 'react-router-dom'
import { SiteNavigation } from './components/SiteNavigation'
import { HomePage } from './pages/HomePage'
import { LoginPage } from './pages/LoginPage'
import { RegisterPage } from './pages/RegisterPage'
import { CatalogPage } from './pages/CatalogPage'
import { NewResourcePage } from './pages/NewResourcePage'
import './styles/catalog.css'

function App() {
  return (
    <div className="app-layout">
      <SiteNavigation />
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/catalog" element={<CatalogPage />} />
        <Route path="/resources/new" element={<NewResourcePage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </div>
  )
}

export default App
