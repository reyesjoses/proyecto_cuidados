from .db import db

class Usuario(db.Model):
    __tablename__ = "usuario"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    rol = db.Column(db.String(50), nullable=False)  # Administrador, Cuidador, Adulto responsable

    nombre = db.Column(db.String(100), nullable=False)
    correo = db.Column(db.String(120))
    telefono = db.Column(db.String(50))
    direccion = db.Column(db.String(200))
    relacion = db.Column(db.String(100))  # HIJO, NIETA, etc.

     # NUEVO: estudios / formación del usuario (para cuidadores)
    formacion = db.Column(db.String(200))

     # Turnos donde este usuario funge como cuidador
    turnos = db.relationship(
        "Turno",
        back_populates="cuidador",
        foreign_keys="Turno.cuidador_id"
    )


    reportes_cuidador = db.relationship(
        "Reporte",
        back_populates="cuidador",
        foreign_keys="Reporte.cuidador_id"
    )

    # NUEVO: turno asignado al cuidador (MATUTINO / VESPERTINO / NOCTURNO)
    turno = db.Column(db.String(50))

   
    def __repr__(self):
        return f"<Usuario {self.username} ({self.rol})>"
