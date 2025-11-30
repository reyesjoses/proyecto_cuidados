from flask import Blueprint, render_template, request, redirect, url_for
from sqlalchemy import func
from models.medicamento import Medicamento
from models.db import db

# Blueprint para catálogos (farmacia, emociones, etc.)
catalogos_bp = Blueprint("catalogos_bp", __name__, url_prefix="/catalogos")

# ==========================================================
# FARMACIA / CATÁLOGO DE MEDICAMENTOS
# ==========================================================

@catalogos_bp.route("/farmacia")
def farmacia_lista():
    """
    Lista de medicamentos en farmacia, con buscador
    sin importar mayúsculas/minúsculas.
    """
    q = request.args.get("q", "", type=str).strip()
    consulta = Medicamento.query

    if q:
        q_upper = q.upper()
        patron = f"%{q_upper}%"
        consulta = consulta.filter(
            func.upper(Medicamento.nombre).like(patron) |
            func.upper(Medicamento.presentacion).like(patron)
        )

    medicamentos = consulta.order_by(Medicamento.nombre).all()

    return render_template(
        "portal_administrador/farmacia_lista.html",
        medicamentos=medicamentos,
        q=q
    )


@catalogos_bp.route("/farmacia/nuevo", methods=["GET", "POST"])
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
            return redirect(url_for("catalogos_bp.farmacia_lista"))

    return render_template(
        "portal_administrador/farmacia_form.html",
        error=error,
        medicamento=None,
        modo="nuevo"
    )


@catalogos_bp.route("/farmacia/<int:medicamento_id>/editar", methods=["GET", "POST"])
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
            return redirect(url_for("catalogos_bp.farmacia_lista"))

    return render_template(
        "portal_administrador/farmacia_form.html",
        error=error,
        medicamento=medicamento,
        modo="editar"
    )


@catalogos_bp.route("/farmacia/<int:medicamento_id>/eliminar", methods=["GET", "POST"])
def farmacia_eliminar(medicamento_id):
    """
    Eliminar un medicamento del catálogo.
    """
    medicamento = Medicamento.query.get_or_404(medicamento_id)

    if request.method == "POST":
        db.session.delete(medicamento)
        db.session.commit()
        return redirect(url_for("catalogos_bp.farmacia_lista"))

    return render_template(
        "portal_administrador/farmacia_eliminar.html",
        medicamento=medicamento
    )
