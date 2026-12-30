# Fase 6 · Pronósticos en paralelo para SPJC

[Seguimiento de la prueba en vivo](../datos/incremental/sombra/README.md) · [Modelo seleccionado](../modelos/prueba_2026/) · [Registro mensual](../datos/incremental/sombra/)

La página pública conserva su fuente. El bot ejecuta la prueba al terminar el procesamiento de `actualizar.py`. El flujo existente guarda los cambios en `datos/incremental/sombra/` con las demás actualizaciones. No necesita credenciales nuevas ni un segundo programador. Si la ingesta completa falla, no se emite. Si falla el análisis tras la ingesta, el flujo puede guardar los datos de la web y señalar el error.

## Qué se registra

1. En cada hora de Lima se elige la siguiente hora en punto más 24 h. Una ejecución del 30 de diciembre a las 12:39 apunta al 31 a las 13:00. El plazo real es de 24 a 25 horas. Se registra la hora de cada emisión. Una respuesta que llega con menos de 24 horas de margen queda fuera.
2. El modelo congelado elige la lectura más reciente de SPJC recibida en el momento del cálculo, con una distancia de 25, 26 o 27 horas respecto al objetivo. Si falta, se reintenta dentro de la hora. El diario guarda el valor de referencia, la hora observada, la recepción, los 36 valores de entrada y el identificador del modelo. Las entradas siguen el orden de `variables` en [local.json](local.json).
3. Se solicita a [Open-Meteo Forecast](https://open-meteo.com/en/docs) la temperatura horaria de la misma fecha y lugar, a 13 m de altitud, con su configuración predeterminada. Se registra cuándo se obtuvo la respuesta. La hora de inicio del cálculo del proveedor se desconoce. La referencia en vivo puede diferir del archivo Previous Runs usado por la web.
4. Cada fuente solo puede agregar su primer pronóstico por objetivo. Un reintento puede completar la otra fuente. El archivo JSONL se organiza por mes del objetivo. Los huecos tras el cierre de la hora se cuentan sin generar predicciones retroactivas.
5. La última observación válida del [aeropuerto Jorge Chávez](https://mesonet.agron.iastate.edu/sites/site.php?network=PE__ASOS&station=SPJC) permite puntuar los pares vencidos. Las revisiones afectan a las métricas. El registro de pronósticos permanece intacto.

El primer período se fija en 336 horas objetivo consecutivas, incluidas las horas sin cobertura. Después se conserva ese período y se añade una ventana móvil de 336 horas. El informe señala si el error absoluto medio del modelo supera al de alguna referencia a partir de 24 pares. Es un aviso descriptivo. No hay cambio automático de fuente ni reentrenamiento.

## Operación

- `python -m unittest discover -s tests` prueba la ejecución con la biblioteca estándar de Python 3.12 y datos temporales.
- `python -m sombra.seguimiento` utiliza la base SQLite de la fase 2 y escribe en el diario real. Usar un solo escritor. El bot ya lo ejecuta mediante `actualizar.py`.
- Para regenerar los árboles con el entorno de la fase 4 y sus artefactos, ejecutar `python -m modelos.exportar`. La prueba `python -m unittest modelos.test_portable` compara los resultados con el modelo original para los tres márgenes del corte de 2026.

Temperaturas de [Open-Meteo](https://open-meteo.com/) bajo [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Observaciones de [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/). Entre Horas alinea los horarios y calcula los indicadores.
