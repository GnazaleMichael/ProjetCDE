import { useEffect, useState } from 'react'
import { API_URL, apiFetch } from '../api'
import { carteCouleurs, couleurDe } from '../couleurs'
import Icon from './Icon'
import { sauvegarderBlob } from '../telechargement'

function classeMetrique(valeur) {
  if (valeur === null) return ''
  if (valeur >= 0.8) return 'metrique-ok'
  if (valeur >= 0.6) return 'metrique-moyen'
  return 'metrique-faible'
}

export default function StatsEmployes({ token }) {
  const [donnees, setDonnees] = useState(null)
  const [erreur, setErreur] = useState(null)
  const [telechargementEnCours, setTelechargementEnCours] = useState(null)

  const charger = async () => {
    setErreur(null)
    const reponse = await apiFetch(`${API_URL}/metriques/par-employe`, {
      headers: { Authorization: `Bearer ${token}` },
    })
    if (reponse.ok) setDonnees(await reponse.json())
    else setErreur('Impossible de charger les statistiques par employé')
  }

  useEffect(() => {
    charger()
  }, [])

  const telechargerDocuments = async (employe) => {
    setErreur(null)
    setTelechargementEnCours(employe.id_compte)
    const url = new URL(`${API_URL}/documents/archive/entreprise`, window.location.origin)
    url.searchParams.set('employe_id', employe.id_compte)
    const reponse = await apiFetch(url, {
      headers: { Authorization: `Bearer ${token}` },
    })
    setTelechargementEnCours(null)
    if (!reponse.ok) {
      setErreur(reponse.status === 404
        ? `${employe.prenom} ${employe.nom} n'a aucun document à télécharger.`
        : "Échec du téléchargement de l'archive")
      return
    }
    const blob = await reponse.blob()
    await sauvegarderBlob(blob, `documents_${employe.prenom}_${employe.nom}.zip`)
  }

  if (erreur) return <div className="alerte alerte-erreur">{erreur}</div>
  if (!donnees) return <p style={{ color: 'var(--encre-3)' }}>Chargement…</p>

  const toutesCategories = new Set()
  donnees.employes.forEach((e) =>
    Object.keys(e.repartition_par_categorie).forEach((c) => toutesCategories.add(c))
  )
  const couleurs = carteCouleurs([...toutesCategories])

  const totalDocuments = donnees.employes.reduce((s, e) => s + e.volume_total, 0)
  const contributeurs = donnees.employes.filter((e) => e.volume_total > 0).length

  return (
    <>
      <div className="entete-actions">
        <p className="sous-titre">
          {contributeurs} employé(s) actif(s) sur {donnees.employes.length}; {totalDocuments} document(s) au total
        </p>
      </div>

      <div className="carte carte-liste">
        <table className="donnees">
          <thead>
            <tr>
              <th>Employé</th>
              <th>Statut</th>
              <th className="num">Documents déposés</th>
              <th className="num">Corrigés</th>
              <th className="num">Précision</th>
              <th>Catégories principales</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {donnees.employes.map((e) => {
              const topCategories = Object.entries(e.repartition_par_categorie)
                .sort(([, a], [, b]) => b - a)
                .slice(0, 3)
              return (
                <tr key={e.id_compte} className={e.statut ? '' : 'estompe'}>
                  <td>
                    <div style={{ fontWeight: 600 }}>{e.prenom} {e.nom}</div>
                    <div style={{ color: 'var(--encre-3)', fontSize: '0.85em' }}>{e.mail}</div>
                  </td>
                  <td>
                    <span className={e.statut ? 'statut-ok' : 'statut-off'}>
                      {e.statut ? 'Actif' : 'Désactivé'}
                    </span>
                  </td>
                  <td className="num">{e.volume_total}</td>
                  <td className="num">{e.documents_corriges}</td>
                  <td className={`num ${classeMetrique(e.taux_precision)}`}>
                    {e.taux_precision !== null ? `${(e.taux_precision * 100).toFixed(1)} %` : 'n/d'}
                  </td>
                  <td>
                    {topCategories.length > 0 ? (
                      <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
                        {topCategories.map(([nom, volume]) => (
                          <span key={nom} className="badge" style={{ '--c': couleurDe(couleurs, nom) }}>
                            {nom} ({volume})
                          </span>
                        ))}
                      </div>
                    ) : (
                      <span style={{ color: 'var(--encre-3)' }}>—</span>
                    )}
                  </td>
                  <td>
                    <button
                      type="button"
                      className="btn-icone"
                      title="Télécharger les documents de cet employé"
                      disabled={!e.volume_total || telechargementEnCours === e.id_compte}
                      onClick={() => telechargerDocuments(e)}
                    >
                      <Icon name="telecharger" size={16} />
                    </button>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </>
  )
}
