import os
from io import BytesIO
from pathlib import Path

import pytesseract
from openpyxl import load_workbook
from PIL import Image
from pypdf import PdfReader
from docx import Document as DocxDocument

# Sur Windows, Tesseract n'est pas dans le PATH par défaut ;
# surchargeable via la variable d'environnement TESSERACT_CMD (ex. dans Docker : /usr/bin/tesseract)
pytesseract.pytesseract.tesseract_cmd = os.environ.get(
    "TESSERACT_CMD", r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

EXTENSIONS_IMAGE = {".png", ".jpg", ".jpeg"}

# Garde-fou pour les tableurs : au-delà, les lignes suivantes n'apportent plus rien
# à la classification et alourdiraient inutilement la base (texte_extrait)
MAX_CARACTERES_TABLEUR = 50_000


def _decoder_texte(contenu: bytes) -> str:
    """UTF-8 d'abord ; repli sur Windows-1252 (encodage classique des fichiers
    produits par Excel/Windows en français) plutôt que d'abîmer les accents."""
    try:
        return contenu.decode("utf-8")
    except UnicodeDecodeError:
        return contenu.decode("cp1252", errors="replace")


def _extraire_xlsx(contenu: bytes) -> str:
    classeur = load_workbook(BytesIO(contenu), read_only=True, data_only=True)
    lignes = []
    total = 0
    try:
        for feuille in classeur.worksheets:
            lignes.append(f"[Feuille : {feuille.title}]")
            for ligne in feuille.iter_rows(values_only=True):
                cellules = [str(c) for c in ligne if c is not None]
                if not cellules:
                    continue
                texte_ligne = " | ".join(cellules)
                lignes.append(texte_ligne)
                total += len(texte_ligne)
                if total > MAX_CARACTERES_TABLEUR:
                    lignes.append("[… contenu tronqué]")
                    return "\n".join(lignes)
    finally:
        classeur.close()
    return "\n".join(lignes)


def extraire_texte(contenu: bytes, nom_fichier: str) -> str:
    extension = Path(nom_fichier).suffix.lower()

    if extension in {".txt", ".csv"}:
        return _decoder_texte(contenu)

    if extension == ".pdf":
        reader = PdfReader(BytesIO(contenu))
        return "\n".join(page.extract_text() or "" for page in reader.pages)

    if extension == ".docx":
        doc = DocxDocument(BytesIO(contenu))
        return "\n".join(p.text for p in doc.paragraphs)

    if extension == ".xlsx":
        return _extraire_xlsx(contenu)

    if extension in EXTENSIONS_IMAGE:
        image = Image.open(BytesIO(contenu))
        return pytesseract.image_to_string(image, lang="fra")

    raise ValueError(f"Format non supporté : {extension}")


def nettoyer_texte(texte: str) -> str:
    lignes = (ligne.strip() for ligne in texte.splitlines())
    return "\n".join(ligne for ligne in lignes if ligne)
