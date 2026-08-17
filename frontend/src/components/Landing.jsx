import { useEffect } from 'react'
import { Link } from 'react-router-dom'
import Navbar from './Navbar'
import Footer from './Footer'
import Icon from './Icon'
import DemandeAcces from './DemandeAcces'

const FONCTIONS = [
  { ico: 'ia', titre: 'Classification par IA', desc: "Catégorie, score de confiance et résumé générés automatiquement pour chaque document." },
  { ico: 'bouclier', titre: 'Confidentialité totale', desc: "Le moteur d'IA s'exécute en local : aucune donnée sensible ne quitte votre infrastructure." },
  { ico: 'immeuble', titre: 'Multi-entreprise', desc: "Chaque entreprise cliente évolue dans un espace strictement cloisonné." },
  { ico: 'calques', titre: 'Historique et correction', desc: "Recherchez, corrigez, retrouvez : tout l'historique des classifications est conservé." },
  { ico: 'graphique', titre: 'Supervision et métriques', desc: "Précision, rappel et score F1 pour piloter la qualité du modèle dans le temps." },
  { ico: 'telecharger', titre: 'Exports et archives', desc: "Rapports CSV et PDF, archive ZIP : vos données restent toujours récupérables." },
]

const ETAPES = [
  { ico: 'deposer', n: '01', titre: 'Déposez', desc: "Glissez jusqu'à 20 fichiers : PDF, Word, Excel, texte ou images scannées." },
  { ico: 'scanner', n: '02', titre: 'Extraction', desc: "Le texte est extrait puis nettoyé, OCR compris pour les documents scannés." },
  { ico: 'ia', n: '03', titre: 'Classification', desc: "L'IA attribue une catégorie, un score de confiance et un résumé clair." },
  { ico: 'graphique', n: '04', titre: 'Supervisez', desc: "Corrigez si besoin ; les métriques mesurent la fiabilité au fil du temps." },
]

const SECURITE = [
  { titre: 'Authentification à deux facteurs', desc: 'Un code à usage unique envoyé par e-mail à chaque connexion.' },
  { titre: 'Mots de passe jamais en clair', desc: "Stockage haché ; personne, pas même l'administrateur, ne connaît un mot de passe." },
  { titre: 'Cloisonnement par entreprise', desc: 'Les données de chaque client sont isolées et inaccessibles aux autres.' },
  { titre: 'IA souveraine', desc: 'Le modèle tourne sur votre infrastructure : vos documents ne partent jamais ailleurs.' },
]

export default function Landing() {
  useEffect(() => {
    const cibles = document.querySelectorAll('.reveal')
    const io = new IntersectionObserver(
      (entrees) => {
        entrees.forEach((e) => {
          if (e.isIntersecting) {
            e.target.classList.add('visible')
            io.unobserve(e.target)
          }
        })
      },
      { threshold: 0.12 },
    )
    cibles.forEach((el) => io.observe(el))
    return () => io.disconnect()
  }, [])

  return (
    <div className="site">
      <Navbar variant="public" />

      {/* Hero */}
      <section className="hero">
        <div className="hero-txt">
          <span className="hero-tag">Classification documentaire par IA</span>
          <h1>Vos documents,<br /><span className="accent">classés tout seuls.</span></h1>
          <p className="hero-sous">
            Déposez vos fichiers : l'intelligence artificielle les catégorise, les résume et évalue
            sa confiance. Vos données restent strictement confidentielles.
          </p>
          <div className="hero-cta">
            <Link to="/connexion" className="btn btn-grand">Se connecter <Icon name="fleche" size={18} /></Link>
            <a href="#fonctionnement" className="btn btn-clair btn-grand">Comment ça marche</a>
          </div>
          <div className="hero-stats">
            <div><strong>≤ 10 s</strong><span>par document</span></div>
            <div><strong>F1 ≥ 0.80</strong><span>objectif qualité</span></div>
            <div><strong>100 %</strong><span>local et confidentiel</span></div>
          </div>
        </div>

        <div className="hero-visuel" aria-hidden="true">
          <div className="apercu">
            <div className="apercu-tete">
              <span className="apercu-nom">facture_2026_0142.pdf</span>
              <span className="pill pill-actif">Classé</span>
            </div>
            <div className="apercu-ligne">
              <span className="badge" style={{ '--c': 'var(--cat-1)' }}>Facture</span>
              <span className="apercu-score">confiance 94 %</span>
            </div>
            <div className="apercu-barre"><div className="apercu-barre-in" style={{ width: '94%' }} /></div>
            <p className="apercu-resume">
              Facture fournisseur émise le 12/03/2026 pour un montant de 4 820 € HT, échéance à 30 jours…
            </p>
            <div className="apercu-tags">
              <span className="badge" style={{ '--c': 'var(--cat-2)' }}>Contrat</span>
              <span className="badge" style={{ '--c': 'var(--cat-3)' }}>Rapport</span>
              <span className="badge" style={{ '--c': 'var(--cat-5)' }}>Courrier</span>
            </div>
          </div>
        </div>
      </section>

      {/* Fonctionnalités */}
      <section id="fonctionnalites" className="section">
        <div className="section-tete reveal">
          <span className="section-sur">Fonctionnalités</span>
          <h2>Tout pour classer, à grande échelle</h2>
          <p>Une plateforme complète, du dépôt à la supervision, pensée pour les documents d'entreprise.</p>
        </div>
        <div className="fonctions">
          {FONCTIONS.map((f) => (
            <article className="fonction-carte reveal" key={f.titre}>
              <span className="fonction-ico"><Icon name={f.ico} /></span>
              <h3>{f.titre}</h3>
              <p>{f.desc}</p>
            </article>
          ))}
        </div>
      </section>

      {/* Fonctionnement */}
      <section id="fonctionnement" className="section section-alt">
        <div className="section-tete reveal">
          <span className="section-sur">Fonctionnement</span>
          <h2>Quatre étapes, zéro classement manuel</h2>
        </div>
        <div className="etapes">
          {ETAPES.map((e) => (
            <div className="etape reveal" key={e.n}>
              <span className="etape-ico"><Icon name={e.ico} /></span>
              <span className="etape-num">{e.n}</span>
              <h3>{e.titre}</h3>
              <p>{e.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Sécurité */}
      <section id="securite" className="section">
        <div className="securite-grille">
          <div className="securite-txt reveal">
            <span className="section-sur">Sécurité et confidentialité</span>
            <h2>Vos documents ne sortent jamais de chez vous</h2>
            <p>
              La confidentialité est le critère central du projet : IA locale, accès protégés, et
              chaque entreprise reste dans son propre périmètre.
            </p>
            <Link to="/connexion" className="btn btn-grand">Accéder à la plateforme <Icon name="fleche" size={18} /></Link>
          </div>
          <div className="securite-liste">
            {SECURITE.map((s) => (
              <div className="securite-item reveal" key={s.titre}>
                <span className="securite-check"><Icon name="check" size={15} /></span>
                <div>
                  <strong>{s.titre}</strong>
                  <p>{s.desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Demande d'accès */}
      <DemandeAcces />

      <Footer />
    </div>
  )
}
