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

export const forecastLeads = ["24", "48", "72"];

export function shiftDate(date, days) {
  const value = new Date(date + "T12:00:00Z");
  value.setUTCDate(value.getUTCDate() + days);
  return value.toISOString().slice(0, 10);
}

// Compare only hours with an observation and all three forecasts.
export function compareAccuracy(days, date, period = "day") {
  const duration = period === "week" ? 7 : 1;
  const start = shiftDate(date, 1 - duration);
  const totals = Object.fromEntries(forecastLeads.map(lead => [lead, 0]));
  let count = 0;

  for (let offset = 0; offset < duration; offset++) {
    const day = days[shiftDate(start, offset)];
    if (!day) continue;
    for (let hour = 0; hour < 24; hour++) {
      const observed = day.observed?.[hour];
      if (!Number.isFinite(observed)) continue;
      const errors = forecastLeads.map(lead => difference(day[lead]?.[hour], observed));
      if (errors.some(error => error === null)) continue;
      count++;
      forecastLeads.forEach((lead, index) => { totals[lead] += errors[index]; });
    }
  }

  // Match the precision of the displayed values when choosing winners.
  const entries = forecastLeads.map(lead => ({
    lead,
    mean: count ? Math.round((totals[lead] / count + 1e-9) * 100) / 100 : null,
  }));
  const best = count ? Math.min(...entries.map(entry => entry.mean)) : null;
  const winners = count ? entries.filter(entry => entry.mean === best).map(entry => entry.lead) : [];
  return { start, end: date, count, possible: duration * 24, entries, winners };
}
