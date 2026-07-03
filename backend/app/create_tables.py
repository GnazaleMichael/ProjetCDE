from app.database import engine, Base
from app import models  # noqa: importe les modèles pour qu'ils soient enregistrés sur Base

Base.metadata.create_all(engine)
print("Tables créées.")
