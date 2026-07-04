import { useState } from 'react'
import { API_URL } from '../api'

export default function Login({ onConnexion, messageInitial }) {
  const [email, setEmail] = useState('')
  const [motDePasse, setMotDePasse] = useState('')
  const [erreur, setErreur] = useState(messageInitial || null)

  const handleLogin = async (e) => {
    e.preventDefault()
    setErreur(null)

    const formData = new URLSearchParams()
    formData.append('username', email)
    formData.append('password', motDePasse)

    try {
      // fetch direct (pas apiFetch) : un 401 ici signifie « mauvais identifiants »,
      // pas « session expirée »
      const reponse = await fetch(`${API_URL}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: formData,
      })
      if (!reponse.ok) {
        const detail = await reponse.json()
        throw new Error(detail.detail || 'Échec de connexion')
      }
      const data = await reponse.json()
      onConnexion(data)
    } catch (err) {
      setErreur(err.message)
    }
  }

  return (
    <div className="connexion-page">
      <form className="connexion-carte" onSubmit={handleLogin}>
        <div className="logo">
          <strong>M&amp;D</strong>
          <span>Metrics &amp; Decisions — Classification IA</span>
        </div>

        <div className="champ">
          <label htmlFor="email">Email</label>
          <input
            id="email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoComplete="username"
            required
          />
        </div>

        <div className="champ">
          <label htmlFor="mdp">Mot de passe</label>
          <input
            id="mdp"
            type="password"
            value={motDePasse}
            onChange={(e) => setMotDePasse(e.target.value)}
            autoComplete="current-password"
            required
          />
        </div>

        <button type="submit" className="btn" style={{ width: '100%', justifyContent: 'center' }}>
          Se connecter
        </button>

        {erreur && <div className="alerte alerte-erreur">{erreur}</div>}
      </form>
    </div>
  )
}
