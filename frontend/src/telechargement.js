/* Enregistre un blob sur le disque de l'utilisateur.
   - Navigateurs qui supportent l'API File System Access (Chrome, Edge) :
     ouvre une vraie boîte « Enregistrer sous » — l'utilisateur choisit
     l'emplacement et peut renommer le fichier.
   - Sinon (Firefox, Safari) : repli sur le téléchargement classique
     vers le dossier Téléchargements, avec le nom proposé. */
export async function sauvegarderBlob(blob, nomParDefaut) {
  if (window.showSaveFilePicker) {
    try {
      const poignee = await window.showSaveFilePicker({ suggestedName: nomParDefaut })
      const flux = await poignee.createWritable()
      await flux.write(blob)
      await flux.close()
      return
    } catch (err) {
      if (err.name === 'AbortError') return // l'utilisateur a annulé : ne rien faire
      // toute autre erreur : on retombe sur le téléchargement classique
    }
  }

  const url = URL.createObjectURL(blob)
  const lien = document.createElement('a')
  lien.href = url
  lien.download = nomParDefaut
  lien.click()
  URL.revokeObjectURL(url)
}
