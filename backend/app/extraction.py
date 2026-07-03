import os
from io import BytesIO
from pathlib import Path

import pytesseract
from PIL import Image
from pypdf import PdfReader
from docx import Document as DocxDocument

# Sur Windows, Tesseract n'est pas dans le PATH par défaut ;
# surchargeable via la variable d'environnement TESSERACT_CMD (ex. dans Docker : /usr/bin/tesseract)
pytesseract.pytesseract.tesseract_cmd = os.environ.get(
    "TESSERACT_CMD", r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

EXTENSIONS_IMAGE = {".png", ".jpg", ".jpeg"}


def extraire_texte(contenu: bytes, nom_fichier: str) -> str:
    extension = Path(nom_fichier).suffix.lower()

    if extension == ".txt":
        return contenu.decode("utf-8", errors="replace")

    if extension == ".pdf":
        reader = PdfReader(BytesIO(contenu))
        return "\n".join(page.extract_text() or "" for page in reader.pages)

    if extension == ".docx":
        doc = DocxDocument(BytesIO(contenu))
        return "\n".join(p.text for p in doc.paragraphs)

    if extension in EXTENSIONS_IMAGE:
        image = Image.open(BytesIO(contenu))
        return pytesseract.image_to_string(image, lang="fra")

    raise ValueError(f"Format non supporté : {extension}")


def nettoyer_texte(texte: str) -> str:
    lignes = (ligne.strip() for ligne in texte.splitlines())
    return "\n".join(ligne for ligne in lignes if ligne)
