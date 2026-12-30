# Fase 3 · Temperatura y precisión en el Callao

Estación Jorge Chávez (SPJC), hora de Lima. De enero de 2022 a diciembre de 2025 hubo 35.018 temperaturas válidas en 35.064 horas. Las 46 faltantes conservan su lugar en el calendario. Se excluye 2026 desde la consulta para reservarlo como prueba final. Aquí se estudian referencias históricas sin entrenar un modelo.

## ¿Qué tendría que superar una predicción propia?

Para estimar mañana a las 15:00 desde hoy a las 15:00, usamos como referencia la lectura de hoy a las 14:00. Está a 25 horas del objetivo y deja una hora para recibir el informe. La otra referencia local usa ayer a las 15:00. Las cuatro alternativas se comparan en las mismas 34.386 horas.

| Referencia a 24 h | Error absoluto medio | Error medio con signo | Dentro de ±1 °C |
|---|---:|---:|---:|
| Medición 25 h antes del objetivo | 0,681 °C | +0,001 °C | 88,82 % |
| Medición 48 h antes del objetivo | 0,733 °C | +0,001 °C | 86,68 % |
| GFS Global de Open-Meteo | 0,970 °C | +0,158 °C | 62,11 % |
| Open-Meteo predeterminado | 1,049 °C | −0,201 °C | 58,15 % |

Repetir la lectura de 25 h redujo el error absoluto medio un 35,1 % frente al pronóstico predeterminado. La ventaja aparece en 44 de 48 meses y los cuatro años. En 2022 y 2023 las dos series externas a 24 h coinciden en esta comparación.

**La ventaja cambia con las condiciones.** Si entre las lecturas 49 y 25 horas antes del objetivo hubo una diferencia absoluta de al menos 3 °C, GFS obtuvo 1,15 °C de error, el predeterminado 1,27 °C y la lectura de 25 h 1,40 °C en 688 horas. Esta observación sugiere probar un modelo combinado. El umbral es exploratorio.

**La demora importa.** En 34.309 horas con todos los rezagos disponibles, el error al repetir una lectura de una, dos o tres horas de antigüedad fue 0,68, 0,81 y 0,98 °C, respectivamente. Los archivos históricos incluyen revisiones y no prueban a qué hora llegó cada informe. Se simula el margen de publicación. SPJC informa grados enteros. Al redondear también los pronósticos, la ventaja local se mantiene.

## Patrones que conviene validar

- La media fue 19,82 °C. Febrero promedió 23,77 °C y septiembre 17,03 °C. Por hora, las medias extremas fueron 18,49 °C a las 06:00 y 21,64 °C a las 14:00.
- A 24 h, el mayor error absoluto medio del pronóstico predeterminado se observó a las 11:00 (1,31 °C) y el menor a las 05:00 (0,88 °C). El sesgo pasó de +0,78 °C en 2022 a −0,77 °C en 2023.
- Al restar las medias por combinación de mes y hora, la temperatura y el punto de rocío de 25 h antes conservaron correlaciones de Pearson de 0,872 y 0,773 con el objetivo. Se centran los pares disponibles por separado. Estas asociaciones describen el histórico. La mejora adicional de cada variable debe medirse fuera del entrenamiento.
- En la siguiente fase se propone ajustar con 2022–2023, validar en 2024 y avanzar el corte para validar en 2025. Respetar la hora de emisión al construir variables y al seleccionar etiquetas conocidas para el ajuste. Comparar el modelo local y la corrección de un pronóstico externo en horas comunes con las referencias. Reservar 2026 hasta fijar el diseño.

## Reproducción

Desde la raíz con Python 3.12, en un entorno virtual. El análisis usa la base de la [fase 2](../etl/README.md) en modo de solo lectura. Las fuentes, las licencias y el diccionario figuran en la [fase 1](../historico/README.md).

```sh
python -m pip install -r analisis/requirements.txt
python -m etl.almacen
python analisis/explorar.py
python -m unittest analisis.test_explorar -v
```

## [Tablas de resultados](resultados/)

- `cobertura`, `temperatura` y `mes_hora` contienen disponibilidad, distribución y promedios por mes y hora. Cada celda de error usa sus pares disponibles.
- `anticipaciones` compara los seis pronósticos en las mismas 34.478 horas. `referencias_24h` compara dos pronósticos y dos lecturas locales. `condiciones_24h` separa estas referencias según cambio previo, cielo, humedad y viento conocidos con el margen supuesto.
- `demoras` y `redondeo` evalúan sensibilidad. `correlaciones` y `correlacion_error` describen asociaciones con la temperatura y con el error firmado. Los rezagos se cuentan desde la hora objetivo. Los menores de 24 h son solo descriptivos para este horizonte.
- El error es pronóstico menos observación. MAE es la media de su valor absoluto, RMSE la raíz del promedio de sus cuadrados y p90 el percentil 90 del error absoluto. Los porcentajes de sobreestimación y subestimación excluyen los empates del numerador. Cada hora tiene el mismo peso.
