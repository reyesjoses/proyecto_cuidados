from .db import db

class Cuidador(db.Model):
    __tablename__ = "cuidadores"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    direccion = db.Column(db.String(200), nullable=False)
    telefono = db.Column(db.String(50))
    correo = db.Column(db.String(120), nullable=False)

    # Turno fijo asignado por el administrador:
    # "Día", "Tarde", "Noche" o None si aún no está asignado.
    turno = db.Column(db.String(20))

    def __repr__(self):
        return f"<Cuidador {self.nombre} ({self.turno})>"
