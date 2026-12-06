from __future__ import annotations

from datetime import datetime


def data_br(iso: str | None, com_hora: bool = False) -> str:
    """'2026-12-06T10:30:00' -> '06/12/2026' (ou '06/12/2026 10:30')."""
    if not iso:
        return "—"
    try:
        dt = datetime.fromisoformat(iso)
    except ValueError:
        return iso
    return dt.strftime("%d/%m/%Y %H:%M" if com_hora else "%d/%m/%Y")


def resumo(texto: str, limite: int = 90) -> str:
    plano = " ".join((texto or "").split())
    return plano if len(plano) <= limite else plano[: limite - 1] + "…"
