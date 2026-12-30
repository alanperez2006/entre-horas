# Fase 1 · Histórico horario del aeropuerto Jorge Chávez

**43.723 temperaturas utilizables de 43.776 horas posibles (99,88 %)** entre el 1 de enero de 2022 y el 29 de diciembre de 2026, ambos inclusive. Hora de Lima, UTC−5. La ventana cierra al terminar el último día completo del corte. La unidad de análisis es una hora de SPJC, en el Callao.

El [resumen del corte](corte/resumen.json) y los archivos de cada año se pueden consultar sin ejecutar la descarga. Los datos de entrenamiento se mantienen separados de `data/spjc.json`, que alimenta la web.

| Año | Horas del periodo | Temperaturas aceptadas | Sin temperatura utilizable | Medición y tres pronósticos de la web |
|---|---:|---:|---:|---:|
| [2022](corte/SPJC-2022.csv.gz) | 8.760 | 8.728 | 32 | 8.728 |
| [2023](corte/SPJC-2023.csv.gz) | 8.760 | 8.756 | 4 | 8.703 |
| [2024](corte/SPJC-2024.csv.gz) | 8.784 | 8.780 | 4 | 8.293 |
| [2025](corte/SPJC-2025.csv.gz) | 8.760 | 8.754 | 6 | 8.754 |
| [2026 hasta el 29 dic.](corte/SPJC-2026.csv.gz) | 8.712 | 8.705 | 7 | 8.705 |
| **Total** | **43.776** | **43.723** | **53** | **43.183** |

La comparación a 24 horas tiene 43.231 pares. Al exigir los tres plazos quedan 43.183 horas (98,65 %). Esos conteos pueden bajar cuando se requieran observaciones históricas adicionales para predecir cada hora.

## Qué se recuperó

- [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/request/download.phtml?network=PE__ASOS) publica los informes de rutina de [SPJC](https://mesonet.agron.iastate.edu/sites/site.php?network=PE__ASOS&station=SPJC). Se usó el tipo 3 y se guardó el mensaje METAR de las incidencias. El proveedor realiza controles limitados. La validación local es una primera revisión, sin garantía de que todas las observaciones estén libres de errores.
- [Open-Meteo Previous Runs](https://open-meteo.com/en/docs/previous-runs-api) aporta la temperatura pronosticada para cada hora a 24, 48 y 72 h. Se consultó la configuración predeterminada que usa la web y, por separado, GFS Global. Coordenadas solicitadas −12,02329 y −77,10802, altitud 13 m. Las cuadrículas devueltas constan en el [registro de fuentes](corte/fuentes.json). Datos de Open-Meteo bajo [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), reorganizados por Entre Horas y cruzados con observaciones de SPJC.
- Los plazos indican la anticipación nominal respecto a la hora objetivo. El archivo no acredita la hora efectiva de publicación de cada pronóstico ni cuándo llegó cada observación. El registro de descarga solo fecha la extracción del histórico.
- Las dos series de pronósticos coinciden en las horas disponibles de 2022 y 2023 y difieren a partir de 2024. Evitar tratarlas como dos referencias independientes en todo el periodo. La configuración predeterminada puede cambiar de modelo a lo largo del tiempo.

## Calidad y variables

El [detalle mensual](corte/cobertura_mensual.csv) cuenta valores presentes de cada campo. El [registro de incidencias](corte/incidencias.csv) conserva los informes para revisión. El [inventario de huecos](corte/huecos.csv) delimita intervalos inclusivos por variable.

| Campo | Disponibles | Interpretación |
|---|---:|---|
| temperatura_c | 43.723 | Temperatura reportada en grados enteros. Rango aceptado en este corte de 13 a 31 °C. |
| rocio_c, humedad_pct | 43.723 cada uno | Punto de rocío en °C y humedad relativa en %. Pueden aportar información redundante con la temperatura. |
| viento_kt, direccion_deg | 43.722 y 42.976 | Velocidad en nudos y dirección en grados. La dirección se deja vacía ante calma o viento variable. |
| qnh_hpa | 43.726 | Ajuste altimétrico del grupo Q del METAR en hPa. Es distinto de la presión medida a nivel de la pista. |
| visibilidad_mi | 43.721 | Visibilidad en millas según IEM. El límite superior de reporte puede repetirse. |
| capa1, base1_ft | 32.940 y 32.357 | Código y altura de la primera capa en pies. Describen una capa, no un porcentaje de cobertura total. |
| cavok, viento_variable | 43.727 cada uno | Indicadores 0/1 derivados del mensaje. Un campo de nubes vacío puede acompañar a CAVOK. |
| meteo_24h_c, meteo_48h_c, meteo_72h_c | 43.284, 43.260 y 43.236 | Pronóstico de la configuración de Open-Meteo utilizada por la web, en °C. |
| gfs_24h_c, gfs_48h_c, gfs_72h_c | 43.284, 43.260 y 43.236 | Referencia GFS Global en °C, pedida explícitamente al mismo proveedor. |

Cada CSV contiene además la hora objetivo en Lima y UTC con su desplazamiento, y el estado de la observación. Las celdas sin valor permanecen vacías.

### Decisiones de depuración

- Se recibieron 43.737 informes. Cinco estaban fuera del minuto 00 y se apartaron sin redondear. Quedaron 44 horas sin informe en punto, otras cuatro con temperatura ausente en el campo de IEM y cinco con mensajes de más de una estación. Los 53 huecos permanecen en el calendario. La brecha de temperatura más larga duró diez horas el 10 de abril de 2022.
- Por precaución, se apartaron los cinco mensajes concatenados aunque algunos incluyen un primer informe legible. El 15 de diciembre de 2026 a las 05:00, la cabecera de SPJC va seguida de un informe de SPJJ con 12 °C. La versión de la web revisada contenía ese dato. Se excluye de este corte y se conserva la evidencia para la fase 2.
- Los identificadores, las fechas UTC y el campo de temperatura se contrastan con el texto del informe. Las reglas de revisión son específicas del proyecto. Se marca el viento fuera de 0 a 50 kt, el QNH fuera de 950 a 1.050 hPa y el ajuste de IEM fuera de 28 a 31 inHg. Las incidencias de presión o viento afectan al campo correspondiente. El QNH se obtiene directamente del grupo Q y permite evitar cuatro valores atípicos en la columna de ajuste altimétrico de IEM.
- Se excluyeron la presión al nivel del mar de IEM (sin datos en mslp) y la precipitación horaria (p01i siempre en cero, incluso con informes de llovizna). La temperatura del mar y la radiación quedan como fuentes externas por investigar si aportan valor.
- Ambas consultas de pronóstico presentan un hueco desde el 29 de diciembre de 2023 a las 19:00. La última hora ausente fue el 19, 20 y 21 de enero de 2024 a las 06:00 para los plazos de 24, 48 y 72 horas, respectivamente. Se mantienen los informes de la estación de ese intervalo.

## Uso en la siguiente fase

Para predecir la temperatura de mañana a las 15:00 con 24 horas de anticipación, solo se pueden usar datos disponibles hoy a las 15:00 o antes. Las columnas observadas de la propia fila objetivo sirven para verificar el resultado. Construir los predictores con fechas anteriores y contemplar el retraso de publicación. Conservar el calendario completo al calcular rezagos. Reservar un tramo final para pruebas cronológicas y comparar modelos sobre las mismas horas. En la recolección en vivo registrar por separado la hora objetivo, la emisión cuando conste y la primera recepción.

## Reproducción

Desde la raíz, con Python 3.12 y su biblioteca estándar, los siguientes comandos descargan las 15 respuestas anuales, preparan el corte y ejecutan las pruebas.

```sh
python -m historico.descargar
python -m historico.preparar
python -m unittest discover -s tests -v
```

Las respuestas originales se guardan en `datos/raw/`, fuera del control de versiones. Se pueden volver a descargar con `--renovar`. El archivo de fuentes conserva las consultas, fechas de obtención y hashes SHA-256. Si las fuentes corrigen su archivo, una descarga posterior puede cambiar los resultados. El resumen identifica la versión de cada CSV por el hash del contenido descomprimido. Las pruebas funcionan también sin red sobre el corte ya guardado. Revisar los cambios del resumen antes de sustituir la versión de referencia.
