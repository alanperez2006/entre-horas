# Weather Data ETL Pipeline (Python & Microsoft SQL Server)

Pipeline ETL automatizado en Python para la ingesta, limpieza, estructuración y almacenamiento de métricas ambientales por hora provenientes de una API REST pública hacia una base de datos relacional en Microsoft SQL Server.

## Arquitectura del Pipeline

1. **Extracción (E):** Consumo de datos semiestructurados en formato JSON desde la API REST de Open-Meteo mediante peticiones HTTP validadas con `requests`.
2. **Transformación (T):** Desempaquetado del payload JSON, normalización de campos temporales a formato ISO (`datetime`), validación de valores nulos y estructuración en tuplas tipadas.
3. **Carga (L):** Inserción por lotes en Microsoft SQL Server mediante conexión ODBC (`pyodbc`). Se implementa la instrucción **T-SQL `MERGE`** para garantizar idempotencia en la clave compuesta `(City, MetricTimestamp)` y evitar duplicados.

## Stack Tecnológico

* **Lenguaje:** Python 3.x
* **Base de Datos:** Microsoft SQL Server
* **Librerías:** `requests`, `pyodbc`, `python-dotenv`
* **Herramientas:** Visual Studio Code, SSMS, Git

## Estructura del Repositorio

```text
├── .gitignore
├── pipeline_sql.py        # Script del flujo ETL
├── requirements.txt       # Dependencias del proyecto
└── README.md              # Documentación técnica