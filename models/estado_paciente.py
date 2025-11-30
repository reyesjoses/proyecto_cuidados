from .db import db

class EstadoPaciente(db.Model):
    __tablename__ = "estado_pacientes"

    id = db.Column(db.Integer, primary_key=True)
    paciente_id = db.Column(db.Integer, db.ForeignKey("pacientes.id"), unique=True, nullable=False)

    # Estado de salud
    salud_general = db.Column(db.String(50))       # Ej: "Estable", "Delicado", "Crítico"
    descripcion_salud = db.Column(db.Text)        # Detalles de salud

    # Estado emocional
    estado_emocional = db.Column(db.String(50))   # Ej: "Tranquilo", "Ansioso", "Triste"
    descripcion_emocional = db.Column(db.Text)    # Detalles emocionales

    fecha_actualizacion = db.Column(db.String(10))  # "YYYY-MM-DD"

    paciente = db.relationship(
        "Paciente",
        backref=db.backref("estado", uselist=False)  # relación 1 a 1 paciente ↔ estado
    )

    def __repr__(self):
        return f"<EstadoPaciente {self.paciente_id} ({self.fecha_actualizacion})>"
