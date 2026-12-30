# Fase 6.1 · Predicciones para el Callao a 48 horas

El modelo local utiliza las mediciones previas del aeropuerto Jorge Chávez y el calendario. El híbrido corrige GFS y se conserva como comparación. Los dos se entrenaron por separado de los modelos de 24 horas. La web y el diario de emisiones de 24 horas mantienen su funcionamiento.

Para pronosticar el viernes a las 15:00 desde el miércoles a las 15:00, con una hora de margen, la última medición procede del miércoles a las 14:00. Para comparar a la misma hora se usa el martes a las 15:00. Las ventanas de medias y cambios respetan el mismo límite de disponibilidad.

## Error absoluto medio en °C

| Método | 2024 y 2025 | 2026 hasta el 29 de diciembre |
|---|---:|---:|
| Local | 0,671 | 0,721 |
| Híbrido | 0,668 | 0,964 |
| Última lectura | 0,755 | 0,790 |
| Misma hora 72 h antes | 0,756 | 0,801 |
| Open-Meteo a 48 h | 1,003 | 1,141 |
| GFS a 48 h | 0,853 | 1,874 |
| Horas comunes | 17.052 | 8.690 |

Se seleccionó el local según el [protocolo](protocolo.md). En el corte de 2026 redujo el error medio un 36,8 % frente a Open-Meteo y un 8,7 % frente a repetir la última temperatura. Superó a Open-Meteo en todos los meses salvo enero y a la última lectura en todos salvo mayo. El sesgo fue de −0,111 °C. La última lectura entera quedó dentro de ±1 °C más veces (84,1 % frente a 75,3 %), pero tuvo errores grandes más pronunciados. El percentil 90 del error absoluto fue de 2,00 °C para la última lectura y 1,56 °C para el modelo.

Sobre las 8.679 horas con los tres márgenes, el error del local fue de 0,721, 0,723 y 0,726 °C con una, dos y tres horas de demora. Estas demoras son simuladas. La evaluación en vivo a 48 horas sigue pendiente.

[Validación 2024–2025](resultados/) · [Evaluación retrospectiva 2026](prueba_2026/) · [Fuentes y créditos](../../historico/README.md)

## Reproducción

Desde la raíz con Python 3.12. El primer comando instala las dependencias dentro del entorno virtual activo.

```sh
python -m pip install -r modelos/requirements.txt
python -m etl.almacen
python -m modelos.entrenar --horizonte 48
python -m modelos.evaluar --horizonte 48
python -m modelos.exportar --horizonte 48
python -m unittest modelos.test_h48
```

El entrenamiento escribe sus archivos en `modelos/artefactos/h48/` y sus huellas en `modelos/h48/resultados/modelos.sha256`. Para comprobar la identidad con los modelos originales hay que comparar esas huellas con las de Git. Las tablas de la evaluación usan los datos del corte original de la fase 1. El modelo portátil [local.json](local.json) contiene los árboles y el orden de las entradas. La prueba de equivalencia compara sus predicciones con las del modelo original para los tres márgenes de 2026.
