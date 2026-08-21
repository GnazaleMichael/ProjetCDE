import { useState } from 'react'
import { API_URL } from '../api'
import AuthLayout from './AuthLayout'
import Logo from './Logo'

export default function Login({ onConnexion, messageInitial }) {
  const [email, setEmail] = useState('')
  const [motDePasse, setMotDePasse] = useState('')
  const [code, setCode] = useState('')
  const [etape, setEtape] = useState('identifiants')  // 'identifiants' | 'otp'
  const [erreur, setErreur] = useState(messageInitial || null)

  const handleIdentifiants = async (e) => {
    e.preventDefault()
    setErreur(null)

    const formData = new URLSearchParams()
    formData.append('username', email)
    formData.append('password', motDePasse)

    try {
      // fetch direct (pas apiFetch) : un 401 ici signifie « mauvais identifiants »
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
      if (data.otp_requis) {
        setCode('')
        setEtape('otp')
      }
    } catch (err) {
      setErreur(err.message)
    }
  }

  const handleOtp = async (e) => {
    e.preventDefault()
    setErreur(null)

    try {
      const reponse = await fetch(`${API_URL}/auth/verifier-otp`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mail: email, code }),
      })
      if (!reponse.ok) {
        const detail = await reponse.json()
        throw new Error(detail.detail || 'Code invalide')
      }
      const data = await reponse.json()
      onConnexion(data)
    } catch (err) {
      setErreur(err.message)
    }
  }

  const revenir = () => {
    setEtape('identifiants')
    setErreur(null)
    setCode('')
  }

  return (
    <AuthLayout>
      {etape === 'identifiants' ? (
        <form className="connexion-carte" onSubmit={handleIdentifiants}>
          <div className="logo">
            <Logo variant="complet" className="logo-auth" />
            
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
      ) : (
        <form className="connexion-carte" onSubmit={handleOtp}>
          <div className="logo">
            <Logo variant="complet" className="logo-auth" />
            <span>Vérification en deux étapes</span>
          </div>

          <p className="sous-titre" style={{ textAlign: 'center' }}>
            Un code de vérification a été envoyé à<br /><strong>{email}</strong>.
          </p>

          <div className="champ">
            <label htmlFor="code">Code de vérification</label>
            <input
              id="code"
              type="text"
              inputMode="numeric"
              maxLength={6}
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))}
              placeholder="000000"
              autoFocus
              required
            />
          </div>

          <button type="submit" className="btn" style={{ width: '100%', justifyContent: 'center' }}>
            Valider le code
          </button>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            style={{ width: '100%', justifyContent: 'center' }}
            onClick={revenir}
          >
            ← Retour
          </button>

          {erreur && <div className="alerte alerte-erreur">{erreur}</div>}
        </form>
      )}
    </AuthLayout>
  )
}
