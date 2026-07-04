// Les couleurs de catégories sont des variables CSS (--cat-1 à --cat-8) :
// leurs valeurs réelles changent avec le thème (index.css), car la palette
// validée sur fond sombre n'est pas la même que celle validée sur fond clair.
// L'ordre des teintes est fixe — c'est lui qui garantit la lisibilité pour les
// daltoniens — et chaque catégorie reçoit son emplacement d'après sa position
// alphabétique, stable d'un écran à l'autre. Au-delà de 8 : gris neutre.
const NB_EMPLACEMENTS = 8

export function carteCouleurs(nomsCategories) {
  const tries = [...new Set(nomsCategories)].sort((a, b) => a.localeCompare(b, 'fr'))
  const carte = new Map()
  tries.forEach((nom, i) => {
    carte.set(nom, i < NB_EMPLACEMENTS ? `var(--cat-${i + 1})` : 'var(--cat-hors)')
  })
  return carte
}

export function couleurDe(carte, nom) {
  return carte.get(nom) || 'var(--cat-hors)'
}
