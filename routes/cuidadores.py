from flask import Blueprint, render_template, redirect, url_for, session, request
from datetime import date, datetime
from flask import (Blueprint, render_template, request, redirect, url_for, session)
from models.db import db
from models.usuario import Usuario
from models.paciente import Paciente
from models.turno import Turno
from models.reporte import Reporte, limpiar_reportes_antiguos
from models.emocion import Emocion
from models.medicamento import Medicamento
from models.tratamiento import Tratamiento, TratamientoMedicamento, DosisAdministrada

# nombre del blueprint: cuidadores_bp
# prefijo de URL: /cuidadores
cuidadores_bp = Blueprint("cuidadores_bp", __name__, url_prefix="/cuidadores")

# ==========================================================
# Utilidades de turnos
# ==========================================================

def turno_actual_desde_hora(hora: int) -> str:
    """
    Devuelve el nombre del turno (texto) según la hora del día.
    Ajusta los rangos si tu clínica maneja horarios distintos.
    """
    if 7 <= hora < 15:
        return "MATUTINO"
    elif 15 <= hora < 23:
        return "VESPERTINO"
    else:
        return "NOCTURNO"


def asignar_turnos_para_hoy(turno_nombre: str):
    """
    Genera automáticamente turnos para HOY y para el turno indicado,
    solo si todavía no existen para ese turno y fecha.

    Regla:
    - Se toman todos los cuidadores con ese 'turno'.
    - Se toman todos los pacientes.
    - A cada cuidador se le asignan 2 pacientes en forma circular.
    """
    hoy = date.today()

    # ¿Ya hay turnos generados para hoy y este turno?
    ya_hay = Turno.query.filter_by(fecha=hoy, tipo=turno_nombre).first()
    if ya_hay:
        return  # no volvemos a generar

    cuidadores = Usuario.query.filter_by(
        rol="Cuidador",
        turno=turno_nombre
    ).all()

    pacientes = Paciente.query.order_by(Paciente.id).all()

    if not cuidadores or not pacientes:
        # Nada que asignar
        return

    num_pacientes = len(pacientes)
    idx = 0  # índice para ir recorriendo pacientes

    for c in cuidadores:
        # A cada cuidador le asignamos 2 pacientes
        for _ in range(2):
            paciente = pacientes[idx % num_pacientes]
            turno = Turno(
                fecha=hoy,
                tipo=turno_nombre,     # Ej: "MATUTINO"
                cuidador_id=c.id,
                paciente_id=paciente.id,
            )
            db.session.add(turno)
            idx += 1

    db.session.commit()


@cuidadores_bp.route("/")
def inicio():
    """
    Inicio del portal de cuidadores.
    El nombre y el botón se manejan en el template usando session.
    """
    return render_template("portal_cuidadores/inicio.html")

@cuidadores_bp.route("/activar-cuenta", methods=["GET", "POST"])
def activar_cuenta():
    """
    Permite que un cuidador, cuyo correo ya fue registrado
    por el administrador, pueda crear/cambiar su contraseña.

    Flujo:
    - Ingresa el correo que dio en la clínica.
    - Si existe un Usuario con ese correo y rol 'Cuidador',
      se actualiza su contraseña y opcionalmente se usa el correo como username.
    """
    error = None
    exito = None

    if request.method == "POST":
        correo = request.form.get("correo", "").strip()
        password = request.form.get("password", "").strip()
        password2 = request.form.get("password2", "").strip()

        if not correo or not password or not password2:
            error = "Por favor llena todos los campos."
        elif password != password2:
            error = "Las contraseñas no coinciden."
        elif len(password) < 8:
            error = "La contraseña debe tener al menos 8 caracteres."
        else:
            usuario = Usuario.query.filter_by(
                correo=correo,
                rol="Cuidador"
            ).first()

            if not usuario:
                error = (
                    "No encontramos un cuidador con ese correo. "
                    "Verifica que sea el mismo que registró el administrador."
                )
            else:
                # Guardamos la nueva contraseña
                usuario.password = password
                # Opcional: usamos el correo como 'usuario' para iniciar sesión
                usuario.username = correo
                db.session.commit()
                exito = "Tu contraseña se guardó correctamente. Ya puedes iniciar sesión."

    return render_template(
        "portal_cuidadores/activar_cuenta.html",
        error=error,
        exito=exito
    )

@cuidadores_bp.route("/mis-turnos")
def mis_turnos():
    """
    Versión simple:
    - El cuidador ve SUS turnos del día de hoy.
    - No hacemos repartos automáticos, solo leemos lo que ya esté en la tabla turnos.
    """
    if "usuario_id" not in session:
        return redirect(url_for("login"))

    cuidador = Usuario.query.get(session["usuario_id"])
    if not cuidador or cuidador.rol != "Cuidador":
        return redirect(url_for("pagina_principal"))

    hoy = date.today()
    turnos = Turno.query.filter_by(
        cuidador_id=cuidador.id,
        fecha=hoy
    ).all()

    return render_template(
        "portal_cuidadores/turnos.html",
        cuidador=cuidador,
        turnos=turnos
    )


@cuidadores_bp.route("/paciente/<int:paciente_id>/estado", methods=["GET", "POST"])
def paciente_estado(paciente_id):
    """
    Vista del estado del paciente para el cuidador.
    - GET: muestra datos del paciente + últimos reportes
    - POST: actualiza el estado (y opcionalmente el diagnóstico)
    """
    if session.get("usuario_rol") != "Cuidador":
        return redirect(url_for("pagina_principal"))

    paciente = Paciente.query.get_or_404(paciente_id)
    error = None
    mensaje = None

    if request.method == "POST":
        nuevo_estado = request.form.get("estado", "").strip()
        nuevo_diagnostico = request.form.get("diagnostico", "").strip()

        if not nuevo_estado:
            error = "El campo 'estado' no puede estar vacío."
        else:
            paciente.estado = nuevo_estado.upper()
            if nuevo_diagnostico:
                paciente.diagnostico = nuevo_diagnostico.upper()
            db.session.commit()
            mensaje = "El estado del paciente se actualizó correctamente."

    # Últimos reportes clínicos (si ya tienes el modelo Reporte)
    reportes = (
        Reporte.query
        .filter_by(paciente_id=paciente_id)
        .order_by(Reporte.creado_en.desc())
        .limit(10)
        .all()
    )

    return render_template(
        "portal_cuidadores/paciente_estado.html",
        paciente=paciente,
        reportes=reportes,
        error=error,
        mensaje=mensaje,
    )


@cuidadores_bp.route("/turnos/<int:turno_id>/reporte", methods=["GET", "POST"])
def crear_reporte(turno_id):
    """
    El cuidador registra un reporte clínico para un turno específico.
    """
    if session.get("usuario_rol") != "Cuidador":
        return redirect(url_for("pagina_principal"))

    turno = Turno.query.get_or_404(turno_id)

    # Solo el cuidador dueño del turno puede registrar el reporte
    if turno.cuidador_id != session.get("usuario_id"):
        return redirect(url_for("pagina_principal"))

    paciente = turno.paciente
    emociones = Emocion.query.order_by(Emocion.nombre).all()

    error = None
    mensaje = None

    if request.method == "POST":
        estado_salud = request.form.get("estado_salud", "").strip()
        emocion_id = request.form.get("emocion_id") or None
        descripcion = request.form.get("descripcion", "").strip()

        if not estado_salud:
            error = "Describe brevemente el estado de salud del paciente."
        else:
            emocion_id_int = int(emocion_id) if emocion_id else None

            reporte = Reporte(
                paciente_id=paciente.id,
                cuidador_id=turno.cuidador_id,
                turno_id=turno.id,
                fecha=date.today(),
                estado_salud=estado_salud,
                emocion_id=emocion_id_int,
                descripcion=descripcion,
            )
            db.session.add(reporte)
            db.session.commit()
            mensaje = "El reporte clínico se guardó correctamente."

    return render_template(
        "portal_cuidadores/reporte_form.html",
        turno=turno,
        paciente=paciente,
        emociones=emociones,
        error=error,
        mensaje=mensaje,
    )

@cuidadores_bp.route("/paciente/<int:paciente_id>/tratamiento", methods=["GET", "POST"])
def tratamiento_paciente(paciente_id):
    """
    Vista de tratamiento del paciente para el cuidador:
    - Se muestra/edita el plan general del tratamiento.
    - Se agregan medicamentos al plan.
    - Se registran dosis administradas (cumplir receta),
      descontando del stock de la farmacia.
    """
    # Solo cuidadores
    if session.get("usuario_rol") != "Cuidador" or not session.get("usuario_id"):
        return redirect(url_for("pagina_principal"))

    cuidador_id = session.get("usuario_id")
    cuidador = Usuario.query.get_or_404(cuidador_id)
    paciente = Paciente.query.get_or_404(paciente_id)

    # Tratamiento ACTIVO más reciente (si no hay, creamos uno vacío)
    tratamiento = (
        Tratamiento.query
        .filter_by(paciente_id=paciente_id, activo=True)
        .order_by(Tratamiento.fecha_inicio.desc())
        .first()
    )

    if not tratamiento:
        tratamiento = Tratamiento(
            paciente_id=paciente.id,
            creado_por_id=cuidador.id,
            descripcion_general="",
            es_cronico=False,
        )
        db.session.add(tratamiento)
        db.session.commit()

    error = None
    mensaje = None

    if request.method == "POST":
        accion = request.form.get("accion")

        # 1) Actualizar plan general del tratamiento
        if accion == "plan":
            desc = request.form.get("descripcion_general", "").strip()
            es_cronico = request.form.get("es_cronico") == "on"

            tratamiento.descripcion_general = desc
            tratamiento.es_cronico = es_cronico
            db.session.commit()
            mensaje = "El plan de tratamiento se actualizó correctamente."

        # 2) Agregar un medicamento al tratamiento
        elif accion == "agregar_medicamento":
            medicamento_id = request.form.get("medicamento_id")
            dosis_texto = request.form.get("dosis", "").strip()
            frecuencia_horas = request.form.get("frecuencia_horas", "").strip()
            veces_por_dia = request.form.get("veces_por_dia", "").strip()
            duracion_dias = request.form.get("duracion_dias", "").strip()
            es_medicacion_cronica = request.form.get("es_medicacion_cronica") == "on"
            indicaciones = request.form.get("indicaciones", "").strip()

            if not medicamento_id or not dosis_texto:
                error = "Selecciona un medicamento y escribe la dosis."
            else:
                fh = int(frecuencia_horas) if frecuencia_horas.isdigit() else None
                vd = int(veces_por_dia) if veces_por_dia.isdigit() else None
                dd = int(duracion_dias) if duracion_dias.isdigit() else None

                linea = TratamientoMedicamento(
                    tratamiento_id=tratamiento.id,
                    medicamento_id=int(medicamento_id),
                    dosis=dosis_texto.upper(),
                    frecuencia_horas=fh,
                    veces_por_dia=vd,
                    duracion_dias=dd,
                    es_medicacion_cronica=es_medicacion_cronica,
                    indicaciones=indicaciones.upper() if indicaciones else None,
                )
                db.session.add(linea)
                db.session.commit()
                mensaje = "Se agregó el medicamento al tratamiento."

        # 3) Registrar dosis administrada (cumplir receta)
        elif accion == "registrar_dosis":
            # Puede venir ligada a una línea del tratamiento
            linea_id = request.form.get("tratamiento_medicamento_id")
            medicamento_id = request.form.get("medicamento_id")
            cantidad = request.form.get("cantidad", "").strip()
            unidades = request.form.get("unidades", "1").strip()
            observaciones = request.form.get("observaciones", "").strip()

            # Si seleccionó una línea del tratamiento, tomamos el medicamento de ahí
            linea = None
            if linea_id:
                linea = TratamientoMedicamento.query.get(int(linea_id))
                if linea:
                    medicamento_id = linea.medicamento_id

            if not medicamento_id or not cantidad:
                error = "Selecciona un medicamento y escribe la cantidad administrada."
            else:
                try:
                    unidades_int = int(unidades)
                    if unidades_int <= 0:
                        unidades_int = 1
                except ValueError:
                    unidades_int = 1

                med = Medicamento.query.get(int(medicamento_id))

                # Registrar la dosis
                dosis = DosisAdministrada(
                    paciente_id=paciente.id,
                    cuidador_id=cuidador.id,
                    medicamento_id=int(medicamento_id),
                    tratamiento_medicamento_id=linea.id if linea else None,
                    cantidad=cantidad.upper(),
                    unidades=unidades_int,
                    observaciones=observaciones.upper() if observaciones else None,
                )
                db.session.add(dosis)

                # Actualizar stock en farmacia
                if med:
                    nuevo_stock = (med.stock or 0) - unidades_int
                    if nuevo_stock < 0:
                        nuevo_stock = 0
                    med.stock = nuevo_stock

                db.session.commit()

                mensaje = "Se registró la dosis y se actualizó el stock."

                if med and med.stock < 10:
                    mensaje += f" ⚠ Stock bajo: quedan {med.stock} unidades de {med.nombre}."

    # Datos para la vista
    medicamentos = Medicamento.query.order_by(Medicamento.nombre).all()
    lineas_tratamiento = tratamiento.medicamentos
    dosis_recientes = (
        DosisAdministrada.query
        .filter_by(paciente_id=paciente.id)
        .order_by(DosisAdministrada.fecha_hora.desc())
        .limit(10)
        .all()
    )

    return render_template(
        "portal_cuidadores/tratamiento.html",
        cuidador=cuidador,
        paciente=paciente,
        tratamiento=tratamiento,
        lineas_tratamiento=lineas_tratamiento,
        medicamentos=medicamentos,
        dosis_recientes=dosis_recientes,
        error=error,
        mensaje=mensaje,
    )
