import os
import logging
from datetime import datetime
import requests
import pyodbc
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

load_dotenv()

SERVER = os.getenv("DB_SERVER", "localhost")
DATABASE = os.getenv("DB_NAME", "EnvironmentalData")
TRUSTED_CONNECTION = os.getenv("DB_TRUSTED_CONNECTION", "yes")

API_URL = "https://api.open-meteo.com/v1/forecast?latitude=-12.0464&longitude=-77.0428&hourly=temperature_2m,relative_humidity_2m,surface_pressure&timezone=America%2FLima&forecast_days=1"


def get_db_connection():
    connection_string = (
        f"DRIVER={{ODBC Driver 17 for SQL Server}};"
        f"SERVER={SERVER};"
        f"DATABASE={DATABASE};"
        f"Trusted_Connection={TRUSTED_CONNECTION};"
    )
    return pyodbc.connect(connection_string)


def extract_data(url: str) -> dict:
    logging.info("Iniciando extracción de datos desde la API...")
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        logging.info("Extracción exitosa.")
        return response.json()
    except requests.exceptions.RequestException as e:
        logging.error(f"Error en extracción: {e}")
        raise


def transform_data(raw_data: dict) -> list[tuple]:
    logging.info("Transformando registros para modelo tabular...")
    
    hourly = raw_data.get("hourly", {})
    timestamps = hourly.get("time", [])
    temperatures = hourly.get("temperature_2m", [])
    humidities = hourly.get("relative_humidity_2m", [])
    pressures = hourly.get("surface_pressure", [])

    city = "Lima"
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

    except pyodbc.Error as ex:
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