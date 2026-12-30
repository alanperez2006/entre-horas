# Fase 6.2 · Temperatura del Callao a 72 horas

El modelo local utiliza únicamente el calendario y las observaciones del aeropuerto Jorge Chávez. La predicción híbrida corrige GFS y sirve como referencia. Los modelos se ajustaron por separado de los de 24 y 48 horas.

Para pronosticar el viernes a las 15:00 desde el martes a esa hora, con una hora de margen, la última lectura corresponde al martes a las 14:00. La anterior a la misma hora del día corresponde al lunes a las 15:00.

## Error absoluto medio en °C

| Método | 2024 y 2025 | 2026 hasta el 29 de diciembre |
|---|---:|---:|
| Local | 0,708 | 0,762 |
| Híbrido | 0,698 | 0,981 |
| Última lectura | 0,799 | 0,841 |
| Misma hora 96 h antes | 0,791 | 0,839 |
| Open-Meteo predeterminado | 1,024 | 1,169 |
| GFS Global | 0,869 | 1,915 |
| Horas comunes | 17.029 | 8.689 |

En el corte de 2026 el modelo local redujo el error absoluto medio un 34,8 % frente a Open-Meteo y un 9,4 % frente a repetir la última medición. Superó a Open-Meteo en todos los meses salvo enero y a la última lectura en todos salvo mayo. Subestimó la temperatura en 0,171 °C de media. El 72,4 % de sus pronósticos quedó a un grado o menos de la medición. La última lectura entera alcanzó el 82,7 %, pero su percentil 90 de error absoluto fue de 2,00 °C frente a 1,63 °C del local.

En las 8.677 horas comunes a las tres demoras simuladas, el error del modelo local fue de 0,762, 0,764 y 0,766 °C respectivamente. En las 189 horas con cambio previo de al menos 3 °C respecto del día anterior, el modelo local tuvo un error de 1,277 °C frente a 1,393 °C de Open-Meteo. La evaluación es retrospectiva. La prueba en vivo debe medir la llegada efectiva de los datos.

[Protocolo](protocolo.md) · [Validación](resultados/) · [Prueba retrospectiva](prueba_2026/) · [Fuentes](../../historico/README.md)

## Reproducción desde la raíz con Python 3.12

```sh
python -m pip install -r modelos/requirements.txt
python -m etl.almacen
python -m modelos.entrenar --horizonte 72
python -m modelos.evaluar --horizonte 72
python -m modelos.exportar --horizonte 72
python -m unittest modelos.test_h72
```

El entrenamiento escribe en `modelos/artefactos/h72/` y actualiza las huellas en [modelos.sha256](resultados/modelos.sha256). Para comprobar la identidad con los originales, contrastarlas con las de Git. La prueba compara el modelo portátil de [local.json](local.json) con el original para los tres márgenes.
