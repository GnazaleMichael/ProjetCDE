import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Boolean, DateTime, ForeignKey, Numeric, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Employe(Base):
    __tablename__ = "employes"

    id_compte: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    nom: Mapped[str] = mapped_column(String(100))
    prenom: Mapped[str] = mapped_column(String(100))
    mail: Mapped[str] = mapped_column(String(255), unique=True)
    telephone: Mapped[str] = mapped_column(String(30), nullable=True)
    mot_de_passe: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="EMPLOYE")  # EMPLOYE | ADMINISTRATEUR
    date_creation: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    derniere_connexion: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    statut: Mapped[bool] = mapped_column(Boolean, default=True)

    documents: Mapped[list["Document"]] = relationship(back_populates="proprietaire")


class Document(Base):
    __tablename__ = "documents"

    id_doc: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    employe_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("employes.id_compte"))
    nom_fichier: Mapped[str] = mapped_column(String(255))
    format: Mapped[str] = mapped_column(String(20))
    taille: Mapped[int] = mapped_column()
    chemin_stockage: Mapped[str] = mapped_column(String(500))
    texte_extrait: Mapped[str] = mapped_column(Text, nullable=True)
    resume: Mapped[str] = mapped_column(Text, nullable=True)
    date_depot: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    proprietaire: Mapped["Employe"] = relationship(back_populates="documents")
    classifications: Mapped[list["Classification"]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )


class Categorie(Base):
    __tablename__ = "categories"

    id_categorie: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    nom: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Classification(Base):
    __tablename__ = "classifications"

    id_classification: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id_doc"))
    categorie_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categories.id_categorie"))
    score_confiance: Mapped[float] = mapped_column(Numeric(3, 2))
    resume: Mapped[str] = mapped_column(Text, nullable=True)
    corrige_manuellement: Mapped[bool] = mapped_column(Boolean, default=False)
    est_actuelle: Mapped[bool] = mapped_column(Boolean, default=True)
    date_classification: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    document: Mapped["Document"] = relationship(back_populates="classifications")
    categorie: Mapped["Categorie"] = relationship()
