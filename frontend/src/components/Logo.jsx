// Logo FileLab. Les images vivent dans /public.
// - variant "complet"  : symbole + mot-clé + baseline (écran de connexion)
// - variant "compact"  : symbole + mot-clé (navbar)
// - variant "blanc"    : version blanche, pour les fonds sombres (footer, panneau d'auth)
// En "complet"/"compact", la version couleur et la version blanche sont toutes deux
// présentes ; le CSS affiche la bonne selon le thème clair/sombre.
export default function Logo({ variant = 'complet', className = '' }) {
  if (variant === 'blanc') {
    return <img src="/filelab-logo-blanc.svg" alt="FileLab" className={className} />
  }
  const couleur = variant === 'compact' ? '/filelab-logo-sans-baseline.svg' : '/filelab-logo.svg'
  return (
    <>
      <img src={couleur} alt="FileLab" className={`logo-clair ${className}`} />
      <img src="/filelab-logo-blanc.svg" alt="" aria-hidden="true" className={`logo-sombre ${className}`} />
    </>
  )
}
