from flask import Blueprint, render_template, request, redirect, url_for
from sqlalchemy import func
from models.medicamento import Medicamento
from models.db import db

# Blueprint exclusivo para Farmacia
farmacia_bp = Blueprint("farmacia_bp", __name__, url_prefix="/farmacia")

@farmacia_bp.route("/")
def farmacia_lista():
    """
    Lista de medicamentos en farmacia, con:
    - Buscador
    - Reporte de medicamentos usados (stock_inicial - stock)
    - Advertencia de stock bajo (< 10 piezas)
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

    usos = []
    bajo_stock = []

    for m in medicamentos:
        stock_actual = m.stock or 0
        stock_ini = m.stock_inicial or stock_actual
        usados = stock_ini - stock_actual

        if usados > 0:
            usos.append({
                "med": m,
                "usados": usados,
                "stock_inicial": stock_ini,
                "stock_actual": stock_actual,
            })

        if stock_actual < 10:
            bajo_stock.append(m)

    return render_template(
        "portal_administrador/farmacia_lista.html",
        medicamentos=medicamentos,
        q=q,
        usos=usos,
        bajo_stock=bajo_stock,
    )


@farmacia_bp.route("/nuevo", methods=["GET", "POST"])
def farmacia_nuevo():
    """
    Registrar un nuevo medicamento en el catálogo.
    El stock_inicial se iguala al stock capturado.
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
                stock=stock_int,
                stock_inicial=stock_int
            )
            db.session.add(nuevo)
            db.session.commit()
            return redirect(url_for("farmacia_bp.farmacia_lista"))

    return render_template(
        "portal_administrador/farmacia_form.html",
        error=error,
        medicamento=None,
        modo="nuevo"
    )


@farmacia_bp.route("/<int:medicamento_id>/editar", methods=["GET", "POST"])
def farmacia_editar(medicamento_id):
    """
    Editar datos de un medicamento (nombre, presentación, stock).
    Si el stock aumenta, se interpreta como reposición y se ajusta stock_inicial.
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
            stock_anterior = medicamento.stock or 0
            stock_ini_anterior = medicamento.stock_inicial or stock_anterior

            stock_int = stock_anterior
            if stock:
                try:
                    stock_int = int(stock)
                    if stock_int < 0:
                        error = "La cantidad en stock no puede ser negativa."
                except ValueError:
                    error = "La cantidad en stock debe ser un número entero."

        if not error:
            # Actualizar nombre y presentación en MAYÚSCULAS
            medicamento.nombre = nombre.upper()
            medicamento.presentacion = presentacion.upper()

            stock_anterior = medicamento.stock or 0
            stock_ini_anterior = medicamento.stock_inicial or stock_anterior

            # Si el stock sube, asumimos que se agregó nueva existencia
            if stock_int > stock_anterior:
                delta = stock_int - stock_anterior
                medicamento.stock_inicial = stock_ini_anterior + delta
            else:
                medicamento.stock_inicial = stock_ini_anterior

            medicamento.stock = stock_int

            db.session.commit()
            return redirect(url_for("farmacia_bp.farmacia_lista"))

    return render_template(
        "portal_administrador/farmacia_form.html",
        error=error,
        medicamento=medicamento,
        modo="editar"
    )


@farmacia_bp.route("/<int:medicamento_id>/eliminar", methods=["GET", "POST"])
def farmacia_eliminar(medicamento_id):
    """
    Eliminar un medicamento del catálogo.
    """
    medicamento = Medicamento.query.get_or_404(medicamento_id)

    if request.method == "POST":
        db.session.delete(medicamento)
        db.session.commit()
        return redirect(url_for("farmacia_bp.farmacia_lista"))

    return render_template(
        "portal_administrador/farmacia_eliminar.html",
        medicamento=medicamento
    )
