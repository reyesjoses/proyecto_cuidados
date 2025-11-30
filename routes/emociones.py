from flask import Blueprint, render_template, request, redirect, url_for
from sqlalchemy import func
from models.emocion import Emocion
from models.db import db

# Blueprint para el catálogo de emociones
emociones_bp = Blueprint("emociones_bp", __name__, url_prefix="/emociones")

# ==========================================================
# LISTA + BUSCADOR
# ==========================================================

@emociones_bp.route("/")
def emociones_lista():
    """
    Lista de emociones con buscador por nombre / categoría / descripción.
    Solo accesible para el administrador (se enlaza desde su panel).
    """
    q = request.args.get("q", "", type=str).strip()
    consulta = Emocion.query

    if q:
        q_upper = q.upper()
        patron = f"%{q_upper}%"
        consulta = consulta.filter(
            func.upper(Emocion.nombre).like(patron) |
            func.upper(Emocion.categoria).like(patron) |
            func.upper(Emocion.descripcion).like(patron)
        )

    emociones = consulta.order_by(Emocion.nombre).all()

    return render_template(
        "portal_administrador/emociones_lista.html",
        emociones=emociones,
        q=q
    )

# ==========================================================
# NUEVA EMOCIÓN
# ==========================================================

@emociones_bp.route("/nueva", methods=["GET", "POST"])
def emociones_nueva():
    """
    Registrar una nueva emoción en el catálogo.
    """
    error = None

    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        categoria = request.form.get("categoria", "").strip()
        descripcion = request.form.get("descripcion", "").strip()
        nivel = request.form.get("nivel", "").strip()

        if not nombre:
            error = "El nombre de la emoción es obligatorio."
        else:
            nombre_upper = nombre.upper()

            # Evitar duplicados con el mismo nombre
            existente = Emocion.query.filter_by(nombre=nombre_upper).first()
            if existente:
                error = "Ya existe una emoción con ese nombre en el catálogo."

        if not error:
            emocion = Emocion(
                nombre=nombre_upper,
                categoria=categoria.upper() if categoria else None,
                descripcion=descripcion,
                nivel=nivel.upper() if nivel else None,
            )
            db.session.add(emocion)
            db.session.commit()
            return redirect(url_for("emociones_bp.emociones_lista"))

    return render_template(
        "portal_administrador/emociones_form.html",
        error=error,
        emocion=None,
        modo="nueva"
    )

# ==========================================================
# EDITAR EMOCIÓN
# ==========================================================

@emociones_bp.route("/<int:emocion_id>/editar", methods=["GET", "POST"])
def emociones_editar(emocion_id):
    """
    Editar una emoción existente.
    """
    emocion = Emocion.query.get_or_404(emocion_id)
    error = None

    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        categoria = request.form.get("categoria", "").strip()
        descripcion = request.form.get("descripcion", "").strip()
        nivel = request.form.get("nivel", "").strip()

        if not nombre:
            error = "El nombre de la emoción es obligatorio."
        else:
            nombre_upper = nombre.upper()
            # Verificar que no exista otra emoción con ese nombre
            q = Emocion.query.filter(Emocion.id != emocion.id,
                                     Emocion.nombre == nombre_upper)
            if q.first():
                error = "Ya existe otra emoción con ese nombre."

        if not error:
            emocion.nombre = nombre_upper
            emocion.categoria = categoria.upper() if categoria else None
            emocion.descripcion = descripcion
            emocion.nivel = nivel.upper() if nivel else None

            db.session.commit()
            return redirect(url_for("emociones_bp.emociones_lista"))

    return render_template(
        "portal_administrador/emociones_form.html",
        error=error,
        emocion=emocion,
        modo="editar"
    )

# ==========================================================
# ELIMINAR EMOCIÓN
# ==========================================================

@emociones_bp.route("/<int:emocion_id>/eliminar", methods=["GET", "POST"])
def emociones_eliminar(emocion_id):
    """
    Eliminar una emoción del catálogo.
    """
    emocion = Emocion.query.get_or_404(emocion_id)

    if request.method == "POST":
        db.session.delete(emocion)
        db.session.commit()
        return redirect(url_for("emociones_bp.emociones_lista"))

    return render_template(
        "portal_administrador/emociones_eliminar.html",
        emocion=emocion
    )
