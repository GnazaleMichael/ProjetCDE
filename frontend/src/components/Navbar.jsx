import { Link } from 'react-router-dom'
import Icon from './Icon'
import Logo from './Logo'

function initiales(nom) {
  return (
    (nom || '')
      .split(' ')
      .map((m) => m[0])
      .filter(Boolean)
      .slice(0, 2)
      .join('')
      .toUpperCase() || '•'
  )
}

export default function Navbar({
  variant = 'public',
  onglet,
  setOnglet,
  role,
  nomComplet,
  theme,
  onToggleTheme,
  onDeconnexion,
}) {
  const estAdmin = role === 'ADMINISTRATEUR'
  const estSuperAdmin = role === 'SUPERADMIN'

  const sectionsApp = estSuperAdmin
    ? [{ id: 'entreprises', label: 'Entreprises' }]
    : [
        { id: 'depot', label: 'Déposer' },
        { id: 'historique', label: 'Historique' },
        ...(estAdmin
          ? [
              { id: 'comptes', label: 'Comptes' },
              { id: 'categories', label: 'Catégories' },
              { id: 'supervision', label: 'Supervision' },
              { id: 'employes', label: 'Employés' },
            ]
          : []),
      ]

  return (
    <header className="navbar">
      <div className="navbar-inner">
        <Link to={variant === 'app' ? '/app' : '/'} className="marque">
          <Logo variant="compact" className="logo-navbar" />
        </Link>

        {variant === 'public' ? (
          <>
            <nav className="navbar-liens">
              <a href="#fonctionnalites">Fonctionnalités</a>
              <a href="#fonctionnement">Fonctionnement</a>
              <a href="#securite">Sécurité</a>
              <a href="#demande">Demander un accès</a>
            </nav>
            <div className="navbar-actions">
              <Link to="/connexion" className="btn btn-sm">Se connecter</Link>
            </div>
          </>
        ) : (
          <>
            <nav className="navbar-liens">
              {sectionsApp.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  className={`navlien ${onglet === s.id ? 'actif' : ''}`}
                  onClick={() => setOnglet(s.id)}
                >
                  {s.label}
                </button>
              ))}
            </nav>
            <div className="navbar-actions">
              <button
                type="button"
                className="btn-icone"
                title={`Thème ${theme === 'sombre' ? 'clair' : 'sombre'}`}
                onClick={onToggleTheme}
              >
                <Icon name="theme" size={18} />
              </button>
              <div className="user-chip">
                <span className="avatar">{initiales(nomComplet)}</span>
                <span className="user-meta">
                  <span className="user-nom">{nomComplet || 'Utilisateur'}</span>
                  <span className="user-role">
                    {estSuperAdmin ? 'Super-admin' : estAdmin ? 'Administrateur' : 'Employé'}
                  </span>
                </span>
              </div>
              <button type="button" className="btn btn-ghost btn-sm" onClick={onDeconnexion}>
                Déconnexion
              </button>
            </div>
          </>
        )}
      </div>
    </header>
  )
}
