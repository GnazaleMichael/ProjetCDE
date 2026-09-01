import { useState } from 'react'
import Navbar from './Navbar'
import Footer from './Footer'
import Depot from './Depot'
import Historique from './Historique'
import Comptes from './Comptes'
import CategoriesAdmin from './CategoriesAdmin'
import Supervision from './Supervision'
import StatsEmployes from './StatsEmployes'
import Entreprises from './Entreprises'

const TITRES = {
  depot: 'Déposer des documents',
  historique: 'Historique',
  comptes: 'Gestion des comptes',
  categories: 'Catégories',
  supervision: 'Supervision',
  employes: 'Travail par employé',
  entreprises: 'Gestion des entreprises',
}

export default function AppShell({ token, role, nomComplet, theme, onToggleTheme, onDeconnexion }) {
  const estAdmin = role === 'ADMINISTRATEUR'
  const estSuperAdmin = role === 'SUPERADMIN'
  const [onglet, setOnglet] = useState(estSuperAdmin ? 'entreprises' : 'depot')

  return (
    <div className="app-shell">
      <Navbar
        variant="app"
        onglet={onglet}
        setOnglet={setOnglet}
        role={role}
        nomComplet={nomComplet}
        theme={theme}
        onToggleTheme={onToggleTheme}
        onDeconnexion={onDeconnexion}
      />

      <main className="app-contenu">
        <div className="contenu-entete">
          <h1>{TITRES[onglet]}</h1>
        </div>

        {onglet === 'entreprises' && estSuperAdmin && <Entreprises token={token} />}
        {onglet === 'depot' && !estSuperAdmin && <Depot token={token} />}
        {onglet === 'historique' && !estSuperAdmin && <Historique token={token} />}
        {onglet === 'comptes' && estAdmin && <Comptes token={token} />}
        {onglet === 'categories' && estAdmin && <CategoriesAdmin token={token} />}
        {onglet === 'supervision' && estAdmin && <Supervision token={token} />}
        {onglet === 'employes' && estAdmin && <StatsEmployes token={token} />}
      </main>

      <Footer />
    </div>
  )
}
