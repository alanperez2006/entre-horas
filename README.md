# Entre Horas

¿Cuánto se acercó el pronóstico a la temperatura registrada en el aeropuerto Jorge Chávez? Entre Horas compara por hora los pronósticos de Open-Meteo con los informes meteorológicos de la estación SPJC, en el Callao. La interfaz Atlas costero está hecha en Next.js y React.

- **Comparar** permite elegir un día y una anticipación de 24, 48 o 72 horas. Usa el puntero, el tacto o las flechas del teclado para elegir una hora. El detalle y el historial muestran el error con signo, y el comportamiento diario cuenta las horas por encima, por debajo y coincidentes para el plazo seleccionado. El resumen de precisión compara los tres plazos en el día elegido o los siete días que terminan en esa fecha.
- **Historial** muestra cómo cambió el pronóstico para esa hora entre los tres plazos. Al elegir uno se abre su curva diaria.
- **Metodología** explica de dónde provienen las series, qué representan y cómo se comparan.

## Datos

El proceso en Python consulta los [pronósticos archivados de Open-Meteo](https://open-meteo.com/en/docs/previous-runs-api) para la posición y altitud de [SPJC](https://mesonet.agron.iastate.edu/sites/site.php?network=PE__ASOS&station=SPJC) y las [observaciones de Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/request/download.phtml?network=PE__ASOS). Las series de Open-Meteo corresponden a anticipaciones fijas. La página identifica el punto de cuadrícula del modelo y el lugar de la medición.

Los registros se cruzan en hora local de Lima (UTC−5), en °C. Se excluyen del promedio los pares incompletos. La diferencia media absoluta es la suma de las diferencias absolutas dividida por las horas comparables. El error con signo es la temperatura pronosticada menos la observada. El error medio con signo (sesgo) es el promedio de estos valores y puede acercarse a cero cuando se compensan errores positivos y negativos. Las observaciones de SPJC se publican con precisión de grados enteros. Para comparar anticipaciones, el resumen de precisión toma únicamente las horas con datos de los tres pronósticos y la medición, pondera cada hora por igual y considera empate si las menores diferencias coinciden al redondear a dos decimales.

La primera actualización carga los últimos 30 días completos y el día en curso. Las siguientes conservan el historial, recuperan días omitidos y revisan la última semana. Hoy se muestran los pronósticos disponibles para las 24 horas y las mediciones publicadas hasta el momento. Las horas futuras quedan pendientes. El archivo `data/spjc.json` contiene una serie por plazo y otra de observaciones por fecha, con posiciones de 0 a 23. Cada actualización se escribe de forma atómica. Si un dato desaparece temporalmente, se conserva su último valor disponible. Las mediciones se publican según su disponibilidad en IEM y pueden llegar después de la hora programada.

## Histórico para el modelo predictivo

La [fase 1](historico/README.md) reúne los datos horarios de SPJC y los pronósticos de Open-Meteo de 2022 al 29 de diciembre de 2026. Incluye el corte por año, la cobertura mensual, el registro de incidencias y los comandos para reproducir la descarga. Este histórico es independiente de la actualización de la web.

## Desarrollo

Usa Node.js 22 o 24 y Python 3.12. La web incluye una muestra histórica real y se puede iniciar sin acceso a las fuentes meteorológicas.

```sh
npm ci
npm run dev
```

Abre http://localhost:3000. Para validar el procesamiento, descargar los datos recientes y generar la versión de producción, ejecuta lo siguiente.

```sh
python -m unittest discover -s tests
node --test tests/accuracy.test.mjs
python actualizar.py
npm run build
npm start
```

El flujo de GitHub Actions en `.github/workflows/temperaturas.yml` está programado cada hora, al minuto 05, en `main`. También se ejecuta cuando cambia el proceso de actualización en esa rama y se puede iniciar manualmente. Necesita permiso para escribir en esa rama. Cuando hay cambios, guarda solo el archivo de datos. El alojamiento debe generar una versión de producción tras cada actualización. La página abierta consulta periódicamente `/api/temperaturas` para recuperar los datos de la última versión publicada sin perder la selección de fecha y hora. La llegada de los informes de IEM y la ejecución programada pueden sufrir demoras.

## ETL original en SQL Server

`pipeline_sql.py` sigue disponible para consultar el pronóstico del día de Lima y actualizar temperatura, humedad y presión mediante `MERGE` en `LimaHourlyMetrics`. Requiere las dependencias de `requirements.txt`, ODBC Driver 17, SQL Server y la tabla existente. Acepta las variables `DB_SERVER`, `DB_NAME` y `DB_TRUSTED_CONNECTION`. El historial web de SPJC se puede generar de forma independiente.

## Créditos

Datos de [Open-Meteo](https://open-meteo.com/) bajo [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) y observaciones de [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/). Entre Horas alinea las horas, agrupa las series y calcula las diferencias. La imagen de portada es una recreación de la Costa Verde generada para el proyecto.
