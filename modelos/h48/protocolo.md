# Protocolo de validación a 48 horas

El candidato principal usa solo el calendario y SPJC. Se mantiene la familia de modelos, los parámetros y la semilla del experimento a 24 horas. En la validación de 2024 y 2025, la diferencia de MAE entre el híbrido y el local fue de −0,003 °C, con intervalo orientativo de −0,026 a +0,020 °C. No hay una ventaja clara que justifique depender de GFS.

- Se valida 2024 con datos desde 2022 y se amplía la ventana para validar 2025. El ajuste termina como máximo 51 horas antes de cada bloque. Una misma hora se simula con demoras de una, dos y tres horas.
- Se fijan los dos modelos mediante las [huellas de los archivos](resultados/modelos.sha256) antes de calcular sus resultados en el corte del 1 de enero al 29 de diciembre de 2026. Ese año ya se examinó en la fase de 24 h. Es una evaluación retrospectiva fuera del entrenamiento, con información previa sobre el período.
- La medida principal es el error absoluto medio sin redondeo con una hora de margen. Se comparan las mismas horas para el local, el híbrido, Open-Meteo y GFS a 48 h, la última temperatura y la temperatura de la misma hora 72 h antes. Las demoras se comparan sobre la intersección de los tres escenarios.
- No se usan observaciones posteriores al instante simulado de disponibilidad. El archivo histórico no acredita la hora real de llegada de cada informe. Una validación en vivo posterior deberá guardar los pronósticos con su hora de emisión antes de conocer la medición.
