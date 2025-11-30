from flask import Blueprint, render_template, request, redirect, url_for
from models.tratamiento import Tratamiento, TratamientoMedicamento, DosisAdministrada
from datetime import datetime, timedelta
from models.usuario import Usuario
from models.paciente import Paciente
from models.db import db
from models.medicamento import Medicamento
from models.reporte import Reporte
import re
from werkzeug.security import check_password_hash  # agregado
from sqlalchemy.exc import SQLAlchemyError  # agregado

# ==========================================================
# BLUEPRINT DEL ADMINISTRADOR
# ==========================================================

admin_bp = Blueprint("admin_bp", __name__, url_prefix="/admin")


@admin_bp.route("/")
def panel():
    """
    Panel principal del administrador con contadores.
    """

    # Solo cuidadores
    total_cuidadores = Usuario.query.filter_by(rol="Cuidador").count()

    # Pacientes
    total_pacientes = Paciente.query.count()

    # Reportes clínicos (si todavía no usas la tabla, quedará en 0)
    try:
        total_reportes = Reporte.query.count()
    except Exception:
        total_reportes = 0

    return render_template(
        "portal_administrador/panel.html",

        total_cuidadores=total_cuidadores,
        total_pacientes=total_pacientes,
        total_reportes=total_reportes,
    )

# ==========================================================
# CUIDADORES
# ==========================================================

@admin_bp.route("/cuidadores")
def cuidadores_lista():
    """
    Muestra la lista de cuidadores registrados.
    Desde aquí:
    - Registrar nuevo cuidador
    - Ver perfil
    - Editar
    - Eliminar
    """
    cuidadores = Usuario.query.filter_by(rol="Cuidador").all()
    return render_template(
        "portal_administrador/cuidadores_lista.html",
        cuidadores=cuidadores
    )

@admin_bp.route("/cuidadores/nuevo", methods=["GET", "POST"])
def cuidadores_nuevo():
    """
    Registra un nuevo cuidador.

    - El admin captura nombre, correo, teléfono, dirección, formación y turno.
    - El 'username' interno será el correo.
    - Se asigna una contraseña temporal para que luego el cuidador
      la cambie al activar su cuenta.
    """
    error = None

    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        correo = request.form.get("correo", "").strip()
        telefono = request.form.get("telefono", "").strip()
        direccion = request.form.get("direccion", "").strip()
        formacion = request.form.get("formacion", "").strip()
        turno = request.form.get("turno", "").strip()

        # Validaciones básicas
        if not nombre or not correo:
            error = "Nombre y correo son obligatorios."
        elif not turno:
            error = "Debes seleccionar un turno."
        else:
            # ¿Ya existe un cuidador con ese correo?
            mismo_correo = Usuario.query.filter_by(
                correo=correo,
                rol="Cuidador"
            ).first()
            mismo_user = Usuario.query.filter_by(
                username=correo
            ).first()

            if mismo_correo or mismo_user:
                error = "Ya existe un cuidador registrado con ese correo."
            else:
                contrasena_temporal = "TEMPORAL123"

                cuidador = Usuario(
                    username=correo,              # usuario = correo
                    password=contrasena_temporal,
                    rol="Cuidador",
                    nombre=nombre.upper(),
                    correo=correo,
                    telefono=telefono,
                    direccion=direccion.upper() if direccion else None,
                )

                # Si tu modelo tiene estos campos:
                if hasattr(Usuario, "formacion"):
                    cuidador.formacion = formacion.upper() if formacion else None
                if hasattr(Usuario, "turno"):
                    cuidador.turno = turno.upper()

                db.session.add(cuidador)
                db.session.commit()

                return redirect(url_for("admin_bp.cuidadores_lista"))

    # Turnos disponibles para el <select>
    turnos = ["Mañana", "Tarde", "Noche"]

    return render_template(
        "portal_administrador/cuidadores_form.html",
        error=error,
        cuidador=None,
        modo="nuevo",
        turnos=turnos
    )



@admin_bp.route("/cuidadores/<int:cuidador_id>/ver")
def cuidadores_ver(cuidador_id):
    """
    Perfil del cuidador:
    - Datos personales
    - Formación
    - Turno
    - Pacientes que se le han asignado (si hay turnos registrados)
    """
    cuidador = Usuario.query.get_or_404(cuidador_id)

    if cuidador.rol != "Cuidador":
        return redirect(url_for("admin_bp.cuidadores_lista"))

    # Intentar cargar pacientes asignados a través del modelo Turno (si existe)
    pacientes_asignados = []
    turnos = []
    try:
        from models.turno import Turno

        turnos = Turno.query.filter_by(cuidador_id=cuidador.id).all()
        vistos = set()
        for t in turnos:
            if getattr(t, "paciente", None) and t.paciente.id not in vistos:
                pacientes_asignados.append(t.paciente)
                vistos.add(t.paciente.id)
    except Exception:
        # Si aún no tienes el modelo Turno bien armado, simplemente no se mostrarán pacientes
        pacientes_asignados = []
        turnos = []

    return render_template(
        "portal_administrador/cuidador_perfil.html",
        cuidador=cuidador,
        pacientes=pacientes_asignados,
        turnos=turnos
    )


@admin_bp.route("/cuidadores/<int:cuidador_id>/editar", methods=["GET", "POST"])
def cuidadores_editar(cuidador_id):
    """
    Edita los datos de un cuidador existente:
    - Datos personales
    - Formación
    - Turno
    (Los textos importantes se guardan en MAYÚSCULAS)
    """
    cuidador = Usuario.query.get_or_404(cuidador_id)

    if cuidador.rol != "Cuidador":
        return redirect(url_for("admin_bp.cuidadores_lista"))

    error = None

    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        correo = request.form.get("correo", "").strip()
        telefono = request.form.get("telefono", "").strip()
        direccion = request.form.get("direccion", "").strip()
        formacion = request.form.get("formacion", "").strip()
        turno = request.form.get("turno", "").strip()

        if not nombre or not correo:
            error = "Nombre y correo son obligatorios."
        else:
            # Validar que el correo no se repita en otro cuidador
            q = Usuario.query.filter_by(rol="Cuidador", correo=correo)
            q = q.filter(Usuario.id != cuidador.id)
            if q.first():
                error = "Ya existe otro cuidador con ese correo."

        if not error:
            cuidador.nombre = nombre.upper()
            cuidador.correo = correo
            cuidador.telefono = telefono
            cuidador.direccion = direccion.upper() if direccion else None
            cuidador.formacion = formacion.upper() if formacion else None
            cuidador.turno = turno.upper() if turno else None
            cuidador.username = correo  # usamos el correo como nombre de usuario

            db.session.commit()
            return redirect(url_for("admin_bp.cuidadores_ver", cuidador_id=cuidador.id))

    return render_template(
        "portal_administrador/cuidadores_form.html",
        error=error,
        cuidador=cuidador,
        modo="editar"
    )


@admin_bp.route("/cuidadores/<int:cuidador_id>/eliminar", methods=["GET", "POST"])
def cuidadores_eliminar(cuidador_id):
    """
    Pide usuario y contraseña de administrador antes de eliminar un cuidador.
    Antes de eliminar, reasigna todos los turnos que apuntan a este cuidador
    a otros cuidadores al azar. Si no hay otros cuidadores, se evita la eliminación.
    """
    cuidador = Usuario.query.get_or_404(cuidador_id)

    if cuidador.rol != "Cuidador":
        return redirect(url_for("admin_bp.cuidadores_lista"))

    error = None

    if request.method == "POST":
        admin_usuario = request.form.get("admin_usuario", "").strip()
        admin_password = request.form.get("admin_password", "").strip()

        if not admin_usuario or not admin_password:
            error = "Usuario y contraseña de administrador son obligatorios."
        else:
            admin = Usuario.query.filter_by(username=admin_usuario, rol="Administrador").first()

            # Verificar credenciales (soporta hash y texto plano)
            verified = False
            if admin:
                stored = (admin.password or "").strip()
                try:
                    if isinstance(stored, str) and (
                        stored.startswith("pbkdf2:") or stored.startswith("$2") or stored.startswith("bcrypt")
                    ):
                        verified = check_password_hash(stored, admin_password)
                    else:
                        verified = (stored == admin_password)
                except Exception:
                    verified = False

            if not admin or not verified:
                error = "Usuario o contraseña de administrador incorrectos."
            else:
                # Obtener otros cuidadores disponibles para reasignación
                otros_cuidadores = Usuario.query.filter_by(rol="Cuidador").filter(Usuario.id != cuidador.id).all()
                if not otros_cuidadores:
                    error = "No hay otros cuidadores disponibles. Crea al menos uno antes de eliminar."
                else:
                    # Intentar reasignar turnos asociados a este cuidador a cuidadores aleatorios
                    try:
                        # Reasignación segura: agrupar turnos por paciente y distribuir pacientes
                        # entre los cuidadores restantes sin duplicar pacientes.
                        from models.turno import Turno
                        turnos = Turno.query.filter_by(cuidador_id=cuidador.id).all()

                        # Agrupar turnos por paciente_id (soporta tanto atributo paciente_id como relación paciente)
                        pacientes_map = {}
                        for t in turnos:
                            pid = getattr(t, "paciente_id", None)
                            if pid is None:
                                paciente_obj = getattr(t, "paciente", None)
                                pid = getattr(paciente_obj, "id", None) if paciente_obj else None
                            if pid is None:
                                # si no podemos identificar paciente, dejamos el turno para intentar reasignarlo aleatoriamente
                                continue
                            pacientes_map.setdefault(pid, []).append(t)

                        pacientes_unicos = list(pacientes_map.keys())
                        if pacientes_unicos:
                            # Distribución round-robin para evitar duplicados
                            for idx, pid in enumerate(pacientes_unicos):
                                asignado = otros_cuidadores[idx % len(otros_cuidadores)]
                                for t in pacientes_map[pid]:
                                    t.cuidador_id = asignado.id

                        db.session.flush()  # aplicar cambios de reasignación
                    except Exception:
                        # Si no existe el modelo Turno o falla la reasignación por algún motivo,
                        # revertimos cualquier cambio parcial y continuamos con el intento de eliminación.
                        try:
                            db.session.rollback()
                        except Exception:
                            pass

                    # Intento de eliminar el cuidador con manejo de errores en BD
                    try:
                        db.session.delete(cuidador)
                        db.session.commit()
                        return redirect(url_for("admin_bp.cuidadores_lista"))
                    except SQLAlchemyError as e:
                        db.session.rollback()
                        print(f"[ERROR] al eliminar cuidador id={cuidador_id}: {e}")
                        error = (
                            "No se pudo eliminar el cuidador. "
                            "Revisa la base de datos o las referencias relacionadas."
                        )

    return render_template(
        "portal_administrador/cuidadores_eliminar.html",
        cuidador=cuidador,
        error=error
    )


@admin_bp.route("/cuidadores/<int:cuidador_id>/turnos")
def cuidadores_turnos(cuidador_id):
    """
    Vista de turnos de un cuidador específico (placeholder o detalle de agenda).
    """
    cuidador = Usuario.query.get_or_404(cuidador_id)

    if cuidador.rol != "Cuidador":
        return redirect(url_for("admin_bp.cuidadores_lista"))

    try:
        from models.turno import Turno
        turnos = Turno.query.filter_by(cuidador_id=cuidador.id).all()
    except Exception:
        turnos = []

    return render_template(
        "portal_administrador/cuidadores_turnos.html",
        cuidador=cuidador,
        turnos=turnos
    )

# ==========================================================
# PACIENTES
# ==========================================================

@admin_bp.route("/pacientes")
def pacientes_lista():
    """
    Muestra la lista de pacientes.
    Desde aquí solo se permite:
    - Ver perfil del paciente
    - Editar datos
    - Eliminar paciente
    """
    pacientes = Paciente.query.all()
    return render_template(
        "portal_administrador/pacientes_lista.html",
        pacientes=pacientes
    )

@admin_bp.route("/pacientes/<int:paciente_id>/ver")
def paciente_ver(paciente_id):
    """
    Perfil del paciente para el ADMIN:
    - Datos del paciente
    - Adulto responsable
    - Tratamiento actual (solo lectura)
    - Últimas dosis administradas (solo lectura)
    - (Opcional) Reportes clínicos si la relación existe
    """
    paciente = Paciente.query.get_or_404(paciente_id)
    responsable = paciente.responsable

    # Tratamiento del paciente (puede no existir todavía)
    tratamiento = Tratamiento.query.filter_by(paciente_id=paciente.id).first()

    lineas_tratamiento = []
    dosis_recientes = []

    if tratamiento:
        # Medicamentos que forman parte del tratamiento de este paciente
        lineas_tratamiento = TratamientoMedicamento.query.filter_by(
            tratamiento_id=tratamiento.id
        ).all()

        # Últimas dosis administradas a este paciente
        dosis_recientes = (
            DosisAdministrada.query
            .filter_by(paciente_id=paciente.id)
            .order_by(DosisAdministrada.fecha_hora.desc())
            .limit(10)
            .all()
        )

    # Si tienes relación de reportes en Paciente, la usamos; si no, será []
    reportes = getattr(paciente, "reportes", [])

    return render_template(
        "portal_administrador/paciente_perfil.html",
        paciente=paciente,
        responsable=responsable,
        tratamiento=tratamiento,
        lineas_tratamiento=lineas_tratamiento,
        dosis_recientes=dosis_recientes,
        reportes=reportes,
    )


@admin_bp.route("/pacientes/<int:paciente_id>/editar", methods=["GET", "POST"])
def paciente_editar(paciente_id):
    """
    Actualiza en una sola pantalla:
    - Datos del paciente
    - Datos del adulto responsable

    Los campos aparecen prellenados.
    Al guardar, vuelve al perfil del paciente.
    """
    paciente = Paciente.query.get_or_404(paciente_id)
    responsable = paciente.responsable  # puede ser None si es un paciente antiguo
    error = None

    if request.method == "POST":
        # --------- Datos del responsable ----------
        resp_nombre = request.form.get("resp_nombre", "").strip()
        resp_correo = request.form.get("resp_correo", "").strip()
        resp_telefono = request.form.get("resp_telefono", "").strip()
        resp_direccion = request.form.get("resp_direccion", "").strip()
        resp_relacion = request.form.get("resp_relacion", "").strip()

        # --------- Datos del paciente -------------
        pac_nombre = request.form.get("pac_nombre", "").strip()
        pac_edad = request.form.get("pac_edad", "").strip()
        pac_genero = request.form.get("pac_genero", "").strip()
        pac_diagnostico = request.form.get("pac_diagnostico", "").strip()
        pac_estado = request.form.get("pac_estado", "").strip()
        pac_cuarto = request.form.get("pac_cuarto", "").strip()
        pac_fecha = request.form.get("pac_fecha", "").strip()

        # Validaciones básicas
        if not pac_nombre:
            error = "El nombre del paciente es obligatorio."

        # Si el admin quiere capturar/editar familiar,
        # pedimos que nombre y correo del responsable estén completos
        if not error and (resp_nombre or resp_correo):
            if not resp_nombre or not resp_correo:
                error = "Si capturas datos del responsable, nombre y correo son obligatorios."

        # Edad numérica
        pac_edad_int = None
        if not error and pac_edad:
            try:
                pac_edad_int = int(pac_edad)
            except ValueError:
                error = "La edad del paciente debe ser un número entero."

        # Correo único para adultos responsables
        if not error and resp_correo:
            q = Usuario.query.filter_by(rol="Adulto responsable", correo=resp_correo)
            if responsable:
                q = q.filter(Usuario.id != responsable.id)
            if q.first():
                error = "Ya existe otro adulto responsable con ese correo."

        if not error:
            # ----- Actualizar o crear responsable -----
            if resp_correo:
                if responsable is None:
                    # crear nuevo adulto responsable
                    responsable = Usuario(
                        username=resp_correo,
                        password="TEMPORAL123",
                        rol="Adulto responsable",
                        nombre=resp_nombre.upper(),
                        correo=resp_correo,
                        telefono=resp_telefono,
                        direccion=resp_direccion.upper() if resp_direccion else None,
                        relacion=resp_relacion.upper() if resp_relacion else None,
                    )
                    db.session.add(responsable)
                    db.session.flush()
                    paciente.responsable_id = responsable.id
                else:
                    responsable.nombre = resp_nombre.upper()
                    responsable.correo = resp_correo
                    responsable.telefono = resp_telefono
                    responsable.direccion = resp_direccion.upper() if resp_direccion else None
                    responsable.relacion = resp_relacion.upper() if resp_relacion else None
                    responsable.username = resp_correo

            # ----- Actualizar paciente -----
            paciente.nombre = pac_nombre.upper()
            paciente.edad = pac_edad_int
            paciente.genero = pac_genero
            paciente.diagnostico = pac_diagnostico.upper() if pac_diagnostico else None
            paciente.estado = pac_estado.upper() if pac_estado else None
            paciente.cuarto = pac_cuarto.upper() if pac_cuarto else None
            paciente.fecha_ingreso = pac_fecha

            db.session.commit()

            # Volvemos al perfil del paciente (NO a la lista)
            return redirect(url_for("admin_bp.paciente_ver", paciente_id=paciente.id))

    return render_template(
        "portal_administrador/paciente_editar.html",
        paciente=paciente,
        responsable=responsable,
        error=error,
    )


@admin_bp.route("/pacientes/<int:paciente_id>/eliminar", methods=["GET", "POST"])
def pacientes_eliminar(paciente_id):
    """
    Elimina un paciente (sin pedir contraseña de admin, por simplicidad).
    """
    paciente = Paciente.query.get_or_404(paciente_id)

    if request.method == "POST":
        db.session.delete(paciente)
        db.session.commit()
        return redirect(url_for("admin_bp.pacientes_lista"))

    return render_template(
        "portal_administrador/pacientes_eliminar.html",
        paciente=paciente
    )


@admin_bp.route("/pacientes/<int:paciente_id>/estado")
def paciente_estado(paciente_id):
    """
    Muestra el estado detallado de un paciente (si quieres usarlo).
    """
    paciente = Paciente.query.get_or_404(paciente_id)
    return render_template(
        "portal_administrador/paciente_estado.html",
        paciente=paciente
    )


@admin_bp.route("/pacientes/reportes")
def pacientes_reportes():
    """
    Vista general de reportes de pacientes (placeholder).
    """
    pacientes = Paciente.query.all()
    return render_template(
        "portal_administrador/pacientes_reportes.html",
        pacientes=pacientes
    )


# ==========================================================
# ADULTOS RESPONSABLES
# (alta combinada familiar + paciente)
# ==========================================================

@admin_bp.route("/responsables")
def responsables_lista():
    """
    Lista de todos los adultos responsables (familiares).
    """
    responsables = Usuario.query.filter_by(rol="Adulto responsable").all()
    return render_template(
        "portal_administrador/responsables_lista.html",
        responsables=responsables
    )

@admin_bp.route("/responsables/nuevo", methods=["GET", "POST"])
def responsables_nuevo():
    """
    Registra en una sola acción:
      - Adulto responsable (familiar)
      - Paciente asociado a ese responsable.
    """
    error = None

    if request.method == "POST":
        # --------- Datos del responsable ----------
        resp_nombre = request.form.get("resp_nombre", "").strip()
        resp_correo = request.form.get("resp_correo", "").strip()
        resp_telefono = request.form.get("resp_telefono", "").strip()
        resp_direccion = request.form.get("resp_direccion", "").strip()
        resp_relacion = request.form.get("resp_relacion", "").strip()

        # --------- Datos del paciente -------------
        pac_nombre = request.form.get("pac_nombre", "").strip()
        pac_edad = request.form.get("pac_edad", "").strip()
        pac_genero = request.form.get("pac_genero", "").strip()
        pac_diagnostico = request.form.get("pac_diagnostico", "").strip()
        pac_estado = request.form.get("pac_estado", "").strip()
        pac_cuarto = request.form.get("pac_cuarto", "").strip()
        pac_fecha = request.form.get("pac_fecha", "").strip()

        # Validaciones básicas
        if not resp_nombre or not resp_correo or not pac_nombre:
            error = "Nombre y correo del responsable, y nombre del paciente son obligatorios."
        elif Usuario.query.filter_by(correo=resp_correo, rol="Adulto responsable").first():
            error = "Ya existe un adulto responsable con ese correo."

        # Edad numérica
        pac_edad_int = None
        if not error and pac_edad:
            try:
                pac_edad_int = int(pac_edad)
            except ValueError:
                error = "La edad del paciente debe ser un número entero."

        if not error:
            # Mayúsculas
            resp_nombre = resp_nombre.upper()
            resp_direccion = resp_direccion.upper() if resp_direccion else None
            resp_relacion = resp_relacion.upper() if resp_relacion else None

            pac_nombre = pac_nombre.upper()
            pac_diagnostico = pac_diagnostico.upper() if pac_diagnostico else None
            pac_estado = pac_estado.upper() if pac_estado else None
            pac_cuarto = pac_cuarto.upper() if pac_cuarto else None

            contrasena_temporal = "TEMPORAL123"

            # Adulto responsable
            responsable = Usuario(
                username=resp_correo,
                password=contrasena_temporal,
                rol="Adulto responsable",
                nombre=resp_nombre,
                correo=resp_correo,
                telefono=resp_telefono,
                direccion=resp_direccion,
                relacion=resp_relacion,
            )
            db.session.add(responsable)
            db.session.flush()

            # Paciente ligado
            paciente = Paciente(
                nombre=pac_nombre,
                edad=pac_edad_int,
                genero=pac_genero,
                diagnostico=pac_diagnostico,
                estado=pac_estado,
                cuarto=pac_cuarto,
                fecha_ingreso=pac_fecha,
                responsable_id=responsable.id,
            )
            db.session.add(paciente)

            db.session.commit()

            return redirect(url_for("admin_bp.pacientes_lista"))

    return render_template(
        "portal_administrador/responsables_form.html",
        error=error,
        responsable=None,
        modo="nuevo"
    )

@admin_bp.route("/responsables/<int:responsable_id>/editar", methods=["GET", "POST"])
def responsables_editar(responsable_id):
    """
    Editar datos personales de un adulto responsable.
    (Nombre, correo, teléfono, dirección, relación).
    """
    responsable = Usuario.query.get_or_404(responsable_id)

    if responsable.rol != "Adulto responsable":
        return redirect(url_for("admin_bp.responsables_lista"))

    error = None

    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        direccion = request.form.get("direccion", "").strip()
        telefono = request.form.get("telefono", "").strip()
        correo = request.form.get("correo", "").strip()
        relacion = request.form.get("relacion", "").strip()

        if not nombre or not correo:
            error = "Nombre y correo son obligatorios."
        elif correo != responsable.correo and Usuario.query.filter_by(correo=correo, rol="Adulto responsable").first():
            error = "Ya existe otro adulto responsable con ese correo."
        else:
            responsable.nombre = nombre.upper()
            responsable.direccion = direccion.upper() if direccion else None
            responsable.telefono = telefono
            responsable.correo = correo
            responsable.relacion = relacion.upper() if relacion else None
            responsable.username = correo  # opcional

            db.session.commit()
            return redirect(url_for("admin_bp.responsables_lista"))

    return render_template(
        "portal_administrador/responsables_form.html",
        error=error,
        responsable=responsable,
        modo="editar"
    )

@admin_bp.route("/responsables/<int:responsable_id>/eliminar", methods=["GET", "POST"])
def responsables_eliminar(responsable_id):
    """
    Elimina a un adulto responsable.
    """
    responsable = Usuario.query.get_or_404(responsable_id)

    if responsable.rol != "Adulto responsable":
        return redirect(url_for("admin_bp.responsables_lista"))

    if request.method == "POST":
        db.session.delete(responsable)
        db.session.commit()
        return redirect(url_for("admin_bp.responsables_lista"))

    return render_template(
        "portal_administrador/responsables_eliminar.html",
        responsable=responsable
    )


# ==========================================================
# TURNOS (GENERAL)
# ==========================================================

@admin_bp.route("/turnos/semana")
def turnos_semana():
    """
    Ruta mínima para ver los turnos de la semana (historial general).
    """
    turnos = []  # placeholder
    return render_template(
        "portal_administrador/turnos_historial.html",
        turnos=turnos
    )

# ==========================================================
# FARMACIA / CATÁLOGO DE MEDICAMENTOS
# ==========================================================

@admin_bp.route("/farmacia")
def farmacia_lista():
    """
    Lista de medicamentos en farmacia (solo admin).
    """
    medicamentos = Medicamento.query.order_by(Medicamento.nombre).all()
    return render_template(
        "portal_administrador/farmacia_lista.html",
        medicamentos=medicamentos
    )


@admin_bp.route("/farmacia/nuevo", methods=["GET", "POST"])
def farmacia_nuevo():
    """
    Registrar un nuevo medicamento en el catálogo.
    """
    error = None

    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        presentacion = request.form.get("presentacion", "").strip()
        stock = request.form.get("stock", "").strip()

        if not nombre or not presentacion:
            error = "El nombre y la presentación son obligatorios."
        else:
            stock_int = 0
            if stock:
                try:
                    stock_int = int(stock)
                    if stock_int < 0:
                        error = "La cantidad en stock no puede ser negativa."
                except ValueError:
                    error = "La cantidad en stock debe ser un número entero."

        if not error:
            nuevo = Medicamento(
                nombre=nombre.upper(),
                presentacion=presentacion.upper(),
                stock=stock_int
            )
            db.session.add(nuevo)
            db.session.commit()
            return redirect(url_for("admin_bp.farmacia_lista"))

    return render_template(
        "portal_administrador/farmacia_form.html",
        error=error,
        medicamento=None,
        modo="nuevo"
    )


@admin_bp.route("/farmacia/<int:medicamento_id>/editar", methods=["GET", "POST"])
def farmacia_editar(medicamento_id):
    """
    Editar datos de un medicamento (nombre, presentación, stock).
    """
    medicamento = Medicamento.query.get_or_404(medicamento_id)
    error = None

    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        presentacion = request.form.get("presentacion", "").strip()
        stock = request.form.get("stock", "").strip()

        if not nombre or not presentacion:
            error = "El nombre y la presentación son obligatorios."
        else:
            stock_int = medicamento.stock or 0
            if stock:
                try:
                    stock_int = int(stock)
                    if stock_int < 0:
                        error = "La cantidad en stock no puede ser negativa."
                except ValueError:
                    error = "La cantidad en stock debe ser un número entero."

        if not error:
            medicamento.nombre = nombre.upper()
            medicamento.presentacion = presentacion.upper()
            medicamento.stock = stock_int

            db.session.commit()
            return redirect(url_for("admin_bp.farmacia_lista"))

    return render_template(
        "portal_administrador/farmacia_form.html",
        error=error,
        medicamento=medicamento,
        modo="editar"
    )


@admin_bp.route("/farmacia/<int:medicamento_id>/eliminar", methods=["GET", "POST"])
def farmacia_eliminar(medicamento_id):
    """
    Eliminar un medicamento del catálogo.
    """
    medicamento = Medicamento.query.get_or_404(medicamento_id)

    if request.method == "POST":
        db.session.delete(medicamento)
        db.session.commit()
        return redirect(url_for("admin_bp.farmacia_lista"))

    return render_template(
        "portal_administrador/farmacia_eliminar.html",
        medicamento=medicamento
    )
