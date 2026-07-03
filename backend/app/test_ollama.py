from app.services import charger_categories_actives, classifier

TEXTE_TEST = """
FACTURE N° 2026-0451
Client : Société Dupont SARL
Date d'émission : 15/03/2026
Montant total TTC : 2 450,00 EUR
Description : Prestation de conseil informatique - mois de février 2026
Conditions de paiement : 30 jours net
"""

if __name__ == "__main__":
    categories = charger_categories_actives()
    print(f"Catégories chargées depuis la base : {categories}")
    resultat = classifier(TEXTE_TEST, categories)
    print(resultat)
