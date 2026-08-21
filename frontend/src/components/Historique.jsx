import { useEffect, useState } from 'react'
import { API_URL, apiFetch } from '../api'
import { carteCouleurs, couleurDe } from '../couleurs'
import Apercu from './Apercu'
import Dialogue from './Dialogue'
import Icon from './Icon'
import { sauvegarderBlob } from '../telechargement'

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
  const [grouperFormat, setGrouperFormat] = useState(false)
  const [apercu, setApercu] = useState(null)
  const [aRenommer, setARenommer] = useState(null)   // document en cours de renommage
  const [nomEdite, setNomEdite] = useState('')
  const [aSupprimer, setASupprimer] = useState(null) // document en attente de confirmation
  const [erreur, setErreur] = useState(null)
  const couleurs = carteCouleurs(categories)

  const charger = async (motRecherche = recherche, categorie = filtre) => {
    setErreur(null)
    try {
      const url = new URL(`${API_URL}/documents`, window.location.origin)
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

  const ouvrirRenommage = (doc) => {
    setNomEdite(doc.nom_fichier)
    setARenommer(doc)
  }

  const validerRenommage = async () => {
    const nouveauNom = nomEdite.trim()
    if (!nouveauNom || nouveauNom === aRenommer.nom_fichier) {
      setARenommer(null)
      return
    }
    const reponse = await apiFetch(`${API_URL}/documents/${aRenommer.id_doc}`, {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ nom_fichier: nouveauNom }),
    })
    setARenommer(null)
    if (reponse.ok) charger()
    else setErreur('Échec du renommage')
  }

  const validerSuppression = async () => {
    const reponse = await apiFetch(`${API_URL}/documents/${aSupprimer.id_doc}`, {
      method: 'DELETE',
      headers: { Authorization: `Bearer ${token}` },
    })
    setASupprimer(null)
    if (reponse.ok) charger()
    else setErreur('Échec de la suppression')
  }

  const telechargerTout = async () => {
    setErreur(null)
    const url = new URL(`${API_URL}/documents/archive`, window.location.origin)
    if (recherche) url.searchParams.set('recherche', recherche)
    if (filtre) url.searchParams.set('categorie', filtre)

    const reponse = await apiFetch(url, {
      headers: { Authorization: `Bearer ${token}` },
    })
    if (!reponse.ok) {
      setErreur(reponse.status === 404
        ? 'Aucun fichier à télécharger pour cette sélection.'
        : "Échec du téléchargement de l'archive")
      return
    }
    const blob = await reponse.blob()
    await sauvegarderBlob(blob, filtre ? `documents_${filtre}.zip` : 'documents.zip')
  }

  return (
    <>
      <p className="sous-titre">{documents.length} document(s){filtre ? ` de catégories ${filtre}` : ' au total'}</p>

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
        <button
          type="button"
          className="btn btn-ghost"
          onClick={telechargerTout}
          disabled={documents.length === 0}
          title={filtre ? `Télécharger tous les fichiers « ${filtre} »` : 'Télécharger tous les fichiers affichés'}
        >
          <Icon name="telecharger" size={16} /> Tout télécharger
        </button>
        <button
          type="button"
          className={`btn btn-ghost ${grouperFormat ? 'actif' : ''}`}
          onClick={() => setGrouperFormat((v) => !v)}
          disabled={documents.length === 0}
          title="Regrouper les documents par type de fichier"
        >
          <Icon name="grille" size={16} /> {grouperFormat ? 'Grouper : format' : 'Grouper par format'}
        </button>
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

        {(() => {
          const rendreDoc = (doc) => (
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
                  ? <span className="pill pill-attente"><Icon name="horloge" size={13} /> En attente</span>
                  : <span className="statut-ok">Classé</span>}
              </span>

              <span className="doc-icones">
                <button type="button" className="btn-icone" title="Prévisualiser" onClick={() => setApercu(doc)}><Icon name="oeil" size={17} /></button>
                <button type="button" className="btn-icone" title="Renommer" onClick={() => ouvrirRenommage(doc)}><Icon name="crayon" size={17} /></button>
                <button type="button" className="btn-icone danger" title="Supprimer" onClick={() => setASupprimer(doc)}><Icon name="corbeille" size={17} /></button>
              </span>
            </div>
          )

          if (!grouperFormat) return documents.map(rendreDoc)

          // EF-18b : regrouper les documents affichés par type de fichier (format)
          const groupes = documents.reduce((acc, doc) => {
            const fmt = (doc.format || 'autre').toUpperCase()
            ;(acc[fmt] ||= []).push(doc)
            return acc
          }, {})
          return Object.keys(groupes).sort().map((fmt) => (
            <div className="groupe-format" key={fmt}>
              <div className="groupe-format-titre">{fmt} · {groupes[fmt].length} document(s)</div>
              {groupes[fmt].map(rendreDoc)}
            </div>
          ))
        })()}
      </div>

      {apercu && <Apercu doc={apercu} token={token} onClose={() => setApercu(null)} />}

      {aRenommer && (
        <Dialogue
          titre="Renommer le document"
          texteValider="Renommer"
          onFermer={() => setARenommer(null)}
          onValider={validerRenommage}
        >
          <div className="champ">
            <label>Nom du fichier</label>
            <input
              type="text"
              value={nomEdite}
              onChange={(e) => setNomEdite(e.target.value)}
              autoFocus
            />
          </div>
        </Dialogue>
      )}

      {aSupprimer && (
        <Dialogue
          titre="Supprimer le document"
          texteValider="Supprimer définitivement"
          danger
          onFermer={() => setASupprimer(null)}
          onValider={validerSuppression}
        >
          <p>
            Le document <strong className="mono-petit">{aSupprimer.nom_fichier}</strong> et
            tout son historique de classification seront supprimés. Cette action est irréversible.
          </p>
        </Dialogue>
      )}
    </>
  )
}
