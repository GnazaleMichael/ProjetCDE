import { Link } from 'react-router-dom'

export default function Footer() {
  return (
    <footer className="footer">
      <div className="footer-inner">
        <div className="footer-marque">
          <span className="marque-logo">M&amp;D</span>
          <p>
            Classification automatique de documents d'entreprise par intelligence artificielle,
            confidentielle et souveraine.
          </p>
        </div>
        <div className="footer-col">
          <h4>Produit</h4>
          <a href="/#fonctionnalites">Fonctionnalités</a>
          <a href="/#fonctionnement">Fonctionnement</a>
          <a href="/#securite">Sécurité</a>
        </div>
        <div className="footer-col">
          <h4>Ressources</h4>
          <a href="/#fonctionnement">Guide de démarrage</a>
          <a href="/#securite">Confidentialité</a>
        </div>
        <div className="footer-col">
          <h4>Accès</h4>
          <a href="/#demande">Demander un accès</a>
          <Link to="/connexion">Se connecter</Link>
        </div>
      </div>
      <div className="footer-bas">
        <span>© {new Date().getFullYear()} Metrics &amp; Decisions. Tous droits réservés.</span>
      </div>
    </footer>
  )
}
