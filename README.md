# Entre Horas

¿Cuánto se acercó el pronóstico a la temperatura registrada en el aeropuerto Jorge Chávez? Entre Horas compara por hora los pronósticos de Open-Meteo con los informes meteorológicos de la estación SPJC, en el Callao. La interfaz Atlas costero está hecha en Next.js y React.

- **Comparar** permite elegir un día y una anticipación de 24, 48 o 72 horas. Usa el puntero, el tacto o las flechas del teclado para elegir una hora. El detalle y el historial muestran el error con signo, y el comportamiento diario cuenta las horas por encima, por debajo y coincidentes para el plazo seleccionado. El resumen de precisión compara los tres plazos en el día elegido o los siete días que terminan en esa fecha.
- **Historial** muestra cómo cambió el pronóstico para esa hora entre los tres plazos. Al elegir uno se abre su curva diaria.
- **Metodología** explica de dónde provienen las series, qué representan y cómo se comparan.

## Datos

El proceso en Python consulta los [pronósticos archivados de Open-Meteo](https://open-meteo.com/en/docs/previous-runs-api) para la posición y altitud de [SPJC](https://mesonet.agron.iastate.edu/sites/site.php?network=PE__ASOS&station=SPJC) y las [observaciones de Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/request/download.phtml?network=PE__ASOS). Las series de Open-Meteo corresponden a anticipaciones fijas. La página identifica el punto de cuadrícula del modelo y el lugar de la medición.

Los registros se cruzan en hora local de Lima (UTC−5), en °C. Se excluyen del promedio los pares incompletos. La diferencia media absoluta es la suma de las diferencias absolutas dividida por las horas comparables. El error con signo es la temperatura pronosticada menos la observada. El error medio con signo (sesgo) es el promedio de estos valores y puede acercarse a cero cuando se compensan errores positivos y negativos. Las observaciones de SPJC se publican con precisión de grados enteros. Para comparar anticipaciones, el resumen de precisión toma únicamente las horas con datos de los tres pronósticos y la medición, pondera cada hora por igual y considera empate si las menores diferencias coinciden al redondear a dos decimales.

El [proceso de actualización](etl/README.md) valida los METAR de SPJC, guarda revisiones incrementales, reconstruye una base SQLite para análisis y publica solo las series de temperatura en `data/spjc.json`. El histórico de entrenamiento y los ciclos identificados de GFS se mantienen fuera de la respuesta web. Se conserva la fecha de inicio del historial público existente. Las horas futuras y las observaciones descartadas quedan vacías.

## Histórico para el modelo predictivo

La [fase 1](historico/README.md) reúne los datos horarios de SPJC y los pronósticos de Open-Meteo de 2022 al 29 de diciembre de 2026. Incluye el corte por año, la cobertura mensual, el registro de incidencias y los comandos para reproducir la descarga. Este histórico es independiente de la actualización de la web.

La [fase 2](etl/README.md) mantiene el historial y reconstruye SQLite. La [fase 3](analisis/README.md) analiza los ciclos de temperatura, los errores de pronóstico y las referencias locales de 2022 a 2025. Se reserva 2026 para evaluar el modelo una vez fijado su diseño.

La [fase 4](modelos/README.md) entrena y valida dos modelos a 24 h. El candidato principal utiliza las observaciones de SPJC y el calendario.

La [fase 5](modelos/prueba_2026/README.md) evalúa los modelos fijados sobre el corte de 2026. El modelo local obtuvo un error medio absoluto de 0,634 °C en 8.691 horas comparables. El resultado es retrospectivo.

La [fase 6](sombra/README.md) guarda predicciones en paralelo sin modificar la web. El [seguimiento en vivo](datos/incremental/sombra/README.md) recoge la cobertura y los errores frente a Open-Meteo y la última lectura de SPJC.

La [fase 6.1](modelos/h48/README.md) entrena y evalúa el pronóstico local a 48 horas. Sus archivos se conservan por separado.

La [fase 6.2](modelos/h72/README.md) evalúa el pronóstico propio a 72 horas con los datos del Jorge Chávez.

La [fase 6.3](sombra/README.md) ejecuta los modelos de 24, 48 y 72 h en paralelo. El [informe conjunto](datos/incremental/sombra/README.md) compara los tres plazos con Open-Meteo sobre las mismas horas de SPJC.

## Fases 7.1 y 7.2 · Pronóstico propio y metodología

La portada parte del archivo compilado. La API consulta las fuentes en tiempo real para completar huecos recientes. La configuración pública sigue usando Open-Meteo por defecto. La sección Metodología identifica la fuente activa y muestra los errores de la prueba histórica de 2026 por plazo, separados del [seguimiento en vivo](datos/incremental/sombra/README.md).

Para probar el pronóstico propio en una copia local después de instalar las dependencias, ejecuta en Bash

```sh
ENTRE_HORAS_FORECAST=local npm run build
npm start
```

Este modo lee los diarios de `datos/incremental/sombra/`, `h48/` y `h72/`. Requiere al menos una emisión válida por plazo. Conserva las observaciones de SPJC y muestra la fecha y hora de emisión de cada pronóstico. Las horas anteriores a la primera emisión y los huecos quedan sin pronóstico. Las mediciones futuras quedan pendientes. Los cálculos solo incluyen pares disponibles.

Para volver a Open-Meteo, recompila con `ENTRE_HORAS_FORECAST=open-meteo` o sin la variable. El cierre de la prueba en vivo no cambia la fuente automáticamente.

## Fase 7.3 · Evaluación en vivo

El [informe de seguimiento](datos/incremental/sombra/README.md) compara ambos pronósticos a 24, 48 y 72 h con las observaciones del Jorge Chávez. El período común va del 2 de enero de 2027 a las 14:00 al 16 de enero a las 13:00, hora de Lima. El [detalle horario](datos/incremental/sombra/evaluacion.csv) permite revisar las exclusiones. El [criterio de evaluación](sombra/README.md#fase-73--evaluación-en-vivo) orienta la decisión manual de la fase 7.4.

## Monitoreo de la operación

`python actualizar.py --ejecutor AlanBot` guarda cada intento real en el diario mensual de [monitoreo](datos/incremental/monitoreo/) y el resumen `estado.json`. Si el programador proporciona un instante exacto, `--programada AAAA-MM-DDTHH:MM:SS-05:00` registra el desfase; se deja vacío si no consta. La página muestra el estado en Metodología y `/api/estado` lo expone sin cambiar la respuesta meteorológica.

El registro distingue descarga exitosa, fuente pendiente o limitada, falta de consulta, error de evaluación y emisión disponible por plazo. La ventana de 24 horas cerradas cuenta cada hora de inicio una sola vez desde el comienzo de la tarea de AlanBot (31/12/2026 a las 10:20). Los intentos manuales quedan registrados y no cuentan como ejecución programada. Sin un registro publicado no es posible determinar si el ejecutor nunca arrancó o si falló la publicación. Los huecos de emisión se calculan a partir de los diarios prospectivos. El seguimiento no altera los modelos ni la ventana de evaluación de la fase 7.3.

Si se produce una falla total de ingesta (código 3), AlanBot publica únicamente el registro de operación. Si la actualización es parcial (código 2), conserva los resultados válidos y registra los faltantes. Una ejecución con fuentes y emisiones completas devuelve 0. La página avisa cuando no llega un registro de AlanBot reciente; la hora de publicación puede diferir de la hora real de ejecución.

## Desarrollo

Usa Node.js 22 o 24 y Python 3.12. La web incluye una muestra histórica real y se puede iniciar sin acceso a las fuentes meteorológicas.

```sh
npm ci
npm run dev
```

Abre http://localhost:3000. Para validar el procesamiento, descargar los datos recientes y generar la versión de producción, ejecuta lo siguiente.

```sh
python -m unittest discover -s tests
node --test tests/*.test.mjs
python actualizar.py
npm run build
npm start
```

GitHub Actions tiene cuatro horarios por hora para SPJC, en los minutos 14, 27, 41 y 54. Cada horario comprueba si falta una entrega. El inicio depende de la cola de GitHub y puede retrasarse u omitirse. Se puede ejecutar manualmente sobre `main` y al modificar el flujo se inicia una prueba en producción. Todas las ejecuciones comparten una cola. Si la hora de Lima ya tiene una entrega completa con su medición, el proceso termina sin crear otro commit.

El flujo comprueba las pruebas del proyecto, ejecuta `etl.publicar` y valida los archivos con `etl.entrega.prepare`. Solo incorpora los archivos validados y comprueba sus identificadores antes de crear el commit. Git rechaza una publicación que sobrescriba cambios de otra ejecución. El autor y el committer son AlanBot (`AlanAPS`). Para subir el commit se comprueba la identidad de `ALANBOT_TOKEN` si está configurado como secreto de Actions. Si falta, se usa el token temporal del repositorio. El cálculo y la comprobación final son de solo lectura. Un trabajo independiente verifica el commit empaquetado, su origen, su autor y sus rutas antes de subirlo. Después se verifican tanto el estado en `/api/estado` como las mediciones archivadas de los dos días más recientes en `/api/temperaturas` de producción.

La hora efectiva de ejecución puede variar. Vercel genera una versión de producción tras los nuevos commits de `main`. Al abrir la página, al recuperar el foco y cada minuto mientras esté visible, se consulta `/api/temperaturas`. Si faltan mediciones de hoy o ayer, se consultan los METAR de SPJC en IEM y en [NOAA Aviation Weather Center](https://aviationweather.gov/data/api/). Se validan la estación, la hora UTC del informe y la temperatura. El archivo conserva prioridad, seguido de IEM y después NOAA. La API no almacena en la CDN una respuesta sin la medición de la hora actual. Si ya hay lectura, la caché dura hasta un minuto. En modo Open-Meteo se consulta Previous Runs si faltan pronósticos. Las consultas de la web no escriben en el repositorio ni reconstruyen emisiones de los modelos.

## ETL original en SQL Server

`pipeline_sql.py` sigue disponible para consultar el pronóstico del día para las coordenadas de SPJC en el Callao y actualizar temperatura, humedad y presión mediante `MERGE` en `LimaHourlyMetrics`. Requiere las dependencias de `requirements.txt`, ODBC Driver 17, SQL Server y la tabla existente. Acepta las variables `DB_SERVER`, `DB_NAME` y `DB_TRUSTED_CONNECTION`. Usa la clave de ciudad Callao y conserva las filas anteriores de Lima. La columna de presión de este exportador contiene presión superficial. El ETL principal funciona sin SQL Server.

## Créditos

Datos de [Open-Meteo](https://open-meteo.com/) bajo [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) y observaciones de [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/). Entre Horas alinea las horas, agrupa las series y calcula las diferencias. La imagen de portada es una recreación de la Costa Verde generada para el proyecto.
