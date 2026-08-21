import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Boolean, DateTime, ForeignKey, Numeric, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Entreprise(Base):
    __tablename__ = "entreprises"

    id_entreprise: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    nom: Mapped[str] = mapped_column(String(200), unique=True)
    date_creation: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    statut: Mapped[bool] = mapped_column(Boolean, default=True)  # actif / suspendu

    employes: Mapped[list["Employe"]] = relationship(back_populates="entreprise")
    categories: Mapped[list["Categorie"]] = relationship(back_populates="entreprise")


class Employe(Base):
    __tablename__ = "employes"

    id_compte: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # NULL uniquement pour le SUPERADMIN (éditeur de la plateforme, hors entreprise cliente)
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entreprises.id_entreprise"), nullable=True
    )
    nom: Mapped[str] = mapped_column(String(100))
    prenom: Mapped[str] = mapped_column(String(100))
    mail: Mapped[str] = mapped_column(String(255), unique=True)
    telephone: Mapped[str] = mapped_column(String(30), nullable=True)
    mot_de_passe: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="EMPLOYE")  # EMPLOYE | ADMINISTRATEUR | SUPERADMIN
    date_creation: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    derniere_connexion: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    statut: Mapped[bool] = mapped_column(Boolean, default=True)
    # 2FA (EF-01b) : code OTP à usage unique, haché, avec expiration
    otp_hash: Mapped[str] = mapped_column(String(255), nullable=True)
    otp_expiration: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    # Activation de compte (EF-02b) : jeton d'activation haché, avec expiration
    activation_hash: Mapped[str] = mapped_column(String(255), nullable=True)
    activation_expiration: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    entreprise: Mapped["Entreprise"] = relationship(back_populates="employes")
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
    # Mode choisi par l'employé au dépôt : "supervise" (repli Autre) ou "auto" (l'IA crée
    # une catégorie si aucune ne correspond, EF-16b). Stocké sur le document pour que la
    # reprise après indisponibilité de l'IA classe avec le mode initialement demandé.
    mode_classification: Mapped[str] = mapped_column(String(20), default="supervise")
    date_depot: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    proprietaire: Mapped["Employe"] = relationship(back_populates="documents")
    classifications: Mapped[list["Classification"]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )


class Categorie(Base):
    __tablename__ = "categories"
    # Unicité du nom par entreprise (EF-16d), et non plus globale
    __table_args__ = (UniqueConstraint("entreprise_id", "nom", name="uq_categorie_entreprise_nom"),)

    id_categorie: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("entreprises.id_entreprise"), nullable=True
    )
    nom: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    origine: Mapped[str] = mapped_column(String(20), default="MANUELLE")  # MANUELLE | AUTO

    entreprise: Mapped["Entreprise"] = relationship(back_populates="categories")


class Classification(Base):
    __tablename__ = "classifications"

    id_classification: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id_doc"))
    categorie_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categories.id_categorie"))
    score_confiance: Mapped[float] = mapped_column(Numeric(3, 2))
    resume: Mapped[str] = mapped_column(Text, nullable=True)
    corrige_manuellement: Mapped[bool] = mapped_column(Boolean, default=False)
    est_actuelle: Mapped[bool] = mapped_column(Boolean, default=True)
    # Durée de l'inférence IA en millisecondes (NULL pour un repli sans appel IA
    # ou une correction manuelle) — pour mesurer les performances réelles en production
    duree_ms: Mapped[int] = mapped_column(nullable=True)
    date_classification: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    document: Mapped["Document"] = relationship(back_populates="classifications")
    categorie: Mapped["Categorie"] = relationship()
