import { useEffect, useState } from 'react'
import { Routes, Route, Navigate, useNavigate, useSearchParams } from 'react-router-dom'
import { enregistrerSessionExpiree } from './api'
import Landing from './components/Landing'
import Login from './components/Login'
import Activation from './components/Activation'
import AppShell from './components/AppShell'

function ActivationRoute() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const token = params.get('token')
  const mail = params.get('mail')
  if (!token || !mail) return <Navigate to="/" replace />
  return <Activation mail={mail} token={token} onActive={() => navigate('/connexion')} />
}

function App() {
  const [token, setToken] = useState(() => localStorage.getItem('token') || '')
  const [role, setRole] = useState(() => localStorage.getItem('role') || '')
  const [nomComplet, setNomComplet] = useState(() => localStorage.getItem('nomComplet') || '')
  const [theme, setTheme] = useState(() => localStorage.getItem('theme') || 'clair')
  const [messageConnexion, setMessageConnexion] = useState(null)
  const navigate = useNavigate()

  useEffect(() => {
    document.documentElement.dataset.theme = theme
    localStorage.setItem('theme', theme)
  }, [theme])

  useEffect(() => {
    if (token) localStorage.setItem('token', token)
    else localStorage.removeItem('token')
  }, [token])

  useEffect(() => {
    if (role) localStorage.setItem('role', role)
    else localStorage.removeItem('role')
  }, [role])

  useEffect(() => {
    if (nomComplet) localStorage.setItem('nomComplet', nomComplet)
    else localStorage.removeItem('nomComplet')
  }, [nomComplet])

  useEffect(() => {
    enregistrerSessionExpiree(() => {
      setToken('')
      setRole('')
      setMessageConnexion('Ta session a expiré, reconnecte-toi.')
      navigate('/connexion')
    })
    return () => enregistrerSessionExpiree(() => {})
  }, [navigate])

  const handleConnexion = (data) => {
    setToken(data.access_token)
    setRole(data.role)
    setNomComplet(`${data.prenom || ''} ${data.nom || ''}`.trim())
    setMessageConnexion(null)
    navigate('/app')
  }

  const handleDeconnexion = () => {
    setToken('')
    setRole('')
    setNomComplet('')
    navigate('/')
  }

  const basculerTheme = () => setTheme(theme === 'sombre' ? 'clair' : 'sombre')

  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route
        path="/connexion"
        element={
          token ? (
            <Navigate to="/app" replace />
          ) : (
            <Login onConnexion={handleConnexion} messageInitial={messageConnexion} />
          )
        }
      />
      <Route path="/activer" element={<ActivationRoute />} />
      <Route
        path="/app"
        element={
          token ? (
            <AppShell
              token={token}
              role={role}
              nomComplet={nomComplet}
              theme={theme}
              onToggleTheme={basculerTheme}
              onDeconnexion={handleDeconnexion}
            />
          ) : (
            <Navigate to="/connexion" replace />
          )
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default App
