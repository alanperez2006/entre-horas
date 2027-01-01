// El servidor usa el mismo archivo base para la página y la API de lecturas recientes.
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";

const leads = ["24", "48", "72"];
const blank = () => Array(24).fill(null);
const series = () => Object.fromEntries(leads.map(h => [h, blank()]));
const localSource = "https://github.com/alanperez2006/entre-horas/tree/main/sombra";

export function buildArchive(base, mode, folder) {
  if (mode === "open-meteo") return base;
  if (mode !== "local") throw new Error("Fuente de pronóstico desconocida");

  const days = {};
  const makeDay = (observed = blank()) => ({ ...series(), observed, issued: series() });
  for (const [date, day] of Object.entries(base.days)) days[date] = makeDay(day.observed);

  const first = {};
  for (const lead of leads) {
    const dir = lead === "24" ? folder : join(folder, "h" + lead);
    for (const file of readdirSync(dir).filter(name => /^\d{4}-\d\d\.jsonl$/.test(name)).sort()) {
      const lines = readFileSync(join(dir, file), "utf8").split(/\r?\n/);
      for (const line of lines) {
        if (!line.trim()) continue;
        const event = JSON.parse(line);
        if (event.tipo !== "local") continue;
        // El primer diario de 24 h se creó sin horizonte explícito.
        const { objetivo, emitido, local_c: value } = event;
        const parts = /^(\d{4}-\d\d-\d\d)T([01]\d|2[0-3]):00-05:00$/.exec(objetivo);
        const elapsed = (Date.parse(objetivo) - Date.parse(emitido)) / 3600000;
        if (!parts || !objetivo.startsWith(file.slice(0, 7)) ||
            String(event.horizonte_h ?? 24) !== lead || !/T\d\d:\d\d:\d\d-05:00$/.test(emitido) ||
            !(elapsed >= Number(lead) && elapsed <= Number(lead) + 1) ||
            !Number.isFinite(value) || value < -20 || value > 50) {
          throw new Error("Emisión local inválida en " + file + " para " + lead + " h");
        }
        const [, date, hour] = parts;
        const day = days[date] ??= makeDay();
        if (day[lead][Number(hour)] !== null) throw new Error("Emisión duplicada para " + objetivo);
        day[lead][Number(hour)] = value;
        day.issued[lead][Number(hour)] = emitido;
        if (!first[lead] || date < first[lead]) first[lead] = date;
      }
    }
    if (!first[lead]) throw new Error("Sin emisiones locales para " + lead + " h");
  }

  const { station, coordinates, elevation, timezone } = base;
  return { station, coordinates, elevation, timezone, days, first,
    provider: "local", sources: { forecast: localSource, observed: base.sources.observed } };
}

export function getArchive() {
  const root = process.cwd();
  const base = JSON.parse(readFileSync(join(root, "data/spjc.json"), "utf8"));
  return buildArchive(base, process.env.ENTRE_HORAS_FORECAST ?? "open-meteo",
    join(root, "datos/incremental/sombra"));
}
