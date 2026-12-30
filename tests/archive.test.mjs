import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, mkdirSync, readFileSync, writeFileSync, rmSync } from "node:fs";
import { join } from "node:path";
import { tmpdir } from "node:os";
import { buildArchive, getArchive } from "../app/archive.mjs";
import { compareAccuracy, statistics } from "../app/temperature.js";

const date = "2027-01-03";
const base = {
  station: "SPJC", timezone: "America/Lima", coordinates: [-12, -77], elevation: 13,
  sources: { observed: "IEM", forecast: "external" }, grid: [-12, -77],
  days: { [date]: Object.fromEntries(["24", "48", "72", "observed"].map(
    k => [k, Array(24).fill(k === "observed" ? 25 : 44)])) },
};

function journal(t, extra = []) {
  const dir = mkdtempSync(join(tmpdir(), "spjc-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  for (const [index, lead] of [24, 48, 72].entries()) {
    const folder = lead === 24 ? dir : join(dir, "h" + lead);
    mkdirSync(folder, { recursive: true });
    const record = {
      tipo: "local", local_c: 25.1234+index, objetivo: date + "T14:00-05:00",
      emitido: ["2027-01-02", "2027-01-01", "2026-12-31"][index] + "T13:36:00-05:00",
      entradas: [123], modelo: "interno",
    };
    if (lead !== 24) record.horizonte_h = lead;
    const events = [record, { ...record, tipo: "meteo", open_meteo_c: 44 }];
    if (lead === 24) events.push(...extra.map(update => ({ ...record, ...update })));
    writeFileSync(join(folder, "2027-01.jsonl"), events.map(x => JSON.stringify(x)).join("\n"));
  }
  return dir;
}

test("la configuración pública no requiere los diarios ni altera la respuesta anterior", () => {
  assert.equal(buildArchive(base, "open-meteo", "/missing"), base);
  assert.throws(() => buildArchive(base, "desconocido"), /desconocida/);
  const previous = process.env.ENTRE_HORAS_FORECAST;
  try {
    delete process.env.ENTRE_HORAS_FORECAST;
    assert.deepEqual(getArchive(), JSON.parse(readFileSync("data/spjc.json", "utf8")));
  } finally {
    if (previous !== undefined) process.env.ENTRE_HORAS_FORECAST = previous;
  }
});

test("pronósticos por objetivo y plazo, sin reutilizar Open-Meteo ni enviar entradas internas", t => {
  const archive = buildArchive(base, "local", journal(t));
  const day = archive.days[date];
  assert.equal(day.issued["72"][14], "2026-12-31T13:36:00-05:00");
  assert.equal(day["24"][14], 25.1234);
  assert.equal(day["24"][13], null);
  assert.equal(day.observed[14], 25);
  assert.equal(statistics(day, "24").count, 1);
  const weekly = compareAccuracy(archive.days, date, "week");
  assert.equal(weekly.count, 1);
  assert.deepEqual(weekly.entries.map(x => x.mean), [0.12, 1.12, 2.12]);
  assert.equal(base.days[date]["24"][14], 44);
  assert.doesNotMatch(JSON.stringify(archive), /entradas|interno|open_meteo|external|grid/);
});

test("permite una emisión futura sin inventar la medición ni el error", t => {
  const archive = buildArchive(base, "local", journal(t, [{
    objetivo: "2027-01-04T14:00-05:00", emitido: "2027-01-03T13:58:00-05:00",
  }]));
  const day = archive.days["2027-01-04"];
  assert.equal(day.observed.length, 24);
  assert.equal(day.observed[14], null);
  assert.equal(statistics(day, "24").mean, null);
  assert.equal(compareAccuracy(archive.days, "2027-01-04").count, 0);
});

test("no permite duplicados, plazos incorrectos ni emisiones tardías", t => {
  for (const extra of [{}, { horizonte_h: 48 }, { local_c: null }, { emitido: "2027-01-02T14:05:00-05:00" }]) {
    assert.throws(() => buildArchive(base, "local", journal(t, [extra])), /Emisión/);
  }
});
