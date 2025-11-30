from datetime import date, datetime
from models.db import db


class Tratamiento(db.Model):
    """
    Plan de tratamiento general de un paciente.
    Un paciente puede tener varios tratamientos a lo largo del tiempo,
    pero normalmente habrá uno ACTIVO.
    """
    __tablename__ = "tratamiento"

    id = db.Column(db.Integer, primary_key=True)

    paciente_id = db.Column(
        db.Integer,
        db.ForeignKey("paciente.id"),
        nullable=False
    )

    creado_por_id = db.Column(
        db.Integer,
        db.ForeignKey("usuario.id"),
        nullable=False
    )

    descripcion_general = db.Column(
        db.Text,
        nullable=False,
        default="",
    )

    fecha_inicio = db.Column(
        db.Date,
        nullable=False,
        default=date.today
    )

    fecha_fin = db.Column(
        db.Date,
        nullable=True
    )

    es_cronico = db.Column(
        db.Boolean,
        nullable=False,
        default=False
    )

    activo = db.Column(
        db.Boolean,
        nullable=False,
        default=True
    )

    # Relaciones
    paciente = db.relationship(
        "Paciente",
        backref="tratamientos"
    )

    creado_por = db.relationship(
        "Usuario",
        backref="tratamientos_creados"
    )

    medicamentos = db.relationship(
        "TratamientoMedicamento",
        back_populates="tratamiento",
        cascade="all, delete-orphan"
    )


class TratamientoMedicamento(db.Model):
    """
    Línea de medicación dentro de un tratamiento.
    Ejemplo:
      - PARACETAMOL 500 mg, 1 tableta, cada 8 horas, por 7 días.
    """
    __tablename__ = "tratamiento_medicamento"

    id = db.Column(db.Integer, primary_key=True)

    tratamiento_id = db.Column(
        db.Integer,
        db.ForeignKey("tratamiento.id"),
        nullable=False
    )

    medicamento_id = db.Column(
        db.Integer,
        db.ForeignKey("medicamento.id"),
        nullable=False
    )

    # Ej: "1 TABLETA 500 MG", "10 UI SC"
    dosis = db.Column(
        db.String(100),
        nullable=False
    )

    # Frecuencia: cada cuántas horas
    frecuencia_horas = db.Column(
        db.Integer,
        nullable=True
    )

    # Alternativa: cuántas veces al día
    veces_por_dia = db.Column(
        db.Integer,
        nullable=True
    )

    # Por cuántos días está indicado
    duracion_dias = db.Column(
        db.Integer,
        nullable=True
    )

    # Para marcar medicamentos crónicos (de por vida)
    es_medicacion_cronica = db.Column(
        db.Boolean,
        nullable=False,
        default=False
    )

    indicaciones = db.Column(
        db.Text,
        nullable=True
    )

    # Relaciones
    tratamiento = db.relationship(
        "Tratamiento",
        back_populates="medicamentos"
    )

    medicamento = db.relationship(
        "Medicamento",
        backref="usos_en_tratamientos"
    )

    dosis_administradas = db.relationship(
        "DosisAdministrada",
        back_populates="linea_tratamiento",
        cascade="all, delete-orphan"
    )


class DosisAdministrada(db.Model):
    """
    Registro de cada vez que un cuidador administra un medicamento a un paciente.
    - Guarda fecha/hora AUTOMÁTICAMENTE.
    - Actualiza el stock en la farmacia.
    """
    __tablename__ = "dosis_administrada"

    id = db.Column(db.Integer, primary_key=True)

    paciente_id = db.Column(
        db.Integer,
        db.ForeignKey("paciente.id"),
        nullable=False
    )

    cuidador_id = db.Column(
        db.Integer,
        db.ForeignKey("usuario.id"),
        nullable=False
    )

    medicamento_id = db.Column(
        db.Integer,
        db.ForeignKey("medicamento.id"),
        nullable=False
    )

    # Opcional: a qué línea de tratamiento pertenece
    tratamiento_medicamento_id = db.Column(
        db.Integer,
        db.ForeignKey("tratamiento_medicamento.id"),
        nullable=True
    )

    # Texto libre: "1 TABLETA 500 MG", "10 UI", etc.
    cantidad = db.Column(
        db.String(50),
        nullable=False
    )

    # Cuántas UNIDADES de stock se descuentan (ej. 1 tableta, 1 frasco)
    unidades = db.Column(
        db.Integer,
        nullable=False,
        default=1
    )

    # Se guarda solo, sin que el cuidador tenga que escribir nada
    fecha_hora = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow
    )

    observaciones = db.Column(
        db.Text,
        nullable=True
    )

    # Relaciones
    paciente = db.relationship(
        "Paciente",
        backref="dosis_administradas"
    )

    cuidador = db.relationship(
        "Usuario",
        backref="dosis_registradas"
    )

    medicamento = db.relationship(
        "Medicamento",
        backref="dosis_registradas"
    )

    linea_tratamiento = db.relationship(
        "TratamientoMedicamento",
        back_populates="dosis_administradas"
    )
