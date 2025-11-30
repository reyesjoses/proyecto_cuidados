from .db import db

class Medicamento(db.Model):
    __tablename__ = "medicamento"

    id = db.Column(db.Integer, primary_key=True)

    # Nombre del medicamento (ej. PARACETAMOL)
    nombre = db.Column(db.String(120), nullable=False)

    # Presentación (ej. CAJA CON 20 TABLETAS 500 MG)
    presentacion = db.Column(db.String(200), nullable=False)

    # Stock inicial (piezas) – sirve para calcular cuánto se ha usado
    stock_inicial = db.Column(db.Integer, nullable=False, default=0)

    # Stock actual (piezas) – lo que queda en farmacia
    stock = db.Column(db.Integer, nullable=False, default=0)
