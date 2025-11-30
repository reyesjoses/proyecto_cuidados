from datetime import date
from models.db import db


class Turno(db.Model):
    __tablename__ = "turnos"

    id = db.Column(db.Integer, primary_key=True)

    # 👇 OJO: estos nombres deben coincidir con tus modelos Usuario y Paciente
    cuidador_id = db.Column(db.Integer, db.ForeignKey("usuario.id"), nullable=False)
    paciente_id = db.Column(db.Integer, db.ForeignKey("paciente.id"), nullable=False)

    fecha = db.Column(db.Date, nullable=False, default=date.today)
    tipo = db.Column(db.String(20), nullable=False)  # "MAÑANA", "TARDE", "NOCHE", etc.

    # Relaciones simples, SIN backref ni back_populates (para no chocar con Usuario/Paciente)
    cuidador = db.relationship("Usuario")
    paciente = db.relationship("Paciente")

    def __repr__(self):
        return f"<Turno {self.id} {self.fecha} {self.tipo}>"
