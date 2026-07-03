import { useState, useEffect } from 'react'

const API_URL = 'http://127.0.0.1:8000'

// Rempli par App au montage : appelé dès qu'une réponse 401 est reçue,
// pour ramener l'utilisateur à l'écran de connexion quel que soit l'écran actif
let signalerSessionExpiree = () => {}

async function apiFetch(url, options) {
  const reponse = await fetch(url, options)
  if (reponse.status === 401) {
    signalerSessionExpiree()
  }
  return reponse
}

function Historique({ token }) {
  const [documents, setDocuments] = useState([])
  const [categories, setCategories] = useState([])
  const [recherche, setRecherche] = useState('')
  const [erreur, setErreur] = useState(null)

  const charger = async (motRecherche = '') => {
    setErreur(null)
    try {
      const url = new URL(`${API_URL}/documents`)
      if (motRecherche) url.searchParams.set('recherche', motRecherche)

      const reponse = await apiFetch(url, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (!reponse.ok) throw new Error('Impossible de charger l\'historique')
      setDocuments(await reponse.json())
    } catch (err) {
      setErreur(err.message)
    }
  }

  const chargerCategories = async () => {
    const reponse = await apiFetch(`${API_URL}/categories`, {
      headers: { Authorization: `Bearer ${token}` },
    })
    if (reponse.ok) setCategories(await reponse.json())
  }

  useEffect(() => {
    charger()
    chargerCategories()
  }, [])

  const handleRecherche = (e) => {
    e.preventDefault()
    charger(recherche)
  }

  const corriger = async (idDoc, nouvelleCategorie) => {
    if (!nouvelleCategorie) return
    const reponse = await apiFetch(`${API_URL}/documents/${idDoc}/corriger`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ nouvelle_categorie: nouvelleCategorie }),
    })
    if (reponse.ok) charger(recherche)
    else setErreur('Échec de la correction')
  }

  const renommer = async (idDoc, nomActuel) => {
    const nouveauNom = window.prompt('Nouveau nom du fichier :', nomActuel)
    if (!nouveauNom || nouveauNom === nomActuel) return
    const reponse = await apiFetch(`${API_URL}/documents/${idDoc}`, {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ nom_fichier: nouveauNom }),
    })
    if (reponse.ok) charger(recherche)
    else setErreur('Échec du renommage')
  }

  const supprimer = async (idDoc) => {
    if (!window.confirm('Supprimer ce document définitivement ?')) return
    const reponse = await apiFetch(`${API_URL}/documents/${idDoc}`, {
      method: 'DELETE',
      headers: { Authorization: `Bearer ${token}` },
    })
    if (reponse.ok) charger(recherche)
    else setErreur('Échec de la suppression')
  }

  return (
    <div>
      <form onSubmit={handleRecherche} style={{ marginBottom: 16 }}>
        <input
          type="text"
          placeholder="Rechercher par nom ou contenu..."
          value={recherche}
          onChange={(e) => setRecherche(e.target.value)}
          style={{ width: '70%' }}
        />
        <button type="submit">Rechercher</button>
      </form>

      {erreur && <p style={{ color: 'red' }}>{erreur}</p>}

      {documents.length === 0 && <p>Aucun document.</p>}

      {documents.map((doc) => (
        <div key={doc.id_doc} style={{ border: '1px solid #ccc', padding: 12, marginBottom: 12 }}>
          <p>
            <strong>{doc.nom_fichier}</strong> — {new Date(doc.date_depot).toLocaleString()}
          </p>
          <p>
            {doc.categorie === null ? (
              <em>En attente de classification (moteur IA indisponible)</em>
            ) : (
              <>
                Catégorie : <strong>{doc.categorie}</strong> (score {doc.score})
                {doc.corrige_manuellement && ' — corrigée manuellement'}
              </>
            )}
          </p>
          <p>{doc.resume?.slice(0, 100)}{doc.resume?.length > 100 ? '...' : ''}</p>

          <select defaultValue="" onChange={(e) => corriger(doc.id_doc, e.target.value)}>
            <option value="" disabled>Corriger la catégorie...</option>
            {categories.map((cat) => (
              <option key={cat} value={cat}>{cat}</option>
            ))}
          </select>
          {' '}
          <button type="button" onClick={() => renommer(doc.id_doc, doc.nom_fichier)}>Renommer</button>
          {' '}
          <button type="button" onClick={() => supprimer(doc.id_doc)}>Supprimer</button>
        </div>
      ))}
    </div>
  )
}

function Comptes({ token }) {
  const [comptes, setComptes] = useState([])
  const [erreur, setErreur] = useState(null)
  const [nouveauCompte, setNouveauCompte] = useState({
    nom: '', prenom: '', mail: '', telephone: '', mot_de_passe: '', role: 'EMPLOYE',
  })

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
      setNouveauCompte({ nom: '', prenom: '', mail: '', telephone: '', mot_de_passe: '', role: 'EMPLOYE' })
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
    <div>
      <h2>Créer un compte</h2>
      <form onSubmit={handleCreation} style={{ marginBottom: 24 }}>
        <input
          placeholder="Nom"
          value={nouveauCompte.nom}
          onChange={(e) => setNouveauCompte({ ...nouveauCompte, nom: e.target.value })}
          required
        />
        {' '}
        <input
          placeholder="Prénom"
          value={nouveauCompte.prenom}
          onChange={(e) => setNouveauCompte({ ...nouveauCompte, prenom: e.target.value })}
          required
        />
        <br /><br />
        <input
          placeholder="Email"
          type="email"
          value={nouveauCompte.mail}
          onChange={(e) => setNouveauCompte({ ...nouveauCompte, mail: e.target.value })}
          required
        />
        {' '}
        <input
          placeholder="Téléphone"
          value={nouveauCompte.telephone}
          onChange={(e) => setNouveauCompte({ ...nouveauCompte, telephone: e.target.value })}
        />
        <br /><br />
        <input
          placeholder="Mot de passe"
          type="password"
          value={nouveauCompte.mot_de_passe}
          onChange={(e) => setNouveauCompte({ ...nouveauCompte, mot_de_passe: e.target.value })}
          required
        />
        {' '}
        <select
          value={nouveauCompte.role}
          onChange={(e) => setNouveauCompte({ ...nouveauCompte, role: e.target.value })}
        >
          <option value="EMPLOYE">Employé</option>
          <option value="ADMINISTRATEUR">Administrateur</option>
        </select>
        <br /><br />
        <button type="submit">Créer le compte</button>
      </form>

      {erreur && <p style={{ color: 'red' }}>{erreur}</p>}

      <h2>Comptes existants</h2>
      {comptes.map((compte) => (
        <div key={compte.id_compte} style={{ border: '1px solid #ccc', padding: 12, marginBottom: 8 }}>
          <p>
            <strong>{compte.prenom} {compte.nom}</strong> ({compte.mail}) — {compte.role}
            {' — '}
            {compte.statut ? 'actif' : 'désactivé'}
          </p>
          <button type="button" onClick={() => toggleStatut(compte)}>
            {compte.statut ? 'Désactiver' : 'Réactiver'}
          </button>
        </div>
      ))}
    </div>
  )
}

function CategoriesAdmin({ token }) {
  const [categories, setCategories] = useState([])
  const [erreur, setErreur] = useState(null)
  const [nouvelleCategorie, setNouvelleCategorie] = useState({ nom: '', description: '' })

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
    <div>
      <h2>Créer une catégorie</h2>
      <form onSubmit={handleCreation} style={{ marginBottom: 24 }}>
        <input
          placeholder="Nom"
          value={nouvelleCategorie.nom}
          onChange={(e) => setNouvelleCategorie({ ...nouvelleCategorie, nom: e.target.value })}
          required
        />
        {' '}
        <input
          placeholder="Description"
          value={nouvelleCategorie.description}
          onChange={(e) => setNouvelleCategorie({ ...nouvelleCategorie, description: e.target.value })}
        />
        {' '}
        <button type="submit">Créer</button>
      </form>

      {erreur && <p style={{ color: 'red' }}>{erreur}</p>}

      <h2>Catégories existantes</h2>
      {categories.map((cat) => (
        <div key={cat.id_categorie} style={{ border: '1px solid #ccc', padding: 12, marginBottom: 8 }}>
          <p>
            <strong>{cat.nom}</strong> — {cat.active ? 'active' : 'désactivée'}
          </p>
          <p>{cat.description}</p>
          <button type="button" onClick={() => modifier(cat)}>Modifier</button>
          {' '}
          <button type="button" onClick={() => toggleStatut(cat)}>
            {cat.active ? 'Désactiver' : 'Réactiver'}
          </button>
        </div>
      ))}
    </div>
  )
}

function Supervision({ token }) {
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

  const exporterCsv = async () => {
    const reponse = await apiFetch(`${API_URL}/metriques/export`, {
      headers: { Authorization: `Bearer ${token}` },
    })
    if (!reponse.ok) {
      setErreur("Échec de l'export")
      return
    }
    const blob = await reponse.blob()
    const url = window.URL.createObjectURL(blob)
    const lien = document.createElement('a')
    lien.href = url
    lien.download = 'rapport_metriques.csv'
    lien.click()
    window.URL.revokeObjectURL(url)
  }

  if (erreur) return <p style={{ color: 'red' }}>{erreur}</p>
  if (!metriques) return <p>Chargement...</p>

  return (
    <div>
      <h2>Tableau de bord</h2>
      <p>Volume total de documents : <strong>{metriques.volume_total}</strong></p>
      <p>Documents corrigés manuellement : <strong>{metriques.documents_corriges}</strong></p>
      <p>
        Taux de précision global :{' '}
        <strong>
          {metriques.taux_precision_global !== null
            ? `${(metriques.taux_precision_global * 100).toFixed(1)}%`
            : 'N/A'}
        </strong>
      </p>

      <h3>Répartition par catégorie</h3>
      <ul>
        {Object.entries(metriques.repartition_par_categorie).map(([categorie, count]) => (
          <li key={categorie}>{categorie} : {count}</li>
        ))}
      </ul>

      {evaluation && evaluation.nb_documents_evalues > 0 && (
        <>
          <h3>Évaluation du modèle (précision / rappel / F1)</h3>
          <p>
            Basée sur {evaluation.nb_documents_evalues} documents (prédiction du modèle
            comparée à la catégorie validée ou corrigée par l'employé).
          </p>
          <table border="1" cellPadding="6" style={{ borderCollapse: 'collapse', marginBottom: 12 }}>
            <thead>
              <tr>
                <th>Catégorie</th>
                <th>Précision</th>
                <th>Rappel</th>
                <th>F1</th>
                <th>Support</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(evaluation.par_categorie).map(([cat, m]) => (
                <tr key={cat}>
                  <td>{cat}</td>
                  <td>{m.precision !== null ? m.precision.toFixed(2) : '—'}</td>
                  <td>{m.rappel !== null ? m.rappel.toFixed(2) : '—'}</td>
                  <td>{m.f1 !== null ? m.f1.toFixed(2) : '—'}</td>
                  <td>{m.support}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p>
            F1 macro : <strong>{evaluation.f1_macro?.toFixed(2)}</strong>{' '}
            (objectif ≥ {evaluation.objectif_f1}) —{' '}
            <strong style={{ color: evaluation.objectif_atteint ? 'green' : 'red' }}>
              {evaluation.objectif_atteint ? 'objectif atteint' : 'objectif non atteint'}
            </strong>
          </p>
        </>
      )}

      <button type="button" onClick={exporterCsv}>Exporter en CSV</button>
    </div>
  )
}

function App() {
  const [token, setToken] = useState(() => localStorage.getItem('token') || '')
  const [role, setRole] = useState(() => localStorage.getItem('role') || '')
  const [email, setEmail] = useState('')
  const [motDePasse, setMotDePasse] = useState('')
  const [erreurLogin, setErreurLogin] = useState(null)
  const [onglet, setOnglet] = useState('depot')

  const [fichiers, setFichiers] = useState([])
  const [resultats, setResultats] = useState(null)
  const [erreur, setErreur] = useState(null)
  const [enCours, setEnCours] = useState(false)

  useEffect(() => {
    if (token) localStorage.setItem('token', token)
    else localStorage.removeItem('token')
  }, [token])

  useEffect(() => {
    if (role) localStorage.setItem('role', role)
    else localStorage.removeItem('role')
  }, [role])

  useEffect(() => {
    signalerSessionExpiree = () => {
      setToken('')
      setRole('')
      setErreurLogin('Ta session a expiré, reconnecte-toi.')
    }
    return () => {
      signalerSessionExpiree = () => {}
    }
  }, [])

  const handleLogin = async (e) => {
    e.preventDefault()
    setErreurLogin(null)

    const formData = new URLSearchParams()
    formData.append('username', email)
    formData.append('password', motDePasse)

    try {
      // fetch direct (pas apiFetch) : un 401 ici signifie "mauvais identifiants",
      // pas "session expirée"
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
      setToken(data.access_token)
      setRole(data.role)
    } catch (err) {
      setErreurLogin(err.message)
    }
  }

  const handleLogout = () => {
    setToken('')
    setRole('')
    setResultats(null)
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setErreur(null)
    setResultats(null)

    if (fichiers.length === 0) {
      setErreur('Choisis au moins un fichier.')
      return
    }
    if (fichiers.length > 20) {
      setErreur(`Maximum 20 fichiers par dépôt (${fichiers.length} sélectionnés).`)
      return
    }

    const formData = new FormData()
    for (const f of fichiers) {
      formData.append('fichiers', f)
    }

    setEnCours(true)
    try {
      const reponse = await apiFetch(`${API_URL}/documents`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
        body: formData,
      })
      if (!reponse.ok) {
        const detail = await reponse.json()
        throw new Error(detail.detail || 'Erreur inconnue')
      }
      const data = await reponse.json()
      setResultats(data.resultats)
    } catch (err) {
      setErreur(err.message)
    } finally {
      setEnCours(false)
    }
  }

  if (!token) {
    return (
      <div style={{ maxWidth: 360, margin: '80px auto', fontFamily: 'sans-serif' }}>
        <h1>Connexion</h1>
        <form onSubmit={handleLogin}>
          <div style={{ marginBottom: 12 }}>
            <label>Email</label><br />
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              style={{ width: '100%' }}
            />
          </div>
          <div style={{ marginBottom: 12 }}>
            <label>Mot de passe</label><br />
            <input
              type="password"
              value={motDePasse}
              onChange={(e) => setMotDePasse(e.target.value)}
              style={{ width: '100%' }}
            />
          </div>
          <button type="submit">Se connecter</button>
        </form>
        {erreurLogin && <p style={{ color: 'red' }}>{erreurLogin}</p>}
      </div>
    )
  }

  return (
    <div style={{ maxWidth: 640, margin: '40px auto', fontFamily: 'sans-serif' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h1>Metrics &amp; Decisions</h1>
        <button type="button" onClick={handleLogout}>Déconnexion</button>
      </div>

      <div style={{ marginBottom: 20 }}>
        <button type="button" onClick={() => setOnglet('depot')} disabled={onglet === 'depot'}>
          Déposer un document
        </button>
        {' '}
        <button type="button" onClick={() => setOnglet('historique')} disabled={onglet === 'historique'}>
          Historique
        </button>
        {role === 'ADMINISTRATEUR' && (
          <>
            {' '}
            <button type="button" onClick={() => setOnglet('comptes')} disabled={onglet === 'comptes'}>
              Comptes
            </button>
            {' '}
            <button type="button" onClick={() => setOnglet('categories')} disabled={onglet === 'categories'}>
              Catégories
            </button>
            {' '}
            <button type="button" onClick={() => setOnglet('supervision')} disabled={onglet === 'supervision'}>
              Supervision
            </button>
          </>
        )}
      </div>

      {onglet === 'depot' && (
        <>
          <form onSubmit={handleSubmit}>
            <div style={{ marginBottom: 12 }}>
              <label>Fichiers (.txt, .pdf, .docx, .png, .jpg) — sélection multiple possible</label><br />
              <input
                type="file"
                multiple
                accept=".txt,.pdf,.docx,.png,.jpg,.jpeg"
                onChange={(e) => setFichiers(Array.from(e.target.files))}
              />
              {fichiers.length > 1 && <p>{fichiers.length} fichiers sélectionnés</p>}
            </div>

            <button type="submit" disabled={enCours}>
              {enCours ? 'Dépôt en cours...' : 'Déposer et classifier'}
            </button>
          </form>

          {erreur && <p style={{ color: 'red' }}>{erreur}</p>}

          {resultats && resultats.map((res, i) => (
            <div
              key={res.id_doc || `${res.nom_fichier}-${i}`}
              style={{
                marginTop: 16,
                padding: 16,
                border: `1px solid ${res.statut === 'classe' ? '#ccc' : res.statut === 'refuse' ? 'red' : 'orange'}`,
              }}
            >
              <p><strong>{res.nom_fichier}</strong></p>
              {res.statut === 'classe' && (
                <>
                  <p>Catégorie : <strong>{res.categorie}</strong> (score {res.score})</p>
                  <p>{res.resume}</p>
                </>
              )}
              {res.statut === 'en_attente' && (
                <p><em>{res.detail} Consulte l'Historique dans quelques instants.</em></p>
              )}
              {res.statut === 'refuse' && (
                <p style={{ color: 'red' }}>{res.detail}</p>
              )}
            </div>
          ))}
        </>
      )}

      {onglet === 'historique' && <Historique token={token} />}
      {onglet === 'comptes' && <Comptes token={token} />}
      {onglet === 'categories' && <CategoriesAdmin token={token} />}
      {onglet === 'supervision' && <Supervision token={token} />}
    </div>
  )
}

export default App
