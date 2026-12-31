# Pronósticos en paralelo para SPJC

[Seguimiento de la prueba en vivo](../datos/incremental/sombra/README.md) · [Modelo de 24 h](../modelos/prueba_2026/) · [Modelo de 48 h](../modelos/h48/) · [Modelo de 72 h](../modelos/h72/)

La página pública conserva su fuente. La tarea horaria de AlanBot (GitHub: `AlanAPS`) ejecuta la prueba al terminar el procesamiento de `actualizar.py` y guarda los cambios en `datos/incremental/sombra/` con las demás actualizaciones. GitHub Actions queda como recuperación manual. Si la ingesta completa falla, no se emite. Si falla el análisis tras la ingesta, el flujo puede guardar los datos de la web y señalar el error.

## Qué se registra

1. Se toma la siguiente hora en punto de Lima y se suman 24, 48 y 72 h. Una ejecución el 30 de diciembre a las 13:40 apunta a las 14:00 del 31 de diciembre, del 1 de enero y del 2 de enero, respectivamente. La anticipación real está entre el plazo nominal y una hora más. Se descartan respuestas que llegan con menos margen del exigido.
2. Cada modelo utiliza la última medición de SPJC ya recibida con una, dos o tres horas de distancia a la hora de referencia. Si falta, se reintenta dentro de la hora. Se conserva el identificador del modelo, el vector de 36 entradas, la lectura, la recepción y la emisión. Cada modelo utiliza el orden de variables de su propio archivo JSON.
3. Cuando faltan referencias, una sola consulta a [Open-Meteo Forecast](https://open-meteo.com/en/docs) solicita la temperatura horaria en el mismo lugar, a 13 m de altitud, para las fechas objetivo. Se conserva la hora de registro de cada valor. Se desconoce cuándo empezó el cálculo del proveedor. La serie puede diferir del archivo Previous Runs de la web.
4. Cada plazo y fuente conserva la primera emisión por objetivo. Los intentos posteriores solo completan fuentes pendientes. Los archivos mensuales de 24 h mantienen su ubicación y admiten registros anteriores sin campo de horizonte. Los otros diarios se guardan bajo [h48](../datos/incremental/sombra/h48/) y [h72](../datos/incremental/sombra/h72/). Se usa el mes del objetivo.
5. La medición válida más reciente del [Jorge Chávez](https://mesonet.agron.iastate.edu/sites/site.php?network=PE__ASOS&station=SPJC) permite evaluar pares vencidos. Una corrección modifica la puntuación y conserva los pronósticos. Las horas perdidas no se reconstruyen.

## Cuándo se pueden comparar los plazos

Cada plazo conserva sus primeras 336 horas objetivo consecutivas y, después, una ventana móvil del mismo tamaño. El informe indica faltantes y compara el modelo con la lectura previa y con Open-Meteo. A partir de 24 pares señala si alguna referencia tiene menor error absoluto medio.

La ventana conjunta empieza en la más tardía de las primeras horas objetivo de los tres diarios y abarca 336 horas consecutivas. Una hora cuenta únicamente cuando hay seis pronósticos previos y una observación válida. El cálculo se repite sobre las últimas 336 horas una vez transcurrido el período inicial. Los huecos reducen la cobertura. No se sustituyen por ceros ni prolongan el período. No hay reentrenamiento ni cambio de fuente en la web.

## Fase 7.3 · Evaluación en vivo

Antes de recibir la primera medición se fija una regla provisional para revisar el reemplazo de Open-Meteo. El informe considera favorable la primera ventana conjunta solo si se cumplen todas las condiciones.

- Transcurrieron las 336 horas y llegó una observación válida de SPJC de la última hora o posterior.
- Hay al menos 303 horas comunes, el mínimo entero para cubrir el 90 % del período.
- El error absoluto medio de Entre Horas es estrictamente menor que el de Open-Meteo en cada plazo, calculado antes de redondear. Un empate deja el plazo pendiente de mejora.

La referencia es Open-Meteo Forecast capturado en vivo. El archivo Previous Runs de la portada puede contener otros valores. La última lectura del aeropuerto es una referencia adicional. La reducción del error se calcula restando el error absoluto medio local al de Open-Meteo. Se muestran también el sesgo y el porcentaje de errores de hasta un grado en las horas comunes.

El [CSV de auditoría](../datos/incremental/sombra/evaluacion.csv) contiene una fila por hora transcurrida del primer período conjunto. Comienza con la cabecera. Cada fila conserva la medición y las temperaturas disponibles en °C. Una fila marcada como `comparable` entra en las métricas. Las demás indican los datos faltantes, con `local` para Entre Horas, `meteo` para Open-Meteo, `ultima` para la lectura de referencia y `SPJC` para la medición objetivo. La cobertura provisional se calcula sobre las horas transcurridas. El recuento de horas con emisiones perdidas incluye objetivos futuros cuyo plazo de emisión ya venció y cuenta cada hora una sola vez.

El bot recalcula el informe y el CSV cuando llegan nuevas lecturas o correcciones. La ventana móvil es informativa. Una quincena favorable justifica revisar la fase 7.4 y no acredita el rendimiento en otras estaciones del año. El cambio de fuente requiere una decisión manual.

## Operación

- `python -m unittest discover -s tests` prueba la ejecución con la biblioteca estándar de Python 3.12 y datos temporales.
- `python -m sombra.seguimiento` utiliza la base SQLite de la fase 2 y escribe en el diario real. Usar un solo escritor. El bot ya lo ejecuta mediante `actualizar.py`.
- Para regenerar los árboles con el entorno de la fase 4 y sus artefactos, ejecutar `python -m modelos.exportar --horizonte 24` (o 48, 72). La prueba `python -m unittest modelos.test_portable modelos.test_h48 modelos.test_h72` compara los resultados con el modelo original para los tres márgenes del corte de 2026.

Temperaturas de [Open-Meteo](https://open-meteo.com/) bajo [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Observaciones de [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/). Entre Horas alinea los horarios y calcula los indicadores.
