import os
import logging
from datetime import datetime
import json
from urllib.request import urlopen
from urllib.parse import urlencode

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

API_URL = "https://api.open-meteo.com/v1/forecast?" + urlencode({
    "latitude": -12.02329, "longitude": -77.10802, "elevation": 13,
    "hourly": "temperature_2m,relative_humidity_2m,surface_pressure",
    "timezone": "America/Lima", "forecast_days": 1,
})

def get_db_connection():
    import pyodbc
    from dotenv import load_dotenv

    load_dotenv()
    server = os.getenv("DB_SERVER", "localhost")
    database = os.getenv("DB_NAME", "EnvironmentalData")
    trusted = os.getenv("DB_TRUSTED_CONNECTION", "yes")
    connection_string = (
        f"DRIVER={{ODBC Driver 17 for SQL Server}};"
        f"SERVER={server};"
        f"DATABASE={database};"
        f"Trusted_Connection={trusted};"
    )
    return pyodbc.connect(connection_string)


def extract_data(url: str) -> dict:
    logging.info("Iniciando extracción de datos desde la API...")
    with urlopen(url, timeout=30) as response:
        return json.load(response)


def transform_data(raw_data: dict) -> list[tuple]:
    logging.info("Transformando registros para modelo tabular...")
    
    hourly = raw_data.get("hourly", {})
    timestamps = hourly.get("time", [])
    temperatures = hourly.get("temperature_2m", [])
    humidities = hourly.get("relative_humidity_2m", [])
    pressures = hourly.get("surface_pressure", [])

    if raw_data.get("utc_offset_seconds") != -18000 or len(timestamps) != 24 or len(set(timestamps)) != 24:
        raise ValueError("Se requiere un día completo en hora de Lima")
    units = raw_data["hourly_units"]
    if [units[k] for k in ("temperature_2m", "relative_humidity_2m", "surface_pressure")] != ["°C", "%", "hPa"]:
        raise ValueError("Unidades incompatibles para SQL Server")
    city = "Callao"
    country = "Peru"
    lat = float(raw_data.get("latitude"))
    lon = float(raw_data.get("longitude"))

    records = []
    for i in range(len(timestamps)):
        temp = temperatures[i] if i < len(temperatures) else None
        hum = humidities[i] if i < len(humidities) else None
        press = pressures[i] if i < len(pressures) else None

        if temp is None or hum is None:
            continue

        metric_time = datetime.fromisoformat(timestamps[i])
        
        records.append((
            city,
            country,
            lat,
            lon,
            metric_time,
            float(temp),
            float(hum),
            float(press) if press is not None else None
        ))

    logging.info(f"Transformación lista: {len(records)} filas preparadas.")
    return records


def load_data(records: list[tuple]) -> None:
    """Inserta o actualiza datos en SQL Server usando una instrucción MERGE idempotente."""
    logging.info("Cargando registros a SQL Server...")
    if not records:
        logging.warning("No hay registros para cargar.")
        return

    merge_query = """
    MERGE LimaHourlyMetrics AS target
    USING (VALUES (?, ?, ?, ?, ?, ?, ?, ?)) 
        AS source (City, Country, Latitude, Longitude, MetricTimestamp, TemperatureCelsius, RelativeHumidityPercent, SurfacePressureHpa)
    ON target.City = source.City AND target.MetricTimestamp = source.MetricTimestamp
    WHEN MATCHED THEN
        UPDATE SET 
            TemperatureCelsius = source.TemperatureCelsius,
            RelativeHumidityPercent = source.RelativeHumidityPercent,
            SurfacePressureHpa = source.SurfacePressureHpa,
            IngestedAt = SYSUTCDATETIME()
    WHEN NOT MATCHED THEN
        INSERT (City, Country, Latitude, Longitude, MetricTimestamp, TemperatureCelsius, RelativeHumidityPercent, SurfacePressureHpa)
        VALUES (source.City, source.Country, source.Latitude, source.Longitude, source.MetricTimestamp, source.TemperatureCelsius, source.RelativeHumidityPercent, source.SurfacePressureHpa);
    """

    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.executemany(merge_query, records)
        conn.commit()
        logging.info(f"Carga exitosa: {len(records)} registros procesados en SQL Server.")

    except Exception as ex:
        if conn:
            conn.rollback()
        logging.error(f"Error en base de datos: {ex}")
        raise
    finally:
        if conn:
            conn.close()


def run_pipeline():
    logging.info("--- INICIANDO PIPELINE ETL (SQL SERVER) ---")
    raw = extract_data(API_URL)
    transformed = transform_data(raw)
    load_data(transformed)
    logging.info("--- PIPELINE FINALIZADO ---")


if __name__ == "__main__":
    run_pipeline()