"""Plazos admitidos y ubicación de cada experimento."""

HORIZONS = (24, 48, 72)


def subfolder(horizon):
    if horizon not in HORIZONS:
        raise ValueError("Horizonte no validado")
    # Mantener las rutas originales del primer experimento.
    return "" if horizon == 24 else f"h{horizon}"
