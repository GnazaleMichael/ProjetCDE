import { useState } from 'react'
import { API_URL } from '../api'
import AuthLayout from './AuthLayout'
import Logo from './Logo'

export default function Activation({ mail, token, onActive }) {
  const [motDePasse, setMotDePasse] = useState('')
  const [confirme, setConfirme] = useState('')
  const [erreur, setErreur] = useState(null)
  const [succes, setSucces] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setErreur(null)
    if (motDePasse.length < 8) {
      setErreur('Le mot de passe doit contenir au moins 8 caractères.')
      return
    }
    if (motDePasse !== confirme) {
      setErreur('Les deux mots de passe ne correspondent pas.')
      return
    }
    try {
      const reponse = await fetch(`${API_URL}/auth/activer`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mail, token, mot_de_passe: motDePasse }),
      })
      if (!reponse.ok) {
        const detail = await reponse.json()
        throw new Error(detail.detail || "Échec de l'activation")
      }
      setSucces(true)
    } catch (err) {
      setErreur(err.message)
    }
  }

  if (succes) {
    return (
      <AuthLayout>
        <div className="connexion-carte">
          <div className="logo">
            <Logo variant="complet" className="logo-auth" />
            <span>Compte activé</span>
          </div>
          <p className="sous-titre" style={{ textAlign: 'center' }}>
            Votre compte est activé. Vous pouvez maintenant vous connecter.
          </p>
          <button
            className="btn"
            style={{ width: '100%', justifyContent: 'center' }}
            onClick={onActive}
          >
            Aller à la connexion
          </button>
        </div>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout>
      <form className="connexion-carte" onSubmit={handleSubmit}>
        <div className="logo">
          <Logo variant="complet" className="logo-auth" />
          <span>Activation du compte</span>
        </div>
        <p className="sous-titre" style={{ textAlign: 'center' }}>
          Définissez votre mot de passe pour<br /><strong>{mail}</strong>.
        </p>

        <div className="champ">
          <label htmlFor="mdp">Mot de passe</label>
          <input
            id="mdp"
            type="password"
            value={motDePasse}
            onChange={(e) => setMotDePasse(e.target.value)}
            autoComplete="new-password"
            required
          />
        </div>
        <div className="champ">
          <label htmlFor="mdp2">Confirmer le mot de passe</label>
          <input
            id="mdp2"
            type="password"
            value={confirme}
            onChange={(e) => setConfirme(e.target.value)}
            autoComplete="new-password"
            required
          />
        </div>

        <button type="submit" className="btn" style={{ width: '100%', justifyContent: 'center' }}>
          Activer mon compte
        </button>

        {erreur && <div className="alerte alerte-erreur">{erreur}</div>}
      </form>
    </AuthLayout>
  )
}
