export const clock = hour => String(hour).padStart(2, "0") + ":00";

export const temperature = value => Number.isFinite(value)
  ? Number(value.toFixed(1)).toLocaleString("es-PE").replace(".", ",") + " °C"
  : "Sin dato";

export function difference(a, b) {
  return Number.isFinite(a) && Number.isFinite(b) ? Math.abs(a - b) : null;
}

export function statistics(day, lead) {
  let count = 0;
  let total = 0;
  let largest = -1;
  let peakHour;
  day[lead].forEach((value, hour) => {
    const delta = difference(value, day.observed[hour]);
    if (delta === null) return;
    count++;
    total += delta;
    if (delta > largest) {
      largest = delta;
      peakHour = hour;
    }
  });
  return { count, mean: count ? total / count : null, peakHour, largest: count ? largest : null };
}
