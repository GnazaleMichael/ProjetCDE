import { useState } from 'react'
import { API_URL } from '../api'
import Icon from './Icon'

const VIDE = { entreprise: '', prenom: '', nom: '', mail: '', telephone: '', message: '' }

export default function DemandeAcces() {
  const [form, setForm] = useState(VIDE)
  const [erreur, setErreur] = useState(null)
  const [envoye, setEnvoye] = useState(false)
  const [enCours, setEnCours] = useState(false)
  const maj = (champ) => (e) => setForm({ ...form, [champ]: e.target.value })

  const soumettre = async (e) => {
    e.preventDefault()
    setErreur(null)
    setEnCours(true)
    try {
      const reponse = await fetch(`${API_URL}/demandes`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(form),
      })
      if (!reponse.ok) {
        const detail = await reponse.json()
        throw new Error(detail.detail || "Échec de l'envoi")
      }
      setEnvoye(true)
    } catch (err) {
      setErreur(err.message)
    } finally {
      setEnCours(false)
    }
  }

  return (
    <section className="section section-alt" id="demande">
      <div className="section-tete reveal">
        <span className="section-sur">Demander un accès</span>
        <h2>Ouvrez l'espace de votre entreprise</h2>
        <p>
          Dites-nous qui vous êtes : nous créons votre espace cloisonné et invitons votre
          administrateur par e-mail pour définir son mot de passe.
        </p>
      </div>

      {envoye ? (
        <div className="carte demande-carte demande-ok reveal">
          <span className="demande-check"><Icon name="check" size={26} /></span>
          <h3>Demande envoyée</h3>
          <p>
            Merci ! Nous revenons vers vous rapidement à l'adresse indiquée pour ouvrir votre espace.
          </p>
        </div>
      ) : (
        <form className="carte demande-carte reveal" onSubmit={soumettre}>
          <div className="champ">
            <label>Nom de l'entreprise</label>
            <input type="text" value={form.entreprise} onChange={maj('entreprise')} placeholder="Votre société" required />
          </div>
          <div className="grille-2">
            <div className="champ">
              <label>Prénom</label>
              <input type="text" value={form.prenom} onChange={maj('prenom')} required />
            </div>
            <div className="champ">
              <label>Nom</label>
              <input type="text" value={form.nom} onChange={maj('nom')} required />
            </div>
          </div>
          <div className="grille-2">
            <div className="champ">
              <label>E-mail professionnel</label>
              <input type="email" value={form.mail} onChange={maj('mail')} required />
            </div>
            <div className="champ">
              <label>Téléphone (facultatif)</label>
              <input type="text" value={form.telephone} onChange={maj('telephone')} />
            </div>
          </div>
          <div className="champ">
            <label>Message (facultatif)</label>
            <textarea rows="3" value={form.message} onChange={maj('message')} placeholder="Votre besoin, volume de documents, etc." />
          </div>
          <button type="submit" className="btn btn-grand" disabled={enCours}>
            {enCours ? 'Envoi en cours…' : 'Envoyer la demande'}
          </button>
          {erreur && <div className="alerte alerte-erreur">{erreur}</div>}
        </form>
      )}
    </section>
  )
}
