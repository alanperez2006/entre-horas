# Fase 4 · Primeros modelos del Callao a 24 h

**Candidato principal para 2026: modelo local.** Se elige por su independencia de los pronósticos externos y su precisión cercana al híbrido. La web y la ingesta horaria continúan sin cambios. El entrenamiento excluye 2026 mediante la consulta de la [fase 3](../analisis/).

## Validación temporal

| Referencia | MAE 2024 | MAE 2025 | MAE conjunto |
|---|---:|---:|---:|
| Última lectura con una hora de margen | 0,634 | 0,678 | 0,656 |
| Misma hora dos días antes | 0,685 | 0,719 | 0,702 |
| Open-Meteo predeterminado | 1,010 | 0,988 | 0,999 |
| GFS Global | 0,888 | 0,795 | 0,840 |
| Modelo local | 0,600 | 0,613 | 0,607 |
| Modelo híbrido | 0,594 | 0,615 | 0,605 |

Se comparan 8.333 horas de 2024 y 8.742 de 2025 con medición y los seis valores disponibles. Cada hora tiene el mismo peso. El MAE es la media de los errores absolutos en °C. Las predicciones conservan los decimales. El porcentaje dentro de ±1 °C favorece a la última medición entera (89,60 % frente al 81,64 % local), aunque sus errores grandes elevan su MAE. El redondeo se informa por separado porque SPJC mide en grados enteros.

En 306 horas con cambio absoluto previo de al menos 3 °C entre las mediciones de 25 y 49 h antes, el MAE local fue de 0,871 °C frente a 1,382 °C al repetir la lectura. Sobre 17.055 horas comunes a los tres márgenes, el error local subió de 0,607 a 0,620 °C al pasar de una a tres horas de demora.

La diferencia de MAE híbrido menos local fue −0,002 °C. Su intervalo orientativo del 95 % va de −0,015 a +0,012 °C. Se remuestrearon 2.000 veces bloques circulares de siete días con sus pares completos, conservando en el calendario los días sin pares. Esta diferencia admite ambos signos. El intervalo describe variación temporal en la muestra, sin cubrir la incertidumbre del reentrenamiento.

## Diseño y límites

Los dos modelos usan árboles de regresión con potenciación por gradiente (HistGradientBoostingRegressor), con parámetros fijos y sin partición aleatoria. El local predice la diferencia respecto de la última medición. Emplea hora y día del año, variables del aeropuerto, cambios recientes, medias móviles y patrones de la misma hora en días anteriores. El híbrido predice el ajuste de GFS con esas entradas, el pronóstico GFS a 24 h y sus errores anteriores.

Cada hora objetivo se simula con una, dos y tres horas de demora. Para mañana a las 15:00 se emite hoy a las 15:00 y se usan observaciones hasta las 14:00, 13:00 o 12:00 de hoy respectivamente. Las ventanas se calculan tras desplazar las mediciones. Si falta la lectura de referencia, se omite la predicción de ese escenario. Las variables auxiliares admiten faltantes. El híbrido también exige GFS. El histórico revisado y Previous Runs no demuestran cuándo estuvo disponible cada informe.

Se entrena desde 2022 con etiquetas hasta 27 horas antes de comenzar cada año de validación. El modelo se mantiene fijo durante el año, con entradas que avanzan cada hora. Los ajustes finales para 2026 llegan hasta el 30 de diciembre de 2025 a las 21:00 de Lima. Las simulaciones de distintas demoras comparten horas y se cuentan por separado en entrenamiento.

## Protocolo de prueba reservado

Se fija antes de evaluar el tramo del 1 de enero al 29 de diciembre de 2026 del [corte original](../historico/corte/). Se usarán los modelos finales congelados, sin ajustes. Métrica principal: MAE sin redondear del local frente a repetir la última lectura, con una hora de margen y las seis alternativas en las mismas horas. Se informarán además sesgo, RMSE, proporción dentro de ±1 °C, desempeño por hora y mes, cambios bruscos, sensibilidad a las demoras y comparaciones pareadas. El resultado será retrospectivo. La publicación requiere comprobar antes la disponibilidad real de las entradas.

## Reproducción

Con Python 3.12 desde la raíz, dentro de un entorno virtual.

```sh
python -m pip install -r modelos/requirements.txt
python -m etl.almacen
python -m unittest modelos.test_entrenar analisis.test_explorar
python -m modelos.entrenar
```

[Resultados](resultados/) incluye parámetros, cortes, cobertura, métricas e intervalos. Los modelos y la validación horaria se generan en `modelos/artefactos/`, fuera de Git. Cargar únicamente artefactos de confianza. Las fuentes y atribuciones se detallan en la [fase 1](../historico/README.md).
