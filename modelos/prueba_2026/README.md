# Fase 5 · Prueba temporal de 2026

El [protocolo fijado en la fase 4](https://github.com/alanperez2006/entre-horas/blob/ec6eb6e73ebc45b147f04dbd86cad79f3489f1f9/modelos/README.md) eligió el modelo local antes de esta evaluación. Se comprobaron los archivos de ambos modelos contra las huellas de ese commit. Se usó el [corte original](../../historico/corte/) del 1 de enero al 29 de diciembre inclusive, hora de Lima, sin incorporar revisiones incrementales ni volver a ajustar los modelos.

## Predicción a 24 horas

Con una hora de margen para recibir la observación, hubo 8.691 horas comparables de 8.712. Se descartaron horas con algún dato necesario ausente. Las predicciones conservan los decimales. El sesgo es pronóstico menos observación.

| Método | MAE (°C) | Sesgo (°C) | RMSE (°C) | Dentro de ±1 °C |
|---|---:|---:|---:|---:|
| Local | 0,634 | −0,061 | 0,853 | 80,64 % |
| Última medición | 0,693 | −0,022 | 1,045 | 87,53 % |
| Misma hora dos días antes | 0,746 | −0,044 | 1,110 | 85,64 % |
| Híbrido | 0,811 | −0,446 | 1,026 | 68,17 % |
| Open-Meteo predeterminado | 1,101 | −0,269 | 1,411 | 56,27 % |
| GFS Global | 1,847 | −1,540 | 2,152 | 28,34 % |

La reducción del MAE local fue 8,5 % frente a repetir la lectura y 42,4 % frente al pronóstico predeterminado. La diferencia local menos última lectura fue −0,059 °C, con intervalo aproximado del 95 % de −0,082 a −0,035 °C mediante bloques de siete días. La lectura entera obtuvo más aciertos dentro del margen de un grado. Los errores grandes fueron menores con el modelo local. El percentil 90 del error absoluto fue 1,37 °C frente a 2,00 °C. El redondeo a enteros se muestra por separado.

- El local redujo el MAE frente a repetir la lectura en 11 de 12 meses y en cada hora de 07:00 a 19:00. En mayo y en las demás horas ganó la lectura previa.
- En 189 horas con un cambio previo de al menos 3 °C en 24 h, el híbrido obtuvo 0,901 °C y el local 0,966 °C. Hubo cinco horas sin dato para clasificar el cambio. Este subconjunto no se usó para modificar el modelo.
- En 8.681 horas comunes a las tres demoras, el MAE local pasó de 0,634 °C con una hora de margen a 0,647 °C con tres. Son escenarios simulados. El histórico no acredita la hora real de llegada de cada dato.

## Reproducción y alcance

Después de [generar los modelos](../README.md), ejecutar desde la raíz:

```sh
python -m unittest modelos.test_evaluar modelos.test_entrenar analisis.test_explorar
python -m modelos.evaluar
```

El evaluador verifica los archivos de la fase 4 antes de cargarlos. La serialización puede variar entre entornos. Si las huellas difieren, utilizar los originales del paquete de modelos. La ejecución escribe [métricas](metricas.csv), [intervalos](intervalos.csv), [cobertura](cobertura.csv) y el detalle en `modelos/artefactos/prueba_2026.csv.gz`.

El modelo local queda como candidato para una prueba en paralelo, sin modificar la web. Para validar la disponibilidad, registrar cada predicción, la hora real de generación y las entradas recibidas antes de la emisión. Evaluar con observaciones posteriores y distinguir retrasos de errores de predicción. El tramo de 2026 ya fue evaluado y no sirve como prueba independiente de cambios futuros.
