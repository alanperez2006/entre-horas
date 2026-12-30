# Protocolo para el pronóstico de SPJC a 72 h

El candidato principal es el modelo local porque el objetivo de Entre Horas es pronosticar con las observaciones de SPJC y el calendario, sin depender de predicciones externas. Se usa el mismo algoritmo, parámetros y semilla de 24 y 48 h, con ajuste independiente. El híbrido corrige GFS a 72 h y sirve para comparar.

1. Entrenar desde 2022 y validar por año completo, primero en 2024 y luego en 2025. El último objetivo de entrenamiento admisible queda 75 horas antes del primer objetivo de cada bloque.
2. Para una hora objetivo T y una demora simulada d de 1, 2 o 3 horas, usar observaciones hasta T − 72 h − d. Las siete referencias de la misma hora proceden de 4 a 10 días antes. El híbrido utiliza el GFS a 72 h y errores de pronósticos ya observables.
3. Fijar ambos modelos antes de calcular el resultado del 1 de enero al 29 de diciembre de 2026. El año ya se examinó para otros horizontes. Este análisis es retrospectivo y está fuera del entrenamiento. La disponibilidad a tiempo debe comprobarse en la fase 6.3.
4. Comparar el error absoluto medio sin redondear con una hora de margen en la intersección de las seis series y la medición. Contrastar por separado las demoras en horas comunes a los tres escenarios. Estimar intervalos descriptivos del 95 % con 2.000 remuestreos de bloques de siete días.
