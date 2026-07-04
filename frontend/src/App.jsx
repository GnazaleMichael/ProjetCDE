import { useEffect, useState } from 'react'
import { enregistrerSessionExpiree } from './api'
import Login from './components/Login'
import Depot from './components/Depot'
import Historique from './components/Historique'
import Comptes from './components/Comptes'
import CategoriesAdmin from './components/CategoriesAdmin'
import Supervision from './components/Supervision'

const TITRES = {
  depot: 'Déposer des documents',
  historique: 'Historique',
  comptes: 'Gestion des comptes',
  categories: 'Catégories',
  supervision: 'Supervision',
}

function App() {
  const [token, setToken] = useState(() => localStorage.getItem('token') || '')
  const [role, setRole] = useState(() => localStorage.getItem('role') || '')
  const [nomComplet, setNomComplet] = useState(() => localStorage.getItem('nomComplet') || '')
  const [theme, setTheme] = useState(() => localStorage.getItem('theme') || 'sombre')
  const [onglet, setOnglet] = useState('depot')
  const [messageConnexion, setMessageConnexion] = useState(null)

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
    })
    return () => enregistrerSessionExpiree(() => {})
  }, [])

  const handleConnexion = (data) => {
    setToken(data.access_token)
    setRole(data.role)
    setNomComplet(`${data.prenom || ''} ${data.nom || ''}`.trim())
    setMessageConnexion(null)
    setOnglet('depot')
  }

  const handleDeconnexion = () => {
    setToken('')
    setRole('')
    setNomComplet('')
  }

  if (!token) {
    return <Login onConnexion={handleConnexion} messageInitial={messageConnexion} />
  }

  const estAdmin = role === 'ADMINISTRATEUR'
  const initiales = nomComplet
    .split(' ')
    .map((mot) => mot[0])
    .filter(Boolean)
    .slice(0, 2)
    .join('')
    .toUpperCase() || '•'

  const NavItem = ({ id, ico, children }) => (
    <button
      type="button"
      className={`nav-item ${onglet === id ? 'actif' : ''}`}
      onClick={() => setOnglet(id)}
    >
      <span className="ico">{ico}</span>
      {children}
    </button>
  )

  return (
    <div className="app">
      <aside className="lateral">
        <div className="lateral-marque">
          <strong>M&amp;D</strong>
          <span>Metrics &amp; Decisions</span>
          <span>Classification IA</span>
        </div>

        <nav>
          <NavItem id="depot" ico="⤒">Déposer</NavItem>
          <NavItem id="historique" ico="↺">Historique</NavItem>

          {estAdmin && (
            <>
              <div className="nav-section">Administration</div>
              <NavItem id="comptes" ico="◉">Comptes</NavItem>
              <NavItem id="categories" ico="❖">Catégories</NavItem>
              <NavItem id="supervision" ico="▥">Supervision</NavItem>
            </>
          )}
        </nav>

        <div className="lateral-pied">
          <div className="utilisateur">
            <span className="avatar">{initiales}</span>
            <span>
              <span className="nom-user">{nomComplet || 'Utilisateur'}</span>
              <span className="role">{estAdmin ? 'Administrateur' : 'Employé'}</span>
            </span>
          </div>
          <button
            type="button"
            className="btn btn-ghost btn-sm btn-large"
            onClick={() => setTheme(theme === 'sombre' ? 'clair' : 'sombre')}
          >
            ◐ Thème {theme === 'sombre' ? 'clair' : 'sombre'}
          </button>
          <button type="button" className="btn btn-ghost btn-sm btn-large" onClick={handleDeconnexion}>
            ⇤ Déconnexion
          </button>
        </div>
      </aside>

      <main className="contenu">
        <div className="contenu-entete">
          <h1>{TITRES[onglet]}</h1>
        </div>

        {onglet === 'depot' && <Depot token={token} />}
        {onglet === 'historique' && <Historique token={token} />}
        {onglet === 'comptes' && estAdmin && <Comptes token={token} />}
        {onglet === 'categories' && estAdmin && <CategoriesAdmin token={token} />}
        {onglet === 'supervision' && estAdmin && <Supervision token={token} />}
      </main>
    </div>
  )
}

export default App
