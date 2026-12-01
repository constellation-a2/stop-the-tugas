"""Page routes for server-rendered frontend templates."""

from flask import Blueprint, render_template

pages_bp = Blueprint("pages", __name__)


@pages_bp.get("/kalender")
@pages_bp.get("/kalender.html")
def kalender():
    """Render the calendar page."""
    return render_template("kalender.html")


@pages_bp.get("/materi")
@pages_bp.get("/materials.html")
def materi():
    """Render the materials page."""
    return render_template("materials.html")
