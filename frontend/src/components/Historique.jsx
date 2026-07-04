import { useEffect, useState } from 'react'
import { API_URL, apiFetch } from '../api'
import { carteCouleurs, couleurDe } from '../couleurs'
import Apercu from './Apercu'

function classeScore(score) {
  if (score >= 0.85) return 'pill-actif'
  if (score >= 0.6) return 'pill-attente'
  return 'pill-danger'
}

function Resume({ texte }) {
  const [deplie, setDeplie] = useState(false)
  if (!texte) return null
  if (texte.length <= 100) return <p className="doc-resume">{texte}</p>
  return (
    <p className="doc-resume">
      {deplie ? texte : `${texte.slice(0, 100)}… `}
      <button type="button" onClick={() => setDeplie(!deplie)}>
        {deplie ? ' voir moins' : 'voir plus'}
      </button>
    </p>
  )
}

export default function Historique({ token }) {
  const [documents, setDocuments] = useState([])
  const [categories, setCategories] = useState([])
  const [recherche, setRecherche] = useState('')
  const [filtre, setFiltre] = useState('')  // '' = toutes les catégories
  const [apercu, setApercu] = useState(null)
  const [erreur, setErreur] = useState(null)
  const couleurs = carteCouleurs(categories)

  const charger = async (motRecherche = recherche, categorie = filtre) => {
    setErreur(null)
    try {
      const url = new URL(`${API_URL}/documents`)
      if (motRecherche) url.searchParams.set('recherche', motRecherche)
      if (categorie) url.searchParams.set('categorie', categorie)

      const reponse = await apiFetch(url, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (!reponse.ok) throw new Error("Impossible de charger l'historique")
      setDocuments(await reponse.json())
    } catch (err) {
      setErreur(err.message)
    }
  }

  const chargerCategories = async () => {
    const reponse = await apiFetch(`${API_URL}/categories`, {
      headers: { Authorization: `Bearer ${token}` },
    })
    if (reponse.ok) setCategories(await reponse.json())
  }

  useEffect(() => {
    charger('', '')
    chargerCategories()
  }, [])

  // Tant que des documents attendent leur classification (file d'attente),
  // on recharge la liste régulièrement pour voir les résultats arriver
  useEffect(() => {
    if (!documents.some((d) => d.categorie === null)) return
    const minuterie = setTimeout(() => charger(), 8000)
    return () => clearTimeout(minuterie)
  }, [documents])

  const handleRecherche = (e) => {
    e.preventDefault()
    charger()
  }

  const changerFiltre = (categorie) => {
    setFiltre(categorie)
    charger(recherche, categorie)
  }

  const corriger = async (idDoc, nouvelleCategorie) => {
    if (!nouvelleCategorie) return
    const reponse = await apiFetch(`${API_URL}/documents/${idDoc}/corriger`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ nouvelle_categorie: nouvelleCategorie }),
    })
    if (reponse.ok) charger(recherche)
    else setErreur('Échec de la correction')
  }

  const renommer = async (idDoc, nomActuel) => {
    const nouveauNom = window.prompt('Nouveau nom du fichier :', nomActuel)
    if (!nouveauNom || nouveauNom === nomActuel) return
    const reponse = await apiFetch(`${API_URL}/documents/${idDoc}`, {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ nom_fichier: nouveauNom }),
    })
    if (reponse.ok) charger(recherche)
    else setErreur('Échec du renommage')
  }

  const supprimer = async (idDoc) => {
    if (!window.confirm('Supprimer ce document définitivement ?')) return
    const reponse = await apiFetch(`${API_URL}/documents/${idDoc}`, {
      method: 'DELETE',
      headers: { Authorization: `Bearer ${token}` },
    })
    if (reponse.ok) charger(recherche)
    else setErreur('Échec de la suppression')
  }

  return (
    <>
      <p className="sous-titre">{documents.length} document(s){filtre ? ` — ${filtre}` : ' au total'}</p>

      <div className="filtres">
        <button
          type="button"
          className={`filtre ${filtre === '' ? 'actif' : ''}`}
          onClick={() => changerFiltre('')}
        >
          Toutes
        </button>
        {categories.map((cat) => (
          <button
            key={cat}
            type="button"
            className={`filtre ${filtre === cat ? 'actif' : ''}`}
            style={{ '--c': couleurDe(couleurs, cat) }}
            onClick={() => changerFiltre(cat)}
          >
            <span className="point" />
            {cat}
          </button>
        ))}
      </div>

      <form onSubmit={handleRecherche} className="barre-recherche">
        <input
          type="text"
          placeholder="Rechercher par nom de fichier ou contenu…"
          value={recherche}
          onChange={(e) => setRecherche(e.target.value)}
        />
        <button type="submit" className="btn btn-ghost">Rechercher</button>
      </form>

      {erreur && <div className="alerte alerte-erreur">{erreur}</div>}

      <div className="carte carte-liste">
        <div className="doc-colonnes">
          <span>Fichier</span>
          <span>Date</span>
          <span>Catégorie</span>
          <span>Score</span>
          <span>Statut</span>
          <span></span>
        </div>

        {documents.length === 0 && (
          <p style={{ color: 'var(--encre-3)', padding: '16px 0 4px' }}>Aucun document.</p>
        )}

        {documents.map((doc) => (
          <div className="doc" key={doc.id_doc}>
            <div className="doc-fichier">
              <div className="doc-nom-ligne">
                <span className="nom">{doc.nom_fichier}</span>
                {doc.corrige_manuellement && <span className="pill pill-corrigee">corrigée</span>}
              </div>
              <Resume texte={doc.resume} />
              <select
                className="corriger"
                defaultValue=""
                onChange={(e) => { corriger(doc.id_doc, e.target.value); e.target.value = '' }}
              >
                <option value="" disabled>Corriger la catégorie…</option>
                {categories.map((cat) => (
                  <option key={cat} value={cat}>{cat}</option>
                ))}
              </select>
            </div>

            <span className="date">{new Date(doc.date_depot).toLocaleString('fr-FR')}</span>

            <span>
              {doc.categorie !== null && (
                <span className="badge" style={{ '--c': couleurDe(couleurs, doc.categorie) }}>
                  {doc.categorie}
                </span>
              )}
            </span>

            <span>
              {doc.score !== null && (
                <span className={`pill ${classeScore(doc.score)}`}>{Math.round(doc.score * 100)} %</span>
              )}
            </span>

            <span>
              {doc.categorie === null
                ? <span className="pill pill-attente">⏳ En attente</span>
                : <span className="statut-ok">Classé</span>}
            </span>

            <span className="doc-icones">
              <button type="button" className="btn-icone" title="Prévisualiser" onClick={() => setApercu(doc)}>👁</button>
              <button type="button" className="btn-icone" title="Renommer" onClick={() => renommer(doc.id_doc, doc.nom_fichier)}>✎</button>
              <button type="button" className="btn-icone danger" title="Supprimer" onClick={() => supprimer(doc.id_doc)}>🗑</button>
            </span>
          </div>
        ))}
      </div>

      {apercu && <Apercu doc={apercu} token={token} onClose={() => setApercu(null)} />}
    </>
  )
}
