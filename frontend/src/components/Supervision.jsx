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

export default function Supervision({ token }) {
  const [metriques, setMetriques] = useState(null)
  const [evaluation, setEvaluation] = useState(null)
  const [erreur, setErreur] = useState(null)

  const charger = async () => {
    setErreur(null)
    const reponse = await apiFetch(`${API_URL}/metriques`, {
      headers: { Authorization: `Bearer ${token}` },
    })
    if (reponse.ok) setMetriques(await reponse.json())
    else setErreur('Impossible de charger les métriques')

    const reponseEval = await apiFetch(`${API_URL}/metriques/evaluation`, {
      headers: { Authorization: `Bearer ${token}` },
    })
    if (reponseEval.ok) setEvaluation(await reponseEval.json())
  }

  useEffect(() => {
    charger()
  }, [])

  const exporter = async (format) => {
    setErreur(null)
    const url = new URL(`${API_URL}/metriques/export`, window.location.origin)
    url.searchParams.set('format', format)
    const reponse = await apiFetch(url, {
      headers: { Authorization: `Bearer ${token}` },
    })
    if (!reponse.ok) {
      setErreur("Échec de l'export")
      return
    }
    const blob = await reponse.blob()
    await sauvegarderBlob(blob, `rapport_metriques.${format}`)
  }

  if (erreur) return <div className="alerte alerte-erreur">{erreur}</div>
  if (!metriques) return <p style={{ color: 'var(--encre-3)' }}>Chargement…</p>

  const repartition = Object.entries(metriques.repartition_par_categorie)
    .sort(([, a], [, b]) => b - a)
  const maxVolume = Math.max(1, ...repartition.map(([, n]) => n))
  const couleurs = carteCouleurs(repartition.map(([nom]) => nom))
  const partCorriges = metriques.volume_total
    ? ((metriques.documents_corriges / metriques.volume_total) * 100).toFixed(1)
    : null

  return (
    <>
      <div className="entete-actions">
        <p className="sous-titre">Évaluation du modèle de classification IA</p>
        <div style={{ display: 'flex', gap: '8px' }}>
          <button type="button" className="btn btn-ghost" onClick={() => exporter('csv')}>
            <Icon name="telecharger" size={16} /> Exporter CSV
          </button>
          <button type="button" className="btn btn-ghost" onClick={() => exporter('pdf')}>
            <Icon name="telecharger" size={16} /> Exporter PDF
          </button>
        </div>
      </div>

      <div className="tuiles">
        <div className="tuile">
          <div className="libelle">Documents traités</div>
          <div className="valeur">{metriques.volume_total}</div>
          <div className="note">depuis le déploiement</div>
        </div>
        <div className="tuile">
          <div className="libelle">Corrigés manuellement</div>
          <div className="valeur">{metriques.documents_corriges}</div>
          <div className="note">{partCorriges !== null ? `${partCorriges} % du total` : 'n/d'}</div>
        </div>
        <div className="tuile">
          <div className="libelle">Taux de précision global</div>
          <div className="valeur">
            {metriques.taux_precision_global !== null
              ? `${(metriques.taux_precision_global * 100).toFixed(1)} %`
              : 'n/d'}
          </div>
          <div className="note">basé sur les corrections</div>
        </div>
      </div>

      <div className="deux-colonnes egales">
        {repartition.length > 0 && (
          <div className="carte">
            <h2 className="titre-mono">Répartition par catégorie</h2>
            <div className="barres">
              {repartition.map(([nom, volume]) => (
                <div className="barre-bloc" key={nom}>
                  <div className="barre-ligne">
                    <span className="badge" style={{ '--c': couleurDe(couleurs, nom) }}>{nom}</span>
                    <span className="val">{volume}</span>
                  </div>
                  <div className="piste">
                    <div
                      className="barre"
                      style={{
                        width: `${(volume / maxVolume) * 100}%`,
                        background: couleurDe(couleurs, nom),
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {evaluation && evaluation.nb_documents_evalues > 0 && (
          <div className="carte carte-liste">
            <h2 className="titre-mono" style={{ padding: '0 4px' }}>Évaluation du modèle</h2>
            <table className="donnees">
              <thead>
                <tr>
                  <th>Catégorie</th>
                  <th className="num">Précision</th>
                  <th className="num">Rappel</th>
                  <th className="num">F1</th>
                  <th className="num">Support</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(evaluation.par_categorie).map(([cat, m]) => (
                  <tr key={cat}>
                    <td>
                      <span className="badge" style={{ '--c': couleurDe(couleurs, cat) }}>{cat}</span>
                    </td>
                    <td className={`num ${classeMetrique(m.precision)}`}>
                      {m.precision !== null ? m.precision.toFixed(2) : 'n/d'}
                    </td>
                    <td className={`num ${classeMetrique(m.rappel)}`}>
                      {m.rappel !== null ? m.rappel.toFixed(2) : 'n/d'}
                    </td>
                    <td className={`num ${classeMetrique(m.f1)}`}>
                      {m.f1 !== null ? m.f1.toFixed(2) : 'n/d'}
                    </td>
                    <td className="num">{m.support}</td>
                  </tr>
                ))}
              </tbody>
            </table>

            <div className={`verdict-bande ${evaluation.objectif_atteint ? 'ok' : 'echec'}`}>
              <span>
                F1 macro : <strong>{evaluation.f1_macro?.toFixed(2)}</strong> (objectif ≥ {evaluation.objectif_f1})
              </span>
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                {evaluation.objectif_atteint
                  ? <><Icon name="check" size={15} /> Objectif atteint</>
                  : <><Icon name="croix" size={15} /> Objectif non atteint</>}
              </span>
            </div>
          </div>
        )}
      </div>
    </>
  )
}
