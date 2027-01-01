# Entre Horas · Prueba en vivo en el Callao

Última hora revisada: 01/01/2027 13:00 (Lima).

## Última ronda de pronósticos

| Plazo | Hora objetivo | Entre Horas | Open-Meteo | Lectura usada |
|---|---|---:|---:|---|
| 24 h | 02/01/2027 14:00 | 30.44 °C | 30.60 °C | 01/01 12:00 |
| 48 h | 03/01/2027 14:00 | 30.48 °C | 30.40 °C | 01/01 12:00 |
| 72 h | 04/01/2027 14:00 | 30.72 °C | 30.00 °C | 01/01 12:00 |

Cada fila apunta a una fecha distinta. Los resultados se evalúan al llegar la medición del aeropuerto. Las revisiones actualizan los errores y conservan los pronósticos.

## Comparación conjunta · primeros 14 días

Del 02/01/2027 14:00 al 16/01/2027 13:00.

**0 de 336 horas comparables** · 0 transcurridas.

Cada hora requiere una medición de SPJC y los pronósticos de Entre Horas y Open-Meteo a 24, 48 y 72 horas.

### Fase 7.3 · Evaluación en vivo

**Cobertura insuficiente incluso si se completan las emisiones restantes.**

- Cobertura de las horas transcurridas · pendiente.
- Horas con al menos una emisión perdida · 35 de 336, incluidas las horas objetivo futuras ya afectadas.
- Horas transcurridas sin medición de SPJC · 0.

Una hora puede tener varios faltantes. [Consultar el detalle por hora](evaluacion.csv).

Para considerar el cambio se requieren al menos 303 de 336 horas comunes (90 %) y un error absoluto medio menor que el de Open-Meteo en cada plazo. La referencia se captura en vivo y puede diferir del archivo de la web.

## 24 h · Primeras 336 horas objetivo

Del 31/12/2026 13:00 al 14/01/2027 12:00.

- Pronósticos guardados de Entre Horas y Open-Meteo: 18 y 17.
- Horas sin emisión al vencer el plazo, respectivamente: 32 y 33.
- Lecturas con 1, 2 y 3 h de margen: 16, 2 y 0.
- Horas transcurridas: 25. Sin medición: 1. Comparables: 7.

| Método | MAE °C | Sesgo °C | RMSE °C | Dentro de ±1 °C |
|---|---:|---:|---:|---:|
| Entre Horas | 0.344 | -0.287 | 0.461 | 100.0 % |
| Última lectura | 0.571 | -0.571 | 0.756 | 100.0 % |
| Open-Meteo | 0.457 | -0.029 | 0.529 | 100.0 % |

## 48 h · Primeras 336 horas objetivo

Del 01/01/2027 14:00 al 15/01/2027 13:00.

- Pronósticos guardados de Entre Horas y Open-Meteo: 17 y 16.
- Horas sin emisión al vencer el plazo, respectivamente: 32 y 33.
- Lecturas con 1, 2 y 3 h de margen: 15, 2 y 0.
- Horas transcurridas: 0. Sin medición: 0. Comparables: 0.

Aún no hay horas con ambas predicciones y medición.

## 72 h · Primeras 336 horas objetivo

Del 02/01/2027 14:00 al 16/01/2027 13:00.

- Pronósticos guardados de Entre Horas y Open-Meteo: 17 y 16.
- Horas sin emisión al vencer el plazo, respectivamente: 32 y 33.
- Lecturas con 1, 2 y 3 h de margen: 15, 2 y 0.
- Horas transcurridas: 0. Sin medición: 0. Comparables: 0.

Aún no hay horas con ambas predicciones y medición.

[Método y fuentes](../../../sombra/README.md)
