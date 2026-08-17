import { useEffect, useState } from 'react'
import { API_URL, apiFetch } from '../api'

export default function Entreprises({ token }) {
  const VIDE = { nom: '', admin_prenom: '', admin_nom: '', admin_mail: '' }
  const [entreprises, setEntreprises] = useState([])
  const [erreur, setErreur] = useState(null)
  const [form, setForm] = useState(VIDE)

  const entetes = { Authorization: `Bearer ${token}` }
  const maj = (champ) => (e) => setForm({ ...form, [champ]: e.target.value })

  const charger = async () => {
    setErreur(null)
    const reponse = await apiFetch(`${API_URL}/entreprises`, { headers: entetes })
    if (reponse.ok) setEntreprises(await reponse.json())
    else setErreur('Impossible de charger les entreprises')
  }

  useEffect(() => {
    charger()
  }, [])

  const handleCreation = async (e) => {
    e.preventDefault()
    setErreur(null)
    const reponse = await apiFetch(`${API_URL}/entreprises`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...entetes },
      body: JSON.stringify({
        nom: form.nom.trim(),
        admin_prenom: form.admin_prenom.trim(),
        admin_nom: form.admin_nom.trim(),
        admin_mail: form.admin_mail.trim(),
      }),
    })
    if (reponse.ok) {
      setForm(VIDE)
      charger()
    } else {
      const detail = await reponse.json()
      setErreur(detail.detail || 'Échec de la création')
    }
  }

  const toggleStatut = async (entreprise) => {
    setErreur(null)
    const reponse = await apiFetch(`${API_URL}/entreprises/${entreprise.id_entreprise}/statut`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', ...entetes },
      body: JSON.stringify({ statut: !entreprise.statut }),
    })
    if (reponse.ok) charger()
    else setErreur('Échec du changement de statut')
  }

  const nbActives = entreprises.filter((e) => e.statut).length

  return (
    <>
      <p className="sous-titre">{nbActives} active(s) sur {entreprises.length} entreprise(s)</p>

      {erreur && <div className="alerte alerte-erreur">{erreur}</div>}

      <div className="deux-colonnes">
        <form className="carte" onSubmit={handleCreation}>
          <h2>Nouvelle entreprise cliente</h2>
          <div className="champ">
            <label>Nom de l'entreprise</label>
            <input
              type="text"
              value={form.nom}
              onChange={maj('nom')}
              placeholder="Ex. : Dupont et Fils SARL"
              required
            />
          </div>

          <p className="note-aide" style={{ margin: '4px 0 12px' }}>Premier administrateur de l'entreprise</p>
          <div className="grille-2">
            <div className="champ">
              <label>Prénom</label>
              <input type="text" value={form.admin_prenom} onChange={maj('admin_prenom')} placeholder="Awa" required />
            </div>
            <div className="champ">
              <label>Nom</label>
              <input type="text" value={form.admin_nom} onChange={maj('admin_nom')} placeholder="Diallo" required />
            </div>
          </div>
          <div className="champ">
            <label>E-mail de l'administrateur</label>
            <input type="email" value={form.admin_mail} onChange={maj('admin_mail')} placeholder="admin@dupont-fils.com" required />
          </div>

          <button type="submit" className="btn btn-large">+ Créer l'entreprise</button>
          <p className="note-aide">
            L'entreprise dispose d'un espace cloisonné (employés, documents, catégories). Son premier
            administrateur reçoit un <strong>lien d'activation par e-mail</strong> pour définir son mot
            de passe. Suspendre une entreprise coupe immédiatement l'accès de tous ses comptes.
          </p>
        </form>

        <div className="carte carte-liste">
          <table className="donnees">
            <thead>
              <tr>
                <th>Entreprise</th>
                <th className="num">Employés</th>
                <th className="num">Documents</th>
                <th>Statut</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {entreprises.length === 0 && (
                <tr><td colSpan="5" style={{ color: 'var(--encre-3)' }}>Aucune entreprise.</td></tr>
              )}
              {entreprises.map((ent) => (
                <tr key={ent.id_entreprise} className={ent.statut ? '' : 'estompe'}>
                  <td><strong>{ent.nom}</strong></td>
                  <td className="num">{ent.nb_employes}</td>
                  <td className="num">{ent.nb_documents}</td>
                  <td>
                    <span className={ent.statut ? 'statut-ok' : 'statut-off'}>
                      {ent.statut ? 'Active' : 'Suspendue'}
                    </span>
                  </td>
                  <td>
                    <button
                      type="button"
                      className={`btn btn-sm ${ent.statut ? 'btn-danger' : 'btn-ok'}`}
                      onClick={() => toggleStatut(ent)}
                    >
                      {ent.statut ? 'Suspendre' : 'Réactiver'}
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
