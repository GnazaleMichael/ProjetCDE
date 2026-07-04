export const API_URL = 'http://127.0.0.1:8000'

// Rempli par App au montage : appelé dès qu'une réponse 401 est reçue,
// pour ramener l'utilisateur à l'écran de connexion quel que soit l'écran actif
let signalerSessionExpiree = () => {}

export function enregistrerSessionExpiree(callback) {
  signalerSessionExpiree = callback
}

export async function apiFetch(url, options) {
  const reponse = await fetch(url, options)
  if (reponse.status === 401) {
    signalerSessionExpiree()
  }
  return reponse
}
