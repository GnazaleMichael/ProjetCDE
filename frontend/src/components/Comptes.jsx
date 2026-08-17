import { useEffect, useState } from 'react'
import { API_URL, apiFetch } from '../api'
import Icon from './Icon'
import Dialogue from './Dialogue'

const COMPTE_VIDE = { nom: '', prenom: '', mail: '', telephone: '', role: 'EMPLOYE' }

export default function Comptes({ token }) {
  const [comptes, setComptes] = useState([])
  const [erreur, setErreur] = useState(null)
  const [nouveauCompte, setNouveauCompte] = useState(COMPTE_VIDE)
  const [enEdition, setEnEdition] = useState(null)
  const [brouillon, setBrouillon] = useState({ prenom: '', nom: '', mail: '', telephone: '' })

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

  const ouvrirEdition = (compte) => {
    setBrouillon({
      prenom: compte.prenom,
      nom: compte.nom,
      mail: compte.mail,
      telephone: compte.telephone || '',
    })
    setEnEdition(compte)
  }

  const majBrouillon = (champ) => (e) => setBrouillon({ ...brouillon, [champ]: e.target.value })

  const validerEdition = async () => {
    setErreur(null)
    const reponse = await apiFetch(`${API_URL}/comptes/${enEdition.id_compte}`, {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        prenom: brouillon.prenom.trim(),
        nom: brouillon.nom.trim(),
        mail: brouillon.mail.trim(),
        telephone: brouillon.telephone.trim() || null,
      }),
    })
    setEnEdition(null)
    if (reponse.ok) charger()
    else {
      const detail = await reponse.json()
      setErreur(detail.detail || 'Échec de la modification')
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
              <input type="text" value={nouveauCompte.prenom} onChange={maj('prenom')} placeholder="Yann" required />
            </div>
            <div className="champ">
              <label>Nom</label>
              <input type="text" value={nouveauCompte.nom} onChange={maj('nom')} placeholder="Michael" required />
            </div>
          </div>
          <div className="champ">
            <label>Email</label>
            <input type="email" value={nouveauCompte.mail} onChange={maj('mail')} placeholder="employe@metric-decision.com" required />
          </div>
          <div className="champ">
            <label>Téléphone</label>
            <input type="text" value={nouveauCompte.telephone} onChange={maj('telephone')} placeholder="0712712838" />
          </div>
          <div className="champ">
            <label>Rôle</label>
            <select value={nouveauCompte.role} onChange={maj('role')}>
              <option value="EMPLOYE">Employé</option>
              <option value="ADMINISTRATEUR">Administrateur</option>
            </select>
          </div>
          <button type="submit" className="btn btn-large">+ Créer le compte</button>
          <p className="note-aide">
            Aucun mot de passe n'est saisi ici : un lien d'activation est envoyé par e-mail à la
            personne, qui définit elle-même son mot de passe.
          </p>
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
                    {compte.en_attente_activation ? (
                      <span className="pill pill-attente"><Icon name="enveloppe" size={13} /> En attente d'activation</span>
                    ) : (
                      <span className={compte.statut ? 'statut-ok' : 'statut-off'}>
                        {compte.statut ? 'Actif' : 'Désactivé'}
                      </span>
                    )}
                  </td>
                  <td>
                    <div style={{ display: 'flex', gap: 8, alignItems: 'center', justifyContent: 'flex-end' }}>
                      <button type="button" className="btn-icone" title="Modifier" onClick={() => ouvrirEdition(compte)}>
                        <Icon name="crayon" size={16} />
                      </button>
                      <button
                        type="button"
                        className={`btn btn-sm ${compte.statut ? 'btn-danger' : 'btn-ok'}`}
                        onClick={() => toggleStatut(compte)}
                      >
                        {compte.statut ? 'Désactiver' : 'Réactiver'}
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {enEdition && (
        <Dialogue
          titre={`Modifier ${enEdition.prenom} ${enEdition.nom}`}
          texteValider="Enregistrer"
          onFermer={() => setEnEdition(null)}
          onValider={validerEdition}
        >
          <div className="grille-2">
            <div className="champ">
              <label>Prénom</label>
              <input type="text" value={brouillon.prenom} onChange={majBrouillon('prenom')} autoFocus required />
            </div>
            <div className="champ">
              <label>Nom</label>
              <input type="text" value={brouillon.nom} onChange={majBrouillon('nom')} required />
            </div>
          </div>
          <div className="champ">
            <label>Email</label>
            <input type="email" value={brouillon.mail} onChange={majBrouillon('mail')} required />
          </div>
          <div className="champ">
            <label>Téléphone</label>
            <input type="text" value={brouillon.telephone} onChange={majBrouillon('telephone')} />
          </div>
        </Dialogue>
      )}
    </>
  )
}
