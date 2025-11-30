from flask import Flask, render_template, request, redirect, url_for, session
from sqlalchemy import or_, text

from config import Config
from models.db import db
from models.usuario import Usuario
from models.medicamento import Medicamento
from models.emocion import Emocion
from models.tratamiento import Tratamiento, TratamientoMedicamento, DosisAdministrada
from models.reporte import limpiar_reportes_antiguos
from datetime import date  # si aún no lo tienes
from datetime import datetime
import threading
import time as time_mod
import json
from models.paciente import Paciente
from models.turno import Turno
from routes.farmacia import farmacia_bp
from routes.admin import admin_bp
from routes.cuidadores import cuidadores_bp
from routes.adulto_responsable import adulto_responsable_bp
from routes.emociones import emociones_bp

# ==========================================================
# Configuración básica de la app
# ==========================================================
app = Flask(__name__)
app.config.from_object(Config)

# Inicializar SQLAlchemy con la app
db.init_app(app)

# ==========================================================
# Precarga de medicamentos, para las pruebas 
# ==========================================================
def precargar_medicamentos():
    """
    Inserta un catálogo inicial de medicamentos SOLO si la tabla está vacía.
    El stock_inicial y el stock empiezan con el mismo valor.
    """
    if Medicamento.query.count() > 0:
        return

    base_meds = [
        # ANALGÉSICOS / ANTIPIRÉTICOS
        {"nombre": "PARACETAMOL", "presentacion": "CAJA CON 20 TABLETAS 500 MG", "stock": 200},
        {"nombre": "PARACETAMOL", "presentacion": "FRASCO 120 ML SUSPENSIÓN ORAL 120 MG/5 ML", "stock": 40},
        {"nombre": "IBUPROFENO", "presentacion": "CAJA CON 20 TABLETAS 400 MG", "stock": 150},
        {"nombre": "ÁCIDO ACETILSALICÍLICO", "presentacion": "CAJA CON 30 TABLETAS 100 MG", "stock": 120},

        # ANTIBIÓTICOS
        {"nombre": "AMOXICILINA", "presentacion": "CAJA CON 12 CÁPSULAS 500 MG", "stock": 120},
        {"nombre": "AMOXICILINA + ÁCIDO CLAVULÁNICO", "presentacion": "CAJA CON 14 TABLETAS 875/125 MG", "stock": 60},
        {"nombre": "CIPROFLOXACINO", "presentacion": "CAJA CON 10 TABLETAS 500 MG", "stock": 60},
        {"nombre": "TRIMETOPRIM + SULFAMETOXAZOL", "presentacion": "CAJA CON 10 TABLETAS 160/800 MG", "stock": 60},
        {"nombre": "NITROFURANTOÍNA", "presentacion": "CAJA CON 14 CÁPSULAS 100 MG", "stock": 50},
        {"nombre": "METRONIDAZOL", "presentacion": "CAJA CON 20 TABLETAS 500 MG", "stock": 80},

        # CARDIOVASCULARES
        {"nombre": "ENALAPRIL", "presentacion": "CAJA CON 30 TABLETAS 10 MG", "stock": 80},
        {"nombre": "AMLODIPINO", "presentacion": "CAJA CON 30 TABLETAS 5 MG", "stock": 80},
        {"nombre": "FUROSEMIDA", "presentacion": "CAJA CON 20 TABLETAS 40 MG", "stock": 80},
        {"nombre": "HIDROCLOROTIAZIDA", "presentacion": "CAJA CON 20 TABLETAS 25 MG", "stock": 80},
        {"nombre": "SIMVASTATINA", "presentacion": "CAJA CON 30 TABLETAS 20 MG", "stock": 100},

        # DIABETES
        {"nombre": "METFORMINA", "presentacion": "CAJA CON 30 TABLETAS 850 MG", "stock": 120},
        {"nombre": "GLIBENCLAMIDA", "presentacion": "CAJA CON 30 TABLETAS 5 MG", "stock": 80},
        {"nombre": "INSULINA SOLUBLE", "presentacion": "FRASCO 10 ML 100 UI/ML", "stock": 30},
        {"nombre": "INSULINA INTERMEDIA", "presentacion": "FRASCO 10 ML 100 UI/ML", "stock": 30},

        # RESPIRATORIO
        {"nombre": "SALBUTAMOL", "presentacion": "INHALADOR 100 MCG/DOSIS 200 DOSIS", "stock": 40},
        {"nombre": "BECLOMETASONA", "presentacion": "INHALADOR 250 MCG/DOSIS 200 DOSIS", "stock": 30},

        # DERMATOLÓGICOS / TÓPICOS
        {"nombre": "HIDROCORTISONA", "presentacion": "TUBO 30 G CREMA 1%", "stock": 30},
        {"nombre": "CLOTRIMAZOL", "presentacion": "TUBO 20 G CREMA 1%", "stock": 30},

        # OTROS
        {"nombre": "NISTATINA", "presentacion": "FRASCO 60 ML SUSPENSIÓN ORAL 100 000 UI/ML", "stock": 20},
        {"nombre": "SALES DE REHIDRATACIÓN ORAL", "presentacion": "SOBRE", "stock": 100},
    ]

    for datos in base_meds:
        s = datos["stock"]
        med = Medicamento(
            nombre=datos["nombre"],
            presentacion=datos["presentacion"],
            stock_inicial=s,
            stock=s,
        )
        db.session.add(med)

    db.session.commit()


# ==========================================================
# Precargar Emociones
# ==========================================================
def precargar_emociones():
    """
    Inserta un catálogo inicial de emociones SOLO si la tabla está vacía.
    Enfocado en emociones frecuentes en adultos mayores.
    """
    if Emocion.query.count() > 0:
        return

    base_emociones = [
        {"nombre": "TRISTEZA", "categoria": "NEGATIVA",
         "nivel": "MODERADA",
         "descripcion": "Se muestra desanimado, con llanto fácil o poco interés en actividades."},

        {"nombre": "ANSIEDAD", "categoria": "NEGATIVA",
         "nivel": "MODERADA",
         "descripcion": "Se observa inquieto, preocupado, con nerviosismo o tensión."},

        {"nombre": "MIEDO", "categoria": "NEGATIVA",
         "nivel": "MODERADA",
         "descripcion": "Expresa temor a caerse, a estar solo o a procedimientos médicos."},

        {"nombre": "SOLEDAD", "categoria": "NEGATIVA",
         "nivel": "MODERADA",
         "descripcion": "Refiere sentirse solo o con poca compañía, busca contacto afectivo."},

        {"nombre": "APATÍA", "categoria": "NEGATIVA",
         "nivel": "MODERADA",
         "descripcion": "Poca iniciativa, no participa en actividades que antes disfrutaba."},

        {"nombre": "IRRITABILIDAD", "categoria": "NEGATIVA",
         "nivel": "LEVE",
         "descripcion": "Se muestra molesto con facilidad, contesta de forma cortante."},

        {"nombre": "CONFUSIÓN", "categoria": "MIXTA",
         "nivel": "MODERADA",
         "descripcion": "Dificultad para orientarse en tiempo o lugar, respuestas incoherentes."},

        {"nombre": "DESORIENTACIÓN", "categoria": "MIXTA",
         "nivel": "SEVERA",
         "descripcion": "No reconoce personas, lugares o momento del día con claridad."},

        {"nombre": "ALEGRÍA", "categoria": "POSITIVA",
         "nivel": "LEVE",
         "descripcion": "Se muestra sonriente, participativo y expresa satisfacción."},

        {"nombre": "CALMA", "categoria": "POSITIVA",
         "nivel": "LEVE",
         "descripcion": "Se observa tranquilo, con buen contacto y sin signos de ansiedad."},

        {"nombre": "GRATITUD", "categoria": "POSITIVA",
         "nivel": "LEVE",
         "descripcion": "Expresa agradecimiento hacia el personal, familiares o compañeros."},

        {"nombre": "ESPERANZA", "categoria": "POSITIVA",
         "nivel": "LEVE",
         "descripcion": "Manifiesta expectativas positivas sobre su tratamiento o futuro."},

        {"nombre": "NOSTALGIA", "categoria": "NEUTRA",
         "nivel": "LEVE",
         "descripcion": "Habla frecuentemente de recuerdos del pasado con carga emocional."},
    ]

    for datos in base_emociones:
        emo = Emocion(
            nombre=datos["nombre"],
            categoria=datos["categoria"],
            nivel=datos.get("nivel"),
            descripcion=datos.get("descripcion"),
        )
        db.session.add(emo)

    db.session.commit()

# ==========================================================
#   Precargar usuarios
# ==========================================================

def precargar_cuidadores_y_pacientes():
    """
    Crea 10 cuidadores, 10 pacientes y turnos de hoy (mañana/tarde/noche)
    SOLO si aún no hay cuidadores ni pacientes registrados.
    """
    # Si ya hay cuidadores o pacientes, no hacemos nada
    if Usuario.query.filter_by(rol="Cuidador").count() > 0:
        return
    if Paciente.query.count() > 0:
        return

    # ----- Crear 10 cuidadores -----
    cuidadores = []
    for i in range(1, 11):
        c = Usuario(
            username=f"cuidador{i}",
            password="cuidador123",  # contraseña común para pruebas
            rol="Cuidador",
            nombre=f"CUIDADOR {i}",
            correo=f"cuidador{i}@envejecimientofeliz.com",
            telefono=f"555000{i:03d}",
            direccion=f"CALLE FICTICIA #{i}",
        )
        db.session.add(c)
        cuidadores.append(c)

    # ----- Crear 10 pacientes -----
    pacientes = []
    for i in range(1, 11):
        p = Paciente(
            nombre=f"PACIENTE {i}",
            edad=70 + (i % 10),
            genero="M" if i % 2 == 0 else "F",
            diagnostico="HIPERTENSIÓN ARTERIAL",
            estado="ESTABLE",
            cuarto=str(100 + i),
            fecha_ingreso=date.today().isoformat(),
        )
        db.session.add(p)
        pacientes.append(p)

    # Necesitamos IDs antes de crear turnos
    db.session.flush()

    # ----- Crear turnos de hoy (mañana/tarde/noche) -----
    tipos = ["MAÑANA", "TARDE", "NOCHE"]
    idx_c = 0

    for p in pacientes:
        for tipo in tipos:
            c = cuidadores[idx_c % len(cuidadores)]
            t = Turno(
                cuidador_id=c.id,
                paciente_id=p.id,
                fecha=date.today(),
                tipo=tipo,
            )
            db.session.add(t)
            idx_c += 1


# ==========================================================
# Crear tablas y usuarios de prueba
# ==========================================================
def crear_tablas_y_usuarios():
    with app.app_context():
        # 🔴 Para desarrollo: tirar TODO y volver a crear
        db.drop_all()
        db.create_all()

        # Asegurar tabla de alarmas y arrancar worker
        ensure_alarm_table()
        ensure_citas_table()
        start_alarm_worker()
        
        # Admin por defecto
        if not Usuario.query.filter_by(username="admin1").first():
            admin = Usuario(
                username="admin1",
                password="admin123",
                rol="Administrador",
                nombre="ADMINISTRADOR PRINCIPAL",
                correo="admin@envejecimientofeliz.com",
            )
            db.session.add(admin)

        # Precargar catálogos
        precargar_medicamentos()
        precargar_emociones()
        precargar_cuidadores_y_pacientes()

        # Limpiar reportes viejos por si acaso (aunque la BD es nueva)
        limpiar_reportes_antiguos()

        db.session.commit()

# ==========================================================
# Nuevas utilidades: tabla de alarmas y worker de notificaciones
# ==========================================================
def ensure_alarm_table():
	"""
	Crear tabla 'alarmas' mínima si no existe.
	Usamos SQL directo para no modificar modelos existentes.
	"""
	with app.app_context():
		# compatible con SQLite y otras DB simples
		sql = """
		CREATE TABLE IF NOT EXISTS alarmas (
			id INTEGER PRIMARY KEY AUTOINCREMENT,
			cuidador_id INTEGER,
			paciente_id INTEGER,
			medicamento_id INTEGER,
			hora TEXT,               -- formato "HH:MM"
			dias_semana TEXT,        -- CSV de 0..6 (0=Lunes)
			activo INTEGER DEFAULT 1,
			mensaje TEXT
		)
		"""
		try:
			# usar text() para evitar la advertencia/errores en SQLAlchemy 1.4+
			db.engine.execute(text(sql))
		except Exception:
			# En algunos entornos SQLAlchemy nuevo necesita text(); intentamos con conexión raw
			conn = db.engine.raw_connection()
			cur = conn.cursor()
			cur.execute(sql)
			conn.commit()
			cur.close()
			conn.close()

def start_alarm_worker():
	"""
	Inicia un hilo en background que revisa alarmas cada minuto.
	La acción por defecto es imprimir en logs; puedes extenderla para crear DosisAdministrada,
	enviar notificaciones, etc.
	"""
	def worker():
		with app.app_context():
			while True:
				now = datetime.now()
				hora_actual = now.strftime("%H:%M")
				weekday_idx = str(now.weekday())  # 0=Lunes ... 6=Domingo

				try:
					rows = db.session.execute(
						text(
							"SELECT id, cuidador_id, paciente_id, medicamento_id, hora, dias_semana, mensaje "
							"FROM alarmas WHERE activo=1"
						)
					).fetchall()
				except Exception:
					# si falla la consulta no rompemos el worker
					rows = []

				for r in rows:
					# esperar 7 columnas: id, cuidador_id, paciente_id, medicamento_id, hora, dias_semana, mensaje
					try:
						aid, cuid_id, pac_id, med_id, hora, dias, mensaje = r
					except Exception:
						# fallback robusto por índices si Row no se desempaqueta directamente
						try:
							aid = r[0]; cuid_id = r[1]; pac_id = r[2]; med_id = r[3]; hora = r[4]; dias = r[5]; mensaje = r[6]
						except Exception:
							# no podemos procesar esta fila, la saltamos
							continue

					if not hora:
						continue

					# dias puede ser None o cadena CSV; si vacío -> todos los días
					if dias is None or str(dias).strip() == "":
						ok_dia = True
					else:
						lista = [s.strip() for s in str(dias).split(",") if s.strip() != ""]
						ok_dia = weekday_idx in lista

					if ok_dia and hora == hora_actual:
						# Acción al disparar alarma: por ahora loggear
						print(
							f"[ALARMA DISPARADA] alarma_id={aid} cuidador={cuid_id} paciente={pac_id} "
							f"medicamento={med_id} hora={hora} mensaje={mensaje}"
						)
						# Aquí puedes:
						# - crear un registro DosisAdministrada
						# - enviar una notificación (correo, push)
						# - marcar la alarma como desactivada si es one-shot
						# Ejemplo opcional (comentado):
						# try:
						#     dosis = DosisAdministrada(paciente_id=pac_id, medicamento_id=med_id,
						#                               fecha_hora=datetime.now(), observacion="Alarma automática")
						#     db.session.add(dosis)
						#     db.session.commit()
						# except Exception:
						#     db.session.rollback()

				# esperar hasta el siguiente minuto (simple)
				time_mod.sleep(60)

	thread = threading.Thread(target=worker, daemon=True)
	thread.start()

# ----------------------------------------------------------
# Nueva: tabla de citas (solicitudes)
# ----------------------------------------------------------
def ensure_citas_table():
    """
    Crea tabla 'citas' si no existe. Campos mínimos para auditoría.
    """
    with app.app_context():
        sql = """
        CREATE TABLE IF NOT EXISTS citas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre_responsable TEXT,
            correo TEXT,
            nombre_paciente TEXT,
            fecha TEXT,         -- YYYY-MM-DD
            hora TEXT,          -- HH:MM
            creado_at TEXT,
            estado TEXT DEFAULT 'PENDIENTE'
        )
        """
        try:
            db.engine.execute(text(sql))
        except Exception:
            conn = db.engine.raw_connection()
            cur = conn.cursor()
            cur.execute(sql)
            conn.commit()
            cur.close()
            conn.close()

# ----------------------------------------------------------
# Endpoint que procesa la solicitud de cita desde la plantilla
# Usamos endpoint explícito igual que en la plantilla:
# url_for('adulto_responsable_bp.cita') -> este endpoint
# ----------------------------------------------------------
@app.route("/solicitar_cita", methods=["GET", "POST"], endpoint="solicitar_cita")
def procesar_cita():
    error = None
    mensaje = None

    if request.method == "POST":
        nombre_responsable = (request.form.get("nombre_responsable") or "").strip()
        correo = (request.form.get("correo") or "").strip()
        nombre_paciente = (request.form.get("nombre_paciente") or "").strip()
        fecha = (request.form.get("fecha") or "").strip()
        hora = (request.form.get("hora") or "").strip()

        # validaciones mínimas
        if not nombre_responsable or not correo or not nombre_paciente or not fecha or not hora:
            error = "Todos los campos son obligatorios."
        else:
            # normalizar fecha y hora (intentos simples)
            try:
                # aceptar formatos comunes; si falla, dejar como enviado
                _ = datetime.strptime(fecha, "%Y-%m-%d")
            except Exception:
                error = "Fecha con formato inválido. Use YYYY-MM-DD."
            if not error:
                # normalizar hora a HH:MM si posible
                try:
                    parsed = None
                    try:
                        parsed = datetime.strptime(hora, "%H:%M").time()
                    except Exception:
                        parsed = datetime.strptime(hora, "%I:%M %p").time()
                    hora = parsed.strftime("%H:%M")
                except Exception:
                    # si no se pudo parsear, permitir guardarla tal cual pero avisar
                    pass

        if not error:
            try:
                ahora = datetime.now().isoformat()
                db.session.execute(
                    text(
                        "INSERT INTO citas (nombre_responsable, correo, nombre_paciente, fecha, hora, creado_at, estado) "
                        "VALUES (:nr, :c, :np, :f, :h, :ca, :est)"
                    ),
                    {"nr": nombre_responsable, "c": correo, "np": nombre_paciente, "f": fecha, "h": hora, "ca": ahora, "est": "PENDIENTE"}
                )
                db.session.commit()
                mensaje = "Tu cita fue registrada correctamente. Te contactaremos para confirmar."
                # devolver template de cita con mensaje de éxito
                return render_template("portal_familiar/cita.html", mensaje=mensaje, error=None)
            except Exception as e:
                db.session.rollback()
                print(f"[ERROR] al guardar cita: {e}")
                error = "No se pudo registrar la cita. Intenta más tarde."

    # GET o error: delegar a la plantilla (mantener comportamiento existente)
    return render_template("portal_familiar/cita.html", mensaje=mensaje, error=error)

# ----------------------------------------------------------
# Vista para que el Administrador vea las citas registradas
# ----------------------------------------------------------
@app.route("/admin/citas")
def admin_citas_list():
    if "usuario_id" not in session or session.get("usuario_rol") != "Administrador":
        return redirect(url_for("login"))

    try:
        rows = db.session.execute(
            text("SELECT id, nombre_responsable, correo, nombre_paciente, fecha, hora, creado_at, estado FROM citas ORDER BY creado_at DESC")
        ).fetchall()
    except Exception:
        rows = []

    return render_template("admin/citas_list.html", citas=rows)


# ==========================================================
# Rutas para que los cuidadores administren sus alarmas
# ==========================================================
@app.route("/cuidadores/alarms")
def cuidadores_alarms_list():
	# solo cuidadores autenticados
	if "usuario_id" not in session or session.get("usuario_rol") != "Cuidador":
		return redirect(url_for("login"))

	cuid_id = session["usuario_id"]
	rows = []
	try:
		rows = db.session.execute(
			text(
				"SELECT id, paciente_id, medicamento_id, hora, dias_semana, activo, mensaje "
				"FROM alarmas WHERE cuidador_id = :cid ORDER BY id DESC"
			),
			{"cid": cuid_id}
		).fetchall()
	except Exception:
		rows = []

	# renderizar plantilla (crea portal_cuidadores/alarms_list.html)
	return render_template("portal_cuidadores/alarms_list.html", alarmas=rows)


@app.route("/cuidadores/alarms/nuevo", methods=["GET", "POST"])
def cuidadores_alarms_nuevo():
	if "usuario_id" not in session or session.get("usuario_rol") != "Cuidador":
		return redirect(url_for("login"))

	error = None
	alarma = None

	# Si se pidió editar (GET ?alarm_id=...), cargamos la alarma para prellenar el formulario
	alarm_id_q = request.args.get("alarm_id")
	if alarm_id_q:
		try:
			cuid_id_q = session["usuario_id"]
			fila = db.session.execute(
				text(
					"SELECT id, paciente_id, medicamento_id, hora, dias_semana, activo, mensaje "
					"FROM alarmas WHERE id=:id AND cuidador_id=:cid"
				),
				{"id": int(alarm_id_q), "cid": cuid_id_q}
			).fetchone()
			if fila:
				alarma = dict(fila)
		except Exception:
			alarma = None

	if request.method == "POST":
		cuid_id = session["usuario_id"]
		# permitir editar: alarm_id enviado como hidden
		alarm_id = request.form.get("alarm_id") or None

		paciente_id = request.form.get("paciente_id") or None
		medicamento_id = request.form.get("medicamento_id") or None
		# soportar hora en dos campos HH/MM o campo antiguo "hora"
		hora_hh = request.form.get("hora_hh", "").strip()
		hora_mm = request.form.get("hora_mm", "").strip()
		hora = request.form.get("hora", "").strip()  # compatibilidad
		dias = request.form.get("dias_semana", "").strip()  # CSV "0,1,2" (0=Lun)
		mensaje = request.form.get("mensaje", "").strip()

		# validaciones mínimas
		if not ( (hora_hh != "") or (hora and hora.strip() != "") ):
			error = "La hora de la alarma es obligatoria (HH y MM)."

		# formato de hora: si se usan campos separados, validarlos; si no, intentar parsear campo "hora"
		if not error:
			if hora_hh != "":
				# validar hh/mm numéricos y rangos (adjust automático si > límites)
				try:
					hh = int(hora_hh)
				except Exception:
					error = "Hora (HH) debe ser número entre 0 y 23."
				if not error:
					# si es mayor a 23 lo forzamos a 23 (requerimiento)
					if hh > 23:
						hh = 23
					if hh < 0:
						error = "Hora (HH) debe estar entre 0 y 23."
				# minutos opcional o 0 por defecto
				if not error:
					if hora_mm == "":
						mm = 0
					else:
						try:
							mm = int(hora_mm)
						except Exception:
							error = "Minutos (MM) debe ser número entre 0 y 59."
					if not error:
						# si minutos >59 lo forzamos a 59
						if mm > 59:
							mm = 59
						if mm < 0:
							error = "Minutos (MM) debe estar entre 0 y 59."
				# normalizar
				if not error:
					hora = f"{hh:02d}:{mm:02d}"
			else:
				# compatibilidad: acepta "HH:MM" o "HH:MM AM/PM"
				hora_valida = None
				hora_str = hora.strip()
				try:
					hora_valida = datetime.strptime(hora_str, "%H:%M").time()
				except Exception:
					try:
						hora_valida = datetime.strptime(hora_str, "%I:%M %p").time()
					except Exception:
						error = "Formato de hora inválido. Usa HH y MM separados o HH:MM / HH:MM AM/PM."
				if hora_valida and not error:
					hora = hora_valida.strftime("%H:%M")

		# convertir IDs vacíos a None y a int cuando corresponda
		if not error:
			try:
				paciente_id = int(paciente_id) if paciente_id not in (None, "", "None") else None
			except Exception:
				paciente_id = None
			try:
				medicamento_id = int(medicamento_id) if medicamento_id not in (None, "", "None") else None
			except Exception:
				medicamento_id = None

		if not error:
			try:
				# Si se indicó alarm_id -> actualizar; si no -> insertar nuevo
				if alarm_id:
					# verificar que el cuidador dueño coincide y ejecutar UPDATE
					db.session.execute(
						text(
							"UPDATE alarmas SET paciente_id=:p, medicamento_id=:m, hora=:h, dias_semana=:d, mensaje=:msg, activo=:a "
							"WHERE id=:id AND cuidador_id=:cid"
						),
						{"p": paciente_id, "m": medicamento_id, "h": hora, "d": dias or None, "msg": mensaje, "a": 1 if request.form.get("activo") == "1" else 0, "id": int(alarm_id), "cid": cuid_id}
					)
				else:
					db.session.execute(
						text(
							"INSERT INTO alarmas (cuidador_id, paciente_id, medicamento_id, hora, dias_semana, mensaje, activo) "
							"VALUES (:c, :p, :m, :h, :d, :msg, :a)"
						),
						{"c": cuid_id, "p": paciente_id, "m": medicamento_id, "h": hora, "d": dias or None, "msg": mensaje, "a": 1 if request.form.get("activo") == "1" else 0}
					)
				db.session.commit()
				return redirect(url_for("cuidadores_alarms_list"))
			except Exception as e:
				db.session.rollback()
				print(f"[ERROR] al guardar/actualizar alarma: {e}")
				error = "No se pudo guardar la alarma. Revisa los logs del servidor."

	# necesitarás una plantilla portal_cuidadores/alarms_form.html
	# pasar listado de pacientes/medicamentos para el <select> si quieres
	pacientes = Paciente.query.all()[:200]
	medicamentos = Medicamento.query.all()[:200]

	# Construir form_values para pre‑llenar el formulario:
	form_values = {
		"paciente_id": None,
		"medicamento_id": None,
		"hora_hh": "",
		"hora_mm": "",
		"dias_semana": "",
		"mensaje": "",
		"activo": 1,
		"alarm_id": None,
	}

	# Si vinimos por POST y hubo datos (incluso con error), usamos los valores enviados
	if request.method == "POST":
		# los nombres usados en el POST pueden venir de arriba en la función
		# si no existen (por flujo distinto), los extraemos aquí de forma segura
		form_values["paciente_id"] = request.form.get("paciente_id") or None
		form_values["medicamento_id"] = request.form.get("medicamento_id") or None
		# priorizar campos separados HH/MM
		hh = request.form.get("hora_hh", "").strip()
		mm = request.form.get("hora_mm", "").strip()
		if hh != "":
			form_values["hora_hh"] = hh
			form_values["hora_mm"] = mm if mm != "" else "00"
		else:
			# fallback al campo "hora" si se usó
			h = request.form.get("hora", "").strip()
			if h:
				try:
					parts = h.split(":")
					form_values["hora_hh"] = parts[0].zfill(2)
					form_values["hora_mm"] = parts[1].zfill(2) if len(parts) > 1 else "00"
				except Exception:
					form_values["hora_hh"] = ""
					form_values["hora_mm"] = ""
		form_values["dias_semana"] = request.form.get("dias_semana", "").strip()
		form_values["mensaje"] = request.form.get("mensaje", "").strip()
		form_values["activo"] = 1 if request.form.get("activo") == "1" else 0
		form_values["alarm_id"] = request.form.get("alarm_id") or None

	# Si venimos por GET con alarm_id (editar), usar los valores de la alarma consultada
	elif alarma:
		form_values["paciente_id"] = alarma.get("paciente_id")
		form_values["medicamento_id"] = alarma.get("medicamento_id")
		h = alarma.get("hora") or ""
		if h and ":" in h:
			parts = h.split(":")
			form_values["hora_hh"] = parts[0].zfill(2)
			form_values["hora_mm"] = parts[1].zfill(2) if len(parts) > 1 else "00"
		form_values["dias_semana"] = alarma.get("dias_semana") or ""
		form_values["mensaje"] = alarma.get("mensaje") or ""
		form_values["activo"] = 1 if alarma.get("activo") else 0
		form_values["alarm_id"] = alarma.get("id")

	# Renderizar pasando form_values
	return render_template(
		"portal_cuidadores/alarms_form.html",
		error=error,
		pacientes=pacientes,
		medicamentos=medicamentos,
		alarma=alarma,
		form_values=form_values
	)


@app.route("/cuidadores/alarms/<int:alarm_id>/editar", methods=["GET", "POST"])
def cuidadores_alarms_editar(alarm_id):
	if "usuario_id" not in session or session.get("usuario_rol") != "Cuidador":
		return redirect(url_for("login"))

	cuid_id = session["usuario_id"]
	# obtener alarma
	alarma = None
	try:
		fila = db.session.execute(
			text(
				"SELECT id, paciente_id, medicamento_id, hora, dias_semana, activo, mensaje "
				"FROM alarmas WHERE id=:id AND cuidador_id=:cid"
			),
			{"id": alarm_id, "cid": cuid_id}
		).fetchone()
		if fila:
			# convertir a dict para que Jinja acceda de forma consistente: alarma['paciente_id']
			alarma = dict(fila)
	except Exception:
		alarma = None

	if not alarma:
		return redirect(url_for("cuidadores_alarms_list"))

	error = None
	if request.method == "POST":
		paciente_id = request.form.get("paciente_id") or None
		medicamento_id = request.form.get("medicamento_id") or None
		# soportar campos separados HH/MM o campo antiguo "hora"
		hora_hh = request.form.get("hora_hh", "").strip()
		hora_mm = request.form.get("hora_mm", "").strip()
		hora = request.form.get("hora", "").strip()
		dias = request.form.get("dias_semana", "").strip()
		mensaje = request.form.get("mensaje", "").strip()
		activo = 1 if request.form.get("activo") == "1" else 0

		# validaciones mínimas
		if not ( (hora_hh != "") or (hora and hora.strip() != "") ):
			error = "La hora de la alarma es obligatoria (HH y MM)."

		if not error:
			if hora_hh != "":
				try:
					hh = int(hora_hh)
				except Exception:
					error = "Hora (HH) debe ser número entre 0 y 23."
				if not error:
					# forzar >23 a 23
					if hh > 23:
						hh = 23
					if hh < 0:
						error = "Hora (HH) debe estar entre 0 y 23."
				if not error:
					if hora_mm == "":
						mm = 0
					else:
						try:
							mm = int(hora_mm)
						except Exception:
							error = "Minutos (MM) debe ser número entre 0 y 59."
					if not error:
						# forzar >59 a 59
						if mm > 59:
							mm = 59
						if mm < 0:
							error = "Minutos (MM) debe estar entre 0 y 59."
				if not error:
					hora = f"{hh:02d}:{mm:02d}"
			else:
				hora_valida = None
				hora_str = hora.strip()
				try:
					hora_valida = datetime.strptime(hora_str, "%H:%M").time()
				except Exception:
					try:
						hora_valida = datetime.strptime(hora_str, "%I:%M %p").time()
					except Exception:
						error = "Formato de hora inválido. Usa HH y MM separados o HH:MM / HH:MM AM/PM."
				if hora_valida and not error:
					hora = hora_valida.strftime("%H:%M")

		# convertir IDs vacíos a None y a int cuando corresponda
		if not error:
			try:
				paciente_id = int(paciente_id) if paciente_id not in (None, "", "None") else None
			except Exception:
				paciente_id = None
			try:
				medicamento_id = int(medicamento_id) if medicamento_id not in (None, "", "None") else None
			except Exception:
				medicamento_id = None

		if not error:
			try:
				db.session.execute(
					text(
						"UPDATE alarmas SET paciente_id=:p, medicamento_id=:m, hora=:h, dias_semana=:d, mensaje=:msg, activo=:a "
						"WHERE id=:id AND cuidador_id=:cid"
					),
					{"p": paciente_id, "m": medicamento_id, "h": hora, "d": dias or None, "msg": mensaje, "a": activo, "id": alarm_id, "cid": cuid_id}
				)
				db.session.commit()
				return redirect(url_for("cuidadores_alarms_list"))
			except Exception as e:
				db.session.rollback()
				print(f"[ERROR] al actualizar alarma id={alarm_id}: {e}")
				error = "No se pudo actualizar la alarma. Revisa los logs del servidor."

	# al final de cuidadores_alarms_editar, antes de render_template:
	pacientes = Paciente.query.all()[:200]
	medicamentos = Medicamento.query.all()[:200]

	# Construir form_values para que la plantilla pueda pre‑llenar campos (igual que en 'nuevo')
	form_values = {
		"paciente_id": None,
		"medicamento_id": None,
		"hora_hh": "",
		"hora_mm": "",
		"dias_semana": "",
		"mensaje": "",
		"activo": 1,
		"alarm_id": None,
	}
	if alarma:
		form_values["paciente_id"] = alarma.get("paciente_id")
		form_values["medicamento_id"] = alarma.get("medicamento_id")
		h = alarma.get("hora") or ""
		if h and ":" in h:
			parts = h.split(":")
			form_values["hora_hh"] = parts[0].zfill(2)
			form_values["hora_mm"] = parts[1].zfill(2) if len(parts) > 1 else "00"
		form_values["dias_semana"] = alarma.get("dias_semana") or ""
		form_values["mensaje"] = alarma.get("mensaje") or ""
		form_values["activo"] = 1 if alarma.get("activo") else 0
		form_values["alarm_id"] = alarma.get("id")

	return render_template("portal_cuidadores/alarms_form.html",
	                       error=error,
	                       pacientes=pacientes,
	                       medicamentos=medicamentos,
	                       alarma=alarma,
	                       form_values=form_values)


@app.route("/cuidadores/alarms/<int:alarm_id>/eliminar", methods=["POST"])
def cuidadores_alarms_eliminar(alarm_id):
	if "usuario_id" not in session or session.get("usuario_rol") != "Cuidador":
		return redirect(url_for("login"))

	cuid_id = session["usuario_id"]
	try:
		# text() ya aplicado; mantener consistencia
		db.session.execute(text("DELETE FROM alarmas WHERE id=:id AND cuidador_id=:cid"), {"id": alarm_id, "cid": cuid_id})
		db.session.commit()
	except Exception:
		db.session.rollback()

	return redirect(url_for("cuidadores_alarms_list"))


# ==========================================================
# Rutas principales (sin blueprint)
# ==========================================================
@app.route("/")
def pagina_principal():
    return render_template("pagina_principal.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None

    if request.method == "POST":
        # Lo que escriba el usuario aquí puede ser usuario O correo
        usuario_o_correo = request.form.get("usuario", "").strip()
        password = request.form.get("password", "").strip()

        if not usuario_o_correo or not password:
            error = "Por favor ingresa usuario/correo y contraseña."
        else:
            # Buscar por username O por correo, y que coincida la contraseña
            usuario = Usuario.query.filter(
                Usuario.password == password,
                or_(
                    Usuario.username == usuario_o_correo,
                    Usuario.correo == usuario_o_correo
                )
            ).first()

            if usuario is None:
                error = "Usuario o contraseña incorrectos."
            else:
                # Guardar info mínima en sesión
                session["usuario_id"] = usuario.id
                session["usuario_nombre"] = usuario.nombre
                session["usuario_rol"] = usuario.rol

                # Redirigir según rol
                if usuario.rol == "Administrador":
                    return redirect(url_for("admin_bp.panel"))
                elif usuario.rol == "Cuidador":
                    return redirect(url_for("cuidadores_bp.inicio"))
                elif usuario.rol == "Adulto responsable":
                    # Ir directo al perfil de su familiar
                    return redirect(url_for("adulto_responsable_bp.mi_familiar"))

                # Si por alguna razón tiene otro rol, lo mandamos al inicio
                return redirect(url_for("pagina_principal"))

    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("pagina_principal"))


# ==========================================================
# Registro de Blueprints
# ==========================================================
app.register_blueprint(admin_bp)
app.register_blueprint(cuidadores_bp)
app.register_blueprint(adulto_responsable_bp)
app.register_blueprint(farmacia_bp)
app.register_blueprint(emociones_bp)


# ==========================================================
# Punto de entrada
# ==========================================================
if __name__ == "__main__":
    crear_tablas_y_usuarios()
    app.run(debug=True, host="0.0.0.0", port=5000)
