from flask import Blueprint, render_template, request, redirect, url_for, session
from models.usuario import Usuario
from models.paciente import Paciente
from models.reporte import Reporte
from models.tratamiento import Tratamiento, TratamientoMedicamento
from models.db import db
from datetime import datetime, time  # agregado

# Blueprint del portal del adulto responsable (familiar)
adulto_responsable_bp = Blueprint(
    "adulto_responsable_bp", __name__, url_prefix="/responsable"
)


@adulto_responsable_bp.route("/")
def inicio():
    """
    Pantalla de inicio del portal familiar.
    (La parte pública del módulo de familiares).
    """
    return render_template("portal_familiar/inicio.html")


@adulto_responsable_bp.route("/cita", methods=["GET", "POST"])
def cita():
    """
    Agendar una cita.
    Después de enviar el formulario solo muestra un mensaje de confirmación
    y un botón para volver al inicio.
    """
    mensaje = None
    error = None  # agregado

    if request.method == "POST":
        nombre_responsable = request.form.get("nombre_responsable")
        correo = request.form.get("correo")
        nombre_paciente = request.form.get("nombre_paciente")
        fecha = request.form.get("fecha")
        hora = request.form.get("hora")

        # Validaciones básicas
        if not nombre_responsable or not correo or not nombre_paciente or not fecha or not hora:
            error = "Por favor llena todos los campos."
        else:
            # Verificar que el adulto responsable esté registrado
            usuario = Usuario.query.filter_by(correo=correo.strip(), rol="Adulto responsable").first()
            if not usuario:
                error = "No existe una cuenta de adulto responsable con ese correo. Contacta al administrador."
            else:
                # validar que el nombre coincida con el registrado (si existe nombre en registro)
                nombre_reg = (usuario.nombre or "").strip()
                if nombre_reg and nombre_reg.upper() != nombre_responsable.strip().upper():
                    error = "El nombre proporcionado no coincide con el registrado para ese correo."

            # Si aún sin errores, validar que el paciente esté asociado a ese responsable
            if not error:
                paciente = Paciente.query.filter_by(
                    nombre=nombre_paciente.strip().upper(),
                    responsable_id=usuario.id
                ).first()
                if not paciente:
                    error = "No se encontró al paciente asociado a este adulto responsable. Verifica el nombre del paciente."

            # Validar formato de hora (intentar 24h "HH:MM" y luego "HH:MM AM/PM")
            hora_valida = None
            hora_str = hora.strip()
            try:
                hora_valida = datetime.strptime(hora_str, "%H:%M").time()
            except Exception:
                try:
                    hora_valida = datetime.strptime(hora_str, "%I:%M %p").time()
                except Exception:
                    error = "Formato de hora inválido. Usa HH:MM (24h) o HH:MM AM/PM."

            # Si el parse fue correcto, validar rango 09:00 - 17:00 (17:00 permitido solo si minutos == 0)
            if hora_valida and not error:
                h = hora_valida.hour
                m = hora_valida.minute
                if not (h >= 9 and (h < 17 or (h == 17 and m == 0))):
                    error = "Las citas solo pueden agendarse entre las 9:00 y las 17:00."

        if not error:
            # Simulación de guardar/enviar info de la cita (solo para pruebas)
            print(
                f"[CITA] Responsable: {nombre_responsable} ({correo}) "
                f"Paciente: {nombre_paciente} Fecha: {fecha} Hora: {hora}"
            )

            mensaje = (
                "Tu cita ha sido registrada. "
                "Te contactaremos al correo proporcionado para confirmarla."
            )

    return render_template("portal_familiar/cita.html", mensaje=mensaje, error=error)


@adulto_responsable_bp.route("/activar-cuenta", methods=["GET", "POST"])
def activar_cuenta():
    """
    Permite que un adulto responsable, cuyo correo ya fue registrado
    por el administrador en la clínica, pueda crear / cambiar su contraseña.

    Flujo:
    - Ingresa el correo que dio en la clínica.
    - Si existe un Usuario con ese correo y rol 'Adulto responsable',
      se actualiza su contraseña y (opcionalmente) se pone el correo como username.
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
                rol="Adulto responsable"
            ).first()

            if not usuario:
                error = (
                    "No encontramos un adulto responsable con ese correo. "
                    "Verifica que sea el mismo que diste en la clínica."
                )
            else:
                # Guardamos la nueva contraseña
                usuario.password = password
                # Opcional: usamos el correo como 'usuario' para iniciar sesión
                usuario.username = correo
                db.session.commit()
                exito = "Tu contraseña se guardó correctamente. Ya puedes iniciar sesión."

    return render_template(
        "portal_familiar/activar_cuenta.html",
        error=error,
        exito=exito
    )


@adulto_responsable_bp.route("/mi-familiar")
def mi_familiar():
    """
    Vista principal del adulto responsable DESPUÉS de iniciar sesión.

    Muestra:
    - Datos del paciente asociado a este responsable.
    - Resumen del tratamiento (solo lectura).
    - Reportes clínicos/emocionales del paciente (solo lectura).
    """
    # Debe estar logueado
    if "usuario_id" not in session:
        return redirect(url_for("login"))

    usuario = Usuario.query.get(session["usuario_id"])
    if not usuario or usuario.rol != "Adulto responsable":
        return redirect(url_for("pagina_principal"))

    # Se asume que cada adulto responsable está asociado a 1 paciente
    paciente = Paciente.query.filter_by(responsable_id=usuario.id).first()

    if not paciente:
        # No hay paciente ligado todavía
        return render_template(
            "portal_familiar/perfil.html",
            usuario=usuario,
            paciente=None,
            tratamiento=None,
            lineas_tratamiento=[],
            reportes=[]
        )

    # Tratamiento (si existe)
    tratamiento = Tratamiento.query.filter_by(paciente_id=paciente.id).first()
    lineas_tratamiento = []
    if tratamiento:
        lineas_tratamiento = TratamientoMedicamento.query.filter_by(
            tratamiento_id=tratamiento.id
        ).all()

    # Reportes clínicos del paciente
    consulta = Reporte.query.filter_by(paciente_id=paciente.id)
    try:
        # Si el modelo tiene fecha_hora
        reportes = consulta.order_by(Reporte.fecha_hora.desc()).all()
    except Exception:
        try:
            # O si solo tiene fecha
            reportes = consulta.order_by(Reporte.fecha.desc()).all()
        except Exception:
            # Y si no, sin ordenar
            reportes = consulta.all()

    return render_template(
        "portal_familiar/perfil.html",
        usuario=usuario,
        paciente=paciente,
        tratamiento=tratamiento,
        lineas_tratamiento=lineas_tratamiento,
        reportes=reportes
    )
