import { Link } from 'react-router-dom'

const POINTS = [
  'Catégorie, score et résumé en quelques secondes',
  'Données 100 % confidentielles, IA locale',
  'Multi-entreprise, cloisonné et sécurisé',
]

export default function AuthLayout({ children }) {
  return (
    <div className="auth-page">
      <aside className="auth-brand">
        <Link to="/" className="auth-brand-logo">
          <span className="marque-logo">M&amp;D</span>
          <span>Metrics &amp; Decisions</span>
        </Link>

        <div className="auth-brand-corps">
          <h2>La classification documentaire, automatisée par IA.</h2>
          <ul>
            {POINTS.map((p) => (
              <li key={p}>{p}</li>
            ))}
          </ul>
        </div>

        <span className="auth-brand-pied">© {new Date().getFullYear()} Metrics &amp; Decisions</span>
      </aside>

      <main className="auth-form-zone">{children}</main>
    </div>
  )
}
