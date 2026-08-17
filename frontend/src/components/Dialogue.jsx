import { useEffect } from 'react'
import Icon from './Icon'

/* Dialogue modal réutilisable : entête + contenu libre + pied Annuler/Valider.
   Le contenu est enveloppé dans un <form> : la touche Entrée valide,
   Échap ou un clic sur le fond annule. */
export default function Dialogue({
  titre,
  onFermer,
  onValider,
  texteValider = 'Valider',
  danger = false,
  children,
}) {
  useEffect(() => {
    const surTouche = (e) => {
      if (e.key === 'Escape') onFermer()
    }
    window.addEventListener('keydown', surTouche)
    return () => window.removeEventListener('keydown', surTouche)
  }, [onFermer])

  return (
    <div className="modal-fond" onClick={onFermer}>
      <div className="modal modal-petite" onClick={(e) => e.stopPropagation()}>
        <div className="modal-entete">
          <span className="titre">{titre}</span>
          <button type="button" className="btn-icone" title="Fermer" onClick={onFermer}><Icon name="croix" size={16} /></button>
        </div>
        <form
          className="dialogue-corps"
          onSubmit={(e) => {
            e.preventDefault()
            onValider()
          }}
        >
          {children}
          <div className="dialogue-pied">
            <button type="button" className="btn btn-ghost" onClick={onFermer}>Annuler</button>
            <button type="submit" className={`btn ${danger ? 'btn-danger' : ''}`}>
              {texteValider}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
