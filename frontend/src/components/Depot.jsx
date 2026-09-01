import { useEffect, useRef, useState } from 'react'
import { API_URL, apiFetch } from '../api'
import { carteCouleurs, couleurDe } from '../couleurs'
import Icon from './Icon'

const EXTENSIONS = '.txt,.pdf,.docx,.csv,.xlsx,.png,.jpg,.jpeg'
const MAX_FICHIERS = 20

function tailleLisible(octets) {
  if (octets < 1024) return `${octets} o`
  if (octets < 1024 * 1024) return `${(octets / 1024).toFixed(0)} Ko`
  return `${(octets / (1024 * 1024)).toFixed(1)} Mo`
}

export default function Depot({ token }) {
  const [fichiers, setFichiers] = useState([])
  const [resultats, setResultats] = useState(null)
  const [erreur, setErreur] = useState(null)
  const [enCours, setEnCours] = useState(false)
  const [survol, setSurvol] = useState(false)
  const [modeAuto, setModeAuto] = useState(false)
  const [couleurs, setCouleurs] = useState(new Map())
  const inputRef = useRef(null)

  useEffect(() => {
    apiFetch(`${API_URL}/categories`, { headers: { Authorization: `Bearer ${token}` } })
      .then((r) => (r.ok ? r.json() : []))
      .then((noms) => setCouleurs(carteCouleurs(noms)))
  }, [token])

  const ajouterFichiers = (nouveaux) => {
    setErreur(null)
    setResultats(null)
    setFichiers((actuels) => {
      const parNom = new Map(actuels.map((f) => [f.name, f]))
      for (const f of nouveaux) parNom.set(f.name, f)
      return [...parNom.values()]
    })
  }

  const handleDrop = (e) => {
    e.preventDefault()
    setSurvol(false)
    ajouterFichiers(Array.from(e.dataTransfer.files))
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setErreur(null)
    setResultats(null)

    if (fichiers.length === 0) {
      setErreur('Choisis au moins un fichier.')
      return
    }
    if (fichiers.length > MAX_FICHIERS) {
      setErreur(`Maximum ${MAX_FICHIERS} fichiers par dépôt (${fichiers.length} sélectionnés).`)
      return
    }

    const formData = new FormData()
    for (const f of fichiers) {
      formData.append('fichiers', f)
    }
    formData.append('mode', modeAuto ? 'auto' : 'supervise')

    setEnCours(true)
    try {
      const reponse = await apiFetch(`${API_URL}/documents`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
        body: formData,
      })
      if (!reponse.ok) {
        const detail = await reponse.json()
        throw new Error(detail.detail || 'Erreur inconnue')
      }
      const data = await reponse.json()
      setResultats(data.resultats)
      setFichiers([])
    } catch (err) {
      setErreur(err.message)
    } finally {
      setEnCours(false)
    }
  }

  return (
    <>
      <p className="sous-titre">
        Formats acceptés : PDF, DOCX, TXT, CSV, XLSX, PNG, JPG. Jusqu'à {MAX_FICHIERS} fichiers, 10 Mo chacun
      </p>

      <form className="carte carte-nue" onSubmit={handleSubmit}>
        <div
          className={`zone-depot ${survol ? 'survol' : ''}`}
          onClick={() => inputRef.current.click()}
          onDragOver={(e) => { e.preventDefault(); setSurvol(true) }}
          onDragLeave={() => setSurvol(false)}
          onDrop={handleDrop}
        >
          <div className="glyphe"><Icon name="deposer" size={40} /></div>
          <p className="gros">Glisser-déposer vos fichiers ici</p>
          <p className="petit">ou cliquez pour parcourir</p>
          <input
            ref={inputRef}
            type="file"
            multiple
            accept={EXTENSIONS}
            style={{ display: 'none' }}
            onChange={(e) => { ajouterFichiers(Array.from(e.target.files)); e.target.value = '' }}
          />
        </div>

        {/* Deux choix explicites : le mode supervisé doit se sélectionner, pas se déduire
            d'une case laissée vide — sans quoi on active le mode auto en croyant l'inverse. */}
        <fieldset className="choix-mode">
          <legend>Mode de classification</legend>

          <label className={modeAuto ? '' : 'actif'}>
            <input
              type="radio"
              name="mode-classification"
              checked={!modeAuto}
              onChange={() => setModeAuto(false)}
            />
            <span>
              <strong>Supervisé</strong>
              <em>L'IA choisit parmi vos catégories existantes, et classe en « Autre »
                si aucune ne correspond.</em>
            </span>
          </label>

          <label className={modeAuto ? 'actif' : ''}>
            <input
              type="radio"
              name="mode-classification"
              checked={modeAuto}
              onChange={() => setModeAuto(true)}
            />
            <span>
              <strong>Automatique</strong>
              <em>Si aucune catégorie existante ne correspond, l'IA en crée une nouvelle
                au lieu de classer en « Autre ».</em>
            </span>
          </label>
        </fieldset>

        {fichiers.length > 0 && (
          <>
            <ul className="liste-fichiers">
              {fichiers.map((f) => (
                <li key={f.name}>
                  <span>{f.name}</span>
                  <span>{tailleLisible(f.size)}</span>
                </li>
              ))}
            </ul>
            <div style={{ display: 'flex', gap: 8 }}>
              <button type="submit" className="btn" disabled={enCours}>
                {enCours ? 'Dépôt en cours…' : `Déposer et classifier (${fichiers.length})`}
              </button>
              <button type="button" className="btn btn-ghost" onClick={() => setFichiers([])} disabled={enCours}>
                Vider
              </button>
            </div>
          </>
        )}

        {erreur && <div className="alerte alerte-erreur">{erreur}</div>}
      </form>

      {resultats && (
        <div className="carte">
          <h2>Résultats du dépôt</h2>
          {resultats.map((res, i) => (
            <div className="doc" key={res.id_doc || `${res.nom_fichier}-${i}`}>
              <div className="doc-entete">
                <span className="nom">{res.nom_fichier}</span>
                {res.statut === 'classe' && (
                  <>
                    <span className="badge" style={{ '--c': couleurDe(couleurs, res.categorie) }}>
                      {res.categorie}
                    </span>
                    <span className="confiance">confiance {Math.round(res.score * 100)} %</span>
                  </>
                )}
                {res.statut === 'en_attente' && <span className="pill pill-attente"><Icon name="horloge" size={13} /> En attente</span>}
                {res.statut === 'refuse' && <span className="pill pill-inactif"><Icon name="croix" size={13} /> Refusé</span>}
              </div>
              {res.statut === 'classe' && <p className="doc-resume">{res.resume}</p>}
              {res.statut === 'en_attente' && (
                <p className="doc-resume">{res.detail} Consulte l'historique dans quelques instants.</p>
              )}
              {res.statut === 'refuse' && (
                <div className="alerte alerte-erreur" style={{ margin: 0 }}>{res.detail}</div>
              )}
            </div>
          ))}
        </div>
      )}
    </>
  )
}
