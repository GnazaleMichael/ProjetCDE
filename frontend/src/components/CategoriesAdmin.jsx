import { useEffect, useState } from 'react'
import { API_URL, apiFetch } from '../api'
import { carteCouleurs, couleurDe } from '../couleurs'

export default function CategoriesAdmin({ token }) {
  const [categories, setCategories] = useState([])
  const [erreur, setErreur] = useState(null)
  const [nouvelleCategorie, setNouvelleCategorie] = useState({ nom: '', description: '' })
  const couleurs = carteCouleurs(categories.map((c) => c.nom))
  const nbActives = categories.filter((c) => c.active).length

  const charger = async () => {
    setErreur(null)
    const reponse = await apiFetch(`${API_URL}/categories/toutes`, {
      headers: { Authorization: `Bearer ${token}` },
    })
    if (reponse.ok) setCategories(await reponse.json())
    else setErreur('Impossible de charger les catégories')
  }

  useEffect(() => {
    charger()
  }, [])

  const handleCreation = async (e) => {
    e.preventDefault()
    setErreur(null)
    const reponse = await apiFetch(`${API_URL}/categories`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(nouvelleCategorie),
    })
    if (reponse.ok) {
      setNouvelleCategorie({ nom: '', description: '' })
      charger()
    } else {
      const detail = await reponse.json()
      setErreur(detail.detail || 'Échec de la création')
    }
  }

  const modifier = async (categorie) => {
    const nouveauNom = window.prompt('Nom de la catégorie :', categorie.nom)
    if (!nouveauNom) return
    const nouvelleDescription = window.prompt('Description :', categorie.description || '')

    const reponse = await apiFetch(`${API_URL}/categories/${categorie.id_categorie}`, {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ nom: nouveauNom, description: nouvelleDescription }),
    })
    if (reponse.ok) charger()
    else setErreur('Échec de la modification')
  }

  const toggleStatut = async (categorie) => {
    setErreur(null)
    const reponse = await apiFetch(`${API_URL}/categories/${categorie.id_categorie}/statut`, {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ active: !categorie.active }),
    })
    if (reponse.ok) charger()
    else setErreur('Échec du changement de statut')
  }

  return (
    <>
      <p className="sous-titre">{nbActives} active(s) sur {categories.length}</p>

      {erreur && <div className="alerte alerte-erreur">{erreur}</div>}

      <div className="deux-colonnes">
        <form className="carte" onSubmit={handleCreation}>
          <h2>Nouvelle catégorie</h2>
          <div className="champ">
            <label>Nom</label>
            <input
              type="text"
              value={nouvelleCategorie.nom}
              onChange={(e) => setNouvelleCategorie({ ...nouvelleCategorie, nom: e.target.value })}
              placeholder="Ex. : Bon de commande"
              required
            />
          </div>
          <div className="champ">
            <label>Description</label>
            <input
              type="text"
              value={nouvelleCategorie.description}
              onChange={(e) => setNouvelleCategorie({ ...nouvelleCategorie, description: e.target.value })}
              placeholder="Brève description de la catégorie…"
            />
          </div>
          <button type="submit" className="btn btn-large">+ Créer</button>
          <p className="note-aide">
            Les catégories actives sont proposées au moteur IA à chaque classification.
            Désactiver une catégorie la retire immédiatement des choix, sans la supprimer.
          </p>
        </form>

        <div className="carte carte-liste">
          <table className="donnees">
            <thead>
              <tr>
                <th>Nom</th>
                <th>Description</th>
                <th className="num">Docs</th>
                <th>Statut</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {categories.map((cat) => (
                <tr key={cat.id_categorie} className={cat.active ? '' : 'estompe'}>
                  <td>
                    <span className="badge" style={{ '--c': couleurDe(couleurs, cat.nom) }}>{cat.nom}</span>
                  </td>
                  <td style={{ color: 'var(--encre-2)' }}>{cat.description}</td>
                  <td className="num">{cat.nb_documents}</td>
                  <td>
                    <span className={cat.active ? 'statut-ok' : 'statut-off'}>
                      {cat.active ? 'Active' : 'Désactivée'}
                    </span>
                  </td>
                  <td>
                    <div className="doc-icones">
                      <button type="button" className="btn-icone" title="Modifier" onClick={() => modifier(cat)}>✎</button>
                      <button
                        type="button"
                        className={`btn btn-sm ${cat.active ? 'btn-danger' : 'btn-ok'}`}
                        onClick={() => toggleStatut(cat)}
                      >
                        {cat.active ? 'Désactiver' : 'Activer'}
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </>
  )
}
