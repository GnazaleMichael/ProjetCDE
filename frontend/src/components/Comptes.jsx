import { useEffect, useState } from 'react'
import { API_URL, apiFetch } from '../api'

const COMPTE_VIDE = { nom: '', prenom: '', mail: '', telephone: '', mot_de_passe: '', role: 'EMPLOYE' }

export default function Comptes({ token }) {
  const [comptes, setComptes] = useState([])
  const [erreur, setErreur] = useState(null)
  const [nouveauCompte, setNouveauCompte] = useState(COMPTE_VIDE)

  const charger = async () => {
    setErreur(null)
    const reponse = await apiFetch(`${API_URL}/comptes`, {
      headers: { Authorization: `Bearer ${token}` },
    })
    if (reponse.ok) setComptes(await reponse.json())
    else setErreur('Impossible de charger les comptes')
  }

  useEffect(() => {
    charger()
  }, [])

  const maj = (champ) => (e) => setNouveauCompte({ ...nouveauCompte, [champ]: e.target.value })

  const handleCreation = async (e) => {
    e.preventDefault()
    setErreur(null)
    const reponse = await apiFetch(`${API_URL}/comptes`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(nouveauCompte),
    })
    if (reponse.ok) {
      setNouveauCompte(COMPTE_VIDE)
      charger()
    } else {
      const detail = await reponse.json()
      setErreur(detail.detail || 'Échec de la création')
    }
  }

  const toggleStatut = async (compte) => {
    setErreur(null)
    const reponse = await apiFetch(`${API_URL}/comptes/${compte.id_compte}/statut`, {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ statut: !compte.statut }),
    })
    if (reponse.ok) charger()
    else {
      const detail = await reponse.json()
      setErreur(detail.detail || 'Échec du changement de statut')
    }
  }

  return (
    <>
      <p className="sous-titre">{comptes.length} compte(s) enregistré(s)</p>

      {erreur && <div className="alerte alerte-erreur">{erreur}</div>}

      <div className="deux-colonnes">
        <form className="carte" onSubmit={handleCreation}>
          <h2>Nouveau compte</h2>
          <div className="grille-2">
            <div className="champ">
              <label>Prénom</label>
              <input type="text" value={nouveauCompte.prenom} onChange={maj('prenom')} placeholder="Sophie" required />
            </div>
            <div className="champ">
              <label>Nom</label>
              <input type="text" value={nouveauCompte.nom} onChange={maj('nom')} placeholder="Martin" required />
            </div>
          </div>
          <div className="champ">
            <label>Email</label>
            <input type="email" value={nouveauCompte.mail} onChange={maj('mail')} placeholder="prenom.nom@entreprise.fr" required />
          </div>
          <div className="champ">
            <label>Téléphone</label>
            <input type="text" value={nouveauCompte.telephone} onChange={maj('telephone')} placeholder="06 00 00 00 00" />
          </div>
          <div className="champ">
            <label>Mot de passe</label>
            <input type="password" value={nouveauCompte.mot_de_passe} onChange={maj('mot_de_passe')} required />
          </div>
          <div className="champ">
            <label>Rôle</label>
            <select value={nouveauCompte.role} onChange={maj('role')}>
              <option value="EMPLOYE">Employé</option>
              <option value="ADMINISTRATEUR">Administrateur</option>
            </select>
          </div>
          <button type="submit" className="btn btn-large">+ Créer le compte</button>
        </form>

        <div className="carte carte-liste">
          <table className="donnees">
            <thead>
              <tr>
                <th>Nom</th>
                <th>Email</th>
                <th>Rôle</th>
                <th>Statut</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {comptes.map((compte) => (
                <tr key={compte.id_compte} className={compte.statut ? '' : 'estompe'}>
                  <td>
                    <strong>{compte.prenom} {compte.nom}</strong>
                    {compte.telephone && <div className="mono-petit">{compte.telephone}</div>}
                  </td>
                  <td className="mono-petit">{compte.mail}</td>
                  <td>
                    <span className={compte.role === 'ADMINISTRATEUR' ? 'role-admin' : ''}>
                      {compte.role === 'ADMINISTRATEUR' ? 'Administrateur' : 'Employé'}
                    </span>
                  </td>
                  <td>
                    <span className={compte.statut ? 'statut-ok' : 'statut-off'}>
                      {compte.statut ? 'Actif' : 'Désactivé'}
                    </span>
                  </td>
                  <td>
                    <button
                      type="button"
                      className={`btn btn-sm ${compte.statut ? 'btn-danger' : 'btn-ok'}`}
                      onClick={() => toggleStatut(compte)}
                    >
                      {compte.statut ? 'Désactiver' : 'Réactiver'}
                    </button>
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
