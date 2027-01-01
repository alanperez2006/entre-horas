// Complemento de solo lectura. El diario de evaluación se escribe únicamente en el ETL.
const leads = ["24", "48", "72"];
const fields = leads.map(h => "temperature_2m_previous_day" + Number(h) / 24);
const pad = n => String(n).padStart(2, "0");
const dayInLima = date => date.toLocaleDateString("sv-SE", { timeZone: "America/Lima" });
const valid = n => Number.isFinite(n) && n >= -20 && n <= 50;
const blank = () => Object.fromEntries([...leads, "observed"].map(k => [k, Array(24).fill(null)]));

export function iemReadings(text, dates, now) {
  const [header, ...lines] = text.trim().split(/\r?\n/);
  if (header !== "station,valid,tmpc,metar") throw Error("Cabecera de IEM inválida");
  const rows = new Map();
  for (const line of lines) {
    // METAR es el último campo. No separar las comas que puedan aparecer en sus notas.
    const match = /^SPJC,(\d{4}-\d{2}-\d{2}) ([01]\d|2[0-3]):00,([^,]*),(.*)$/.exec(line);
    if (!match || !dates.includes(match[1])) continue;
    const [, date, hh, raw, report] = match;
    const key = date + "T" + hh;
    if (rows.has(key)) {
      if (rows.get(key)?.line !== line) rows.set(key, null);
      continue;
    }
    rows.set(key, null);
    const at = new Date(key + ":00:00-05:00");
    const utc = pad(at.getUTCDate()) + pad(at.getUTCHours()) + "00Z";
    const metar = report.trim().replace(/^"(.*)"$/, "$1").replace(/^COR /, "");
    const temp = Number(raw);
    if (at > now || !metar.startsWith("SPJC " + utc + " ") ||
        metar.match(/[A-Z]{4} \d{6}Z/g)?.length !== 1 ||
        !/^-?\d+(?:\.\d+)?$/.test(raw) || !valid(temp) || !Number.isInteger(temp)) continue;
    const token = (temp < 0 ? "M" : "") + pad(Math.abs(temp));
    if (!metar.split(/\s+/).some(x => x.startsWith(token + "/"))) continue;
    rows.set(key, { line, date, hour: Number(hh), temp });
  }
  return [...rows.values()].filter(Boolean);
}

export function archiveForecasts(data, dates) {
  if (data.timezone !== "America/Lima" || data.utc_offset_seconds !== -18000 ||
      !(Math.abs(data.latitude + 12.02329) < 0.5 && Math.abs(data.longitude + 77.10802) < 0.5) ||
      data.elevation !== 13) throw Error("Cuadrícula inesperada");
  const hours = dates.flatMap(date => Array.from({ length: 24 }, (_, i) => date + "T" + pad(i) + ":00"));
  const series = data.hourly;
  if (series.time.length !== hours.length || hours.some((t, i) => t !== series.time[i]) ||
      fields.some(f => data.hourly_units[f] !== "°C" || series[f].length !== hours.length)) {
    throw Error("Horas o unidades inesperadas");
  }
  return dates.map((date, d) => [date, Object.fromEntries(fields.map((field, i) =>
    [leads[i], series[field].slice(d * 24, d * 24 + 24).map(n => valid(n) ? n : null)]))]);
}

async function request(url, fetcher, format) {
  const response = await fetcher(url, { cache: "no-store", signal: AbortSignal.timeout(9000) });
  if (!response.ok) throw Error("HTTP " + response.status);
  return response[format]();
}

export async function liveArchive(base, now = new Date(), fetcher = fetch) {
  const dates = [-1, 0].map(offset => dayInLima(new Date(now.getTime() + offset * 86400000)));
  const days = { ...base.days };
  for (const date of dates) days[date] = structuredClone(days[date] ?? blank());
  const last = Number(now.toLocaleString("en-GB", { timeZone: "America/Lima", hour: "2-digit", hourCycle: "h23" }));
  const pending = dates.some((date, i) => days[date].observed.slice(0, i ? last + 1 : 24).some(n => !valid(n)));
  const needsForecast = base.provider !== "local" && dates.some(date =>
    leads.some(h => days[date][h].some(n => !valid(n))));
  const tasks = [];
  if (pending) {
    const query = new URLSearchParams({ station: "SPJC" });
    query.append("data", "tmpc");
    query.append("data", "metar");
    [dates[0], dayInLima(new Date(now.getTime() + 86400000))].forEach((date, index) => {
      date.split("-").forEach((n, i) => query.set(["year", "month", "day"][i] + (index + 1), String(Number(n))));
    });
    for (const [key, value] of Object.entries({ tz: "America/Lima", format: "onlycomma", latlon: "no",
      elev: "no", missing: "M", trace: "T", direct: "no", report_type: "3" })) query.set(key, value);
    tasks.push(request("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?" + query, fetcher, "text")
      .then(body => {
        for (const { date, hour, temp } of iemReadings(body, dates, now)) {
          days[date].observed[hour] ??= temp;
        }
      }));
  }
  if (needsForecast) {
    const query = new URLSearchParams({ latitude: "-12.02329", longitude: "-77.10802", elevation: "13",
      hourly: fields.join(","), timezone: "America/Lima", start_date: dates[0], end_date: dates[1] });
    tasks.push(request("https://previous-runs-api.open-meteo.com/v1/forecast?" + query, fetcher, "json")
      .then(body => {
        for (const [date, forecasts] of archiveForecasts(body, dates)) {
          for (const h of leads) forecasts[h].forEach((n, i) => { days[date][h][i] ??= n; });
        }
      }));
  }
  const results = await Promise.allSettled(tasks);
  for (const result of results) if (result.status === "rejected") console.warn("SPJC", result.reason.message);
  return { ...base, days };
}
