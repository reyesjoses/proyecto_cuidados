from .db import db

class Paciente(db.Model):
    __tablename__ = "paciente"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    edad = db.Column(db.Integer)
    genero = db.Column(db.String(20))
    diagnostico = db.Column(db.String(200))
    estado = db.Column(db.String(100))
    cuarto = db.Column(db.String(50))
    fecha_ingreso = db.Column(db.String(20))  # texto simple

    # Adulto responsable (Usuario con rol "Adulto responsable")
    responsable_id = db.Column(db.Integer, db.ForeignKey("usuario.id"))
    responsable = db.relationship("Usuario", backref="pacientes", foreign_keys=[responsable_id])

    # Relación con Reporte (si ya usas reportes_paciente)
    reportes = db.relationship(
        "Reporte",
        back_populates="paciente",
        cascade="all, delete-orphan"
    )

    turnos = db.relationship(
        "Turno",
        back_populates="paciente",
        cascade="all, delete-orphan"
    )


    def __repr__(self):
        return f"<Paciente {self.nombre} ({self.id})>"
