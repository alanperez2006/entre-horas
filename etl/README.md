# Fase 2 · Actualización y almacenamiento de SPJC

La fuente persistente está en Git. El [corte validado](../historico/corte/) cubre desde enero de 2022 hasta el 29 de diciembre de 2026. El [registro mensual](../datos/incremental/) conserva a partir de entonces cada dato nuevo y cada corrección. SQLite permite consultar ambos sin conectarse a una máquina externa. La base generada se excluye del repositorio.

## Operación

Desde la raíz, con Python 3.12 y su biblioteca estándar, se puede reconstruir la base local sin red.

```sh
python -m etl.almacen
```

Para actualizar la base y la vista web desde IEM y Open-Meteo, ejecutar `python actualizar.py`. La opción `--desde 2026-12-15` amplía la revisión hacia atrás para recuperar o verificar un tramo concreto. Las pruebas se ejecutan con `python -m unittest discover -s tests -v` y `node --test tests/accuracy.test.mjs`.

1. Se comprueban los hashes del histórico y la continuidad del calendario. Se reconstruyen las horas y sus revisiones en memoria.
2. Cada fuente vuelve a consultar la semana reciente, o desde su última fecha disponible si quedó más atrás. Se usan lotes de hasta 30 días y hasta tres intentos por lote. Se consultan los informes de rutina de SPJC, el pronóstico predeterminado de la web y la referencia GFS Global. Se comprueban la zona, las unidades, la cuadrícula y las series horarias.
3. Se apartan los informes fuera de hora, con cabecera incorrecta o con varias estaciones. Las copias idénticas se consolidan. Los duplicados contradictorios no reemplazan valores aceptados. Un informe mal atribuido retira la medición. Una demora o respuesta vacía conserva el último valor válido. Las observaciones posteriores al inicio de la ejecución quedan pendientes.
4. Se añaden únicamente los cambios al archivo JSONL del mes de recolección. Los archivos se sustituyen individualmente mediante escritura temporal y renombrado. Las nuevas versiones, el historial web y los cambios del mes se publican juntos en el commit del bot. SQLite se vuelve a generar localmente. Se debe ejecutar un único escritor por copia de trabajo.
5. Cada ejecución imprime un resumen JSON en el registro de Actions con hora de inicio, revisiones, última medición, cobertura del día e incidencias. Si una fuente falla, las demás pueden avanzar. El estado parcial devuelve código 2 y el flujo señala el error después de guardar los avances. Si todas fallan sin datos nuevos, no se sustituyen las salidas. Se puede usar la ejecución manual del flujo para reintentar. La recuperación de un hueco antiguo requiere revisar el periodo con `--desde` si ha salido de la ventana móvil.

## Tablas y vistas de datos/spjc.sqlite3

| Objeto | Contenido |
|---|---|
| horas | Calendario local con clave única, equivalente UTC, estado, mediciones y seis pronósticos. Las celdas ausentes son NULL. |
| observaciones | Variables de la estación según el [diccionario de la fase 1](../historico/README.md). QNH en hPa, viento en nudos y grados, temperatura en °C. |
| pronosticos | Una fila por fuente, hora objetivo y plazo disponible. La referencia nominal equivale al objetivo menos 24, 48 o 72 horas. |
| revisiones | Versiones recibidas tras el corte, con su hora UTC de recepción local, datos JSON y alertas. Los valores iniciales del corte siguen disponibles en los CSV. |
| ciclos_gfs | Una fila por inicio de ciclo y hora objetivo. Se conservan las primeras 97 horas del ciclo, desde la hora 0 hasta la 96 inclusive. |

```sql
SELECT substr(hora_lima, 1, 10) AS fecha,
       count(temperatura_c) AS medidas,
       count(meteo_24h_c) AS pronosticos_24h
FROM horas GROUP BY fecha ORDER BY fecha DESC LIMIT 7;
```

## Fechas y uso para entrenamiento

[Previous Runs](https://open-meteo.com/en/docs/previous-runs-api) proporciona plazos fijos. La hora efectiva de emisión no figura en esas respuestas, por lo que `emision_confirmada_utc` queda en NULL. El momento de recepción corresponde a esta ingesta y puede ser posterior a la primera disponibilidad en origen. Los datos de la fase 1 son retrospectivos.

Se capturan además ciclos de [Single Runs](https://open-meteo.com/en/docs/single-runs-api) con modelo `gfs_global`, inicio UTC explícito y fecha de recepción. Se comienza con el último ciclo de seis horas que tenga al menos seis horas de antigüedad. Si la descarga falla se reintenta en otra ejecución. Se recuperan hasta cuatro ciclos por ejecución, en orden. Para una simulación operativa filtrar por `recibido_utc` anterior o igual al momento de decisión. El inicio del cálculo meteorológico precede a su disponibilidad. Las tablas de últimas versiones por sí solas no demuestran qué se conocía en el pasado.

Los datos de los ciclos de GFS quedan separados de la referencia predeterminada que se muestra en la web. Datos de [Open-Meteo](https://open-meteo.com/) bajo [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) y de [IEM](https://mesonet.agron.iastate.edu/request/download.phtml?network=PE__ASOS), alineados y validados por Entre Horas.
