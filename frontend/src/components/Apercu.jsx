import { useEffect, useState } from 'react'
import { API_URL, apiFetch } from '../api'
import Icon from './Icon'
import { sauvegarderBlob } from '../telechargement'

// Ce que le navigateur sait afficher nativement ; pour docx/xlsx,
// on retombe sur le texte extrait par le backend
const MODES = { pdf: 'iframe', png: 'image', jpg: 'image', jpeg: 'image', txt: 'texte', csv: 'texte' }

export default function Apercu({ doc, token, onClose }) {
  const [urlBlob, setUrlBlob] = useState(null)
  const [texte, setTexte] = useState(null)
  const [erreur, setErreur] = useState(null)

  const format = doc.nom_fichier.split('.').pop().toLowerCase()
  const mode = MODES[format] || 'extrait'

  useEffect(() => {
    let urlCree = null

    const charger = async () => {
      if (mode === 'extrait') {
        const reponse = await apiFetch(`${API_URL}/documents/${doc.id_doc}`, {
          headers: { Authorization: `Bearer ${token}` },
        })
        if (reponse.ok) setTexte((await reponse.json()).texte_extrait || '(aucun texte extrait)')
        else setErreur('Impossible de charger le document')
        return
      }

      const reponse = await apiFetch(`${API_URL}/documents/${doc.id_doc}/fichier`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (!reponse.ok) {
        setErreur('Impossible de charger le fichier')
        return
      }
      const blob = await reponse.blob()
      if (mode === 'texte') {
        setTexte(await blob.text())
      } else {
        urlCree = URL.createObjectURL(blob)
        setUrlBlob(urlCree)
      }
    }

    charger()
    // Libère l'URL temporaire à la fermeture (sinon le blob reste en mémoire)
    return () => {
      if (urlCree) URL.revokeObjectURL(urlCree)
    }
  }, [doc.id_doc])

  const telecharger = async () => {
    const reponse = await apiFetch(`${API_URL}/documents/${doc.id_doc}/fichier`, {
      headers: { Authorization: `Bearer ${token}` },
    })
    if (!reponse.ok) {
      setErreur('Échec du téléchargement')
      return
    }
    const blob = await reponse.blob()
    await sauvegarderBlob(blob, doc.nom_fichier)
  }

  const enChargement = !erreur && urlBlob === null && texte === null

  return (
    <div className="modal-fond" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-entete">
          <span className="nom">{doc.nom_fichier}</span>
          <button type="button" className="btn btn-ghost btn-sm" onClick={telecharger}>
            <Icon name="telecharger" size={15} /> Télécharger
          </button>
          <button type="button" className="btn-icone" title="Fermer" onClick={onClose}><Icon name="croix" size={16} /></button>
        </div>

        <div className="modal-corps">
          {erreur && <div className="alerte alerte-erreur" style={{ margin: 16 }}>{erreur}</div>}
          {enChargement && <p style={{ padding: 16, color: 'var(--encre-3)' }}>Chargement…</p>}

          {!erreur && mode === 'iframe' && urlBlob && (
            <iframe src={urlBlob} title={doc.nom_fichier} />
          )}
          {!erreur && mode === 'image' && urlBlob && (
            <img src={urlBlob} alt={doc.nom_fichier} />
          )}
          {!erreur && (mode === 'texte' || mode === 'extrait') && texte !== null && (
            <>
              {mode === 'extrait' && (
                <p style={{ padding: '12px 16px 0', color: 'var(--encre-3)', fontSize: 13 }}>
                  Prévisualisation native indisponible pour .{format}. Texte extrait :
                </p>
              )}
              <pre>{texte}</pre>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
