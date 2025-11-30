from datetime import datetime, date, timedelta
from models.db import db


class Reporte(db.Model):
    __tablename__ = "reportes_paciente"

    id = db.Column(db.Integer, primary_key=True)

    # OJO: si tu tabla de pacientes se llama "pacientes",
    # cambia "paciente.id" por "pacientes.id".
    paciente_id = db.Column(db.Integer, db.ForeignKey("paciente.id"), nullable=False)

    cuidador_id = db.Column(db.Integer, db.ForeignKey("usuario.id"), nullable=False)
    turno_id = db.Column(db.Integer, db.ForeignKey("turnos.id"), nullable=True)

    fecha = db.Column(db.Date, nullable=False, default=date.today)
    creado_en = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    actualizado_en = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    estado_salud = db.Column(db.String(200), nullable=False)

    # Aquí ya NO usamos ForeignKey, para que no choque con cómo esté definida Emocion.
    # Igual guardamos el ID de la emoción, pero la relación la definimos con primaryjoin.
    emocion_id = db.Column(db.Integer, nullable=True)

    descripcion = db.Column(db.Text, nullable=True)

    # Relaciones simples
    paciente = db.relationship("Paciente")
    cuidador = db.relationship("Usuario")
    turno = db.relationship("Turno")

    # Relación explícita con Emocion:
    # Reporte.emocion_id == Emocion.id
    emocion = db.relationship(
        "Emocion",
        primaryjoin="Reporte.emocion_id == Emocion.id",
        foreign_keys=[emocion_id],
        viewonly=True,   # solo lectura, no hacemos cascadas ni nada raro
    )

    def puede_editar(self) -> bool:
        """True si han pasado <= 10 minutos desde que se creó el reporte."""
        delta = datetime.utcnow() - self.creado_en
        return delta.total_seconds() <= 10 * 60

    def __repr__(self):
        return f"<Reporte {self.id} Paciente={self.paciente_id} Fecha={self.fecha}>"


def limpiar_reportes_antiguos(dias: int = 30):
    """
    Elimina reportes con más de `dias` días de antigüedad.
    La idea es que solo se guarde el último mes.
    """
    limite = datetime.utcnow() - timedelta(days=dias)
    Reporte.query.filter(Reporte.creado_en < limite).delete(
        synchronize_session=False
    )
    db.session.commit()
