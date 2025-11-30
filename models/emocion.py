from .db import db

class Emocion(db.Model):
    __tablename__ = "emocion"

    id = db.Column(db.Integer, primary_key=True)

    # Nombre corto de la emoción, en MAYÚSCULAS
    # Ej: TRISTEZA, ANSIEDAD, ALEGRÍA
    nombre = db.Column(db.String(100), nullable=False)

    # Categoría general: POSITIVA, NEGATIVA, MIXTA, NEUTRA
    categoria = db.Column(db.String(50))

    # Descripción corta, pensada para que el personal sepa cuándo usarla
    descripcion = db.Column(db.String(255))

    # Nivel típico: LEVE, MODERADA, SEVERA (opcional)
    nivel = db.Column(db.String(50))
