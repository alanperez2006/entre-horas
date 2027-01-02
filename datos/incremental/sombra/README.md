# Entre Horas · Prueba en vivo en el Callao

Última hora revisada: 02/01/2027 02:00 (Lima).

## Última ronda de pronósticos

| Plazo | Hora objetivo | Entre Horas | Open-Meteo | Lectura usada |
|---|---|---:|---:|---|
| 24 h | 03/01/2027 03:00 | 27.00 °C | 26.30 °C | 02/01 01:00 |
| 48 h | 04/01/2027 03:00 | 27.09 °C | 26.30 °C | 02/01 01:00 |
| 72 h | 05/01/2027 03:00 | 27.20 °C | 26.40 °C | 02/01 01:00 |

Cada fila apunta a una fecha distinta. Los resultados se evalúan al llegar la medición del aeropuerto. Las revisiones actualizan los errores y conservan los pronósticos.

## Comparación conjunta · primeros 14 días

Del 02/01/2027 14:00 al 16/01/2027 13:00.

**0 de 336 horas comparables** · 0 transcurridas.

Cada hora requiere una medición de SPJC y los pronósticos de Entre Horas y Open-Meteo a 24, 48 y 72 horas.

### Fase 7.3 · Evaluación en vivo

**Cobertura insuficiente incluso si se completan las emisiones restantes.**

- Cobertura de las horas transcurridas · pendiente.
- Horas con al menos una emisión perdida · 49 de 336, incluidas las horas objetivo futuras ya afectadas.
- Horas transcurridas sin medición de SPJC · 0.

Una hora puede tener varios faltantes. [Consultar el detalle por hora](evaluacion.csv).

Para considerar el cambio se requieren al menos 303 de 336 horas comunes (90 %) y un error absoluto medio menor que el de Open-Meteo en cada plazo. La referencia se captura en vivo y puede diferir del archivo de la web.

## 24 h · Primeras 336 horas objetivo

Del 31/12/2026 13:00 al 14/01/2027 12:00.

- Pronósticos guardados de Entre Horas y Open-Meteo: 22 y 21.
- Horas sin emisión al vencer el plazo, respectivamente: 41 y 42.
- Lecturas con 1, 2 y 3 h de margen: 19, 3 y 0.
- Horas transcurridas: 38. Sin medición: 0. Comparables: 13.

| Método | MAE °C | Sesgo °C | RMSE °C | Dentro de ±1 °C |
|---|---:|---:|---:|---:|
| Entre Horas | 0.342 | -0.229 | 0.444 | 100.0 % |
| Última lectura | 0.462 | -0.308 | 0.679 | 100.0 % |
| Open-Meteo | 0.462 | -0.215 | 0.564 | 100.0 % |

## 48 h · Primeras 336 horas objetivo

Del 01/01/2027 14:00 al 15/01/2027 13:00.

- Pronósticos guardados de Entre Horas y Open-Meteo: 21 y 20.
- Horas sin emisión al vencer el plazo, respectivamente: 41 y 42.
- Lecturas con 1, 2 y 3 h de margen: 18, 3 y 0.
- Horas transcurridas: 13. Sin medición: 0. Comparables: 3.

| Método | MAE °C | Sesgo °C | RMSE °C | Dentro de ±1 °C |
|---|---:|---:|---:|---:|
| Entre Horas | 0.483 | -0.297 | 0.508 | 100.0 % |
| Última lectura | 0.667 | -0.667 | 1.155 | 66.7 % |
| Open-Meteo | 0.700 | -0.100 | 0.733 | 100.0 % |

## 72 h · Primeras 336 horas objetivo

Del 02/01/2027 14:00 al 16/01/2027 13:00.

- Pronósticos guardados de Entre Horas y Open-Meteo: 21 y 20.
- Horas sin emisión al vencer el plazo, respectivamente: 41 y 42.
- Lecturas con 1, 2 y 3 h de margen: 18, 3 y 0.
- Horas transcurridas: 0. Sin medición: 0. Comparables: 0.

Aún no hay horas con ambas predicciones y medición.

[Método y fuentes](../../../sombra/README.md)
