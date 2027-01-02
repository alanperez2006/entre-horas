import test from "node:test";
import assert from "node:assert/strict";
import { currentReading, noaaReadings, iemReadings, liveArchive, archiveForecasts } from "../app/live.mjs";

const now = new Date("2027-01-01T13:37:00-05:00");
const dates = ["2026-12-31", "2027-01-01"];
const csv = "station,valid,tmpc,metar\n";
const good = "SPJC,2027-01-01 13:00,31.00,SPJC 011800Z 19010KT CAVOK 31/24 Q1009";
function base() {
  return { days: Object.fromEntries(dates.map(date => [date, { observed: Array(24).fill(null),
    24: Array(24).fill(26), 48: Array(24).fill(27), 72: Array(24).fill(28) }])) };
}

test("la API recupera la hora sin otro commit y respeta los datos del archivo", async () => {
  const archive = base();
  archive.days[dates[1]].observed[12] = 30;
  const result = await liveArchive(archive, now, async url => {
    if (url.includes("aviationweather.gov")) return Response.json([]);
    assert.equal(new URL(url).searchParams.get("station"), "SPJC");
    return new Response(csv + good + "\nSPJC,2027-01-01 12:00,29,SPJC 011700Z 29/24");
  });
  assert.deepEqual(result.days[dates[1]].observed.slice(12, 15), [30, 31, null]);
  assert.equal(archive.days[dates[1]].observed[13], null);
});

test("valida estación, hora UTC, temperatura, futuro, cambio de año y conflictos", () => {
  const row = "SPJC,2026-12-31 23:00,27.00,SPJC 010400Z 27/24 Q1009";
  assert.equal(iemReadings(csv + row, dates, now)[0].temp, 27);
  for (const line of [good.replace("SPJC", "SPQU"),good.replace("13:00", "13:30"),
    good.replace("011800Z","011700Z"),good.replace("31/","29/"),good.replace("31.00","M"),
    good + " SPJC 011800Z",good.replace("13:00","14:00").replace("1800Z","1900Z"),
    good + "\n" + good.replace("1009", "1010")]) {
    assert.equal(iemReadings(csv + line, dates, now).length, 0);
  }
});

test("recupera el nuevo día aunque el archivo de pronósticos falle y no mezcla modelos", async () => {
  for (const provider of [undefined, "local"]) {
    const archive = base();
    archive.provider = provider;
    delete archive.days[dates[1]];
    let meteo = 0;
    const result = await liveArchive(archive, now, async url => {
      if (url.includes("mesonet")) return new Response(csv + good);
      if (url.includes("aviationweather.gov")) return Response.json([]);
      meteo++;
      return new Response(null, { status: 503 });
    });
    assert.equal(meteo, provider === "local" ? 0 : 1);
    assert.equal(result.days[dates[1]].observed[13], 31);
    assert.equal(result.days[dates[1]][24][13], null);
  }
});

test("la serie de pronósticos respeta el día local y falla si las horas se desplazan", () => {
  const data = { timezone:"America/Lima",utc_offset_seconds:-18000,latitude:-12,longitude:-77,
    elevation:13,hourly_units:{},hourly:{time:dates.flatMap(d => Array.from({length:24},(_,i)=>d+"T"+String(i).padStart(2,"0")+":00"))} };
  for (const n of [1,2,3]) {
    const key = "temperature_2m_previous_day" + n;
    data.hourly_units[key] = "°C";
    data.hourly[key] = Array.from({length:48},(_,i)=>i+n);
  }
  assert.equal(archiveForecasts(data,dates)[1][1][48][0], 26);
  data.hourly.time.reverse();
  assert.throws(()=>archiveForecasts(data,dates));
});

test("una caída de IEM conserva el archivo y no inventa mediciones", async () => {
  const archive = base();
  archive.days[dates[1]].observed[12] = 30;
  const result = await liveArchive(archive, now, async () => {throw Error("Fuente no disponible");});
  assert.deepEqual(result,archive);
});

const evening = new Date("2027-01-01T19:17:00-05:00");
const reports = ["012200Z", "012300Z", "020000Z"].map((stamp, i) => {
  const date = new Date("2027-01-01T" + (17 + i) + ":00:00-05:00");
  const temp = i === 2 ? 28 : 29;
  return { icaoId:"SPJC", metarType:"METAR", obsTime:date.getTime()/1000, reportTime:date.toISOString(),
    temp, rawOb:"METAR SPJC " + stamp + " 18013KT 9999 FEW012 " + temp + "/24 Q1010 NOSIG" };
});

test("a las 19:17 recupera 17, 18 y 19 desde NOAA aunque IEM falle o esté atrasado", async () => {
  for (const iem of [() => { throw new Error("timeout"); }, () => new Response(csv + good)]) {
    const archive = base();
    archive.days[dates[1]].observed[16] = 29;
    assert.equal(currentReading(archive, evening), false);
    const result = await liveArchive(archive, evening, async url =>
      url.includes("aviationweather.gov") ? Response.json(reports) : iem());
    assert.deepEqual(result.days[dates[1]].observed.slice(16,21), [29,29,29,28,null]);
    assert.equal(currentReading(result, evening), true);
    assert.equal(currentReading(result, new Date("2027-01-02T01:00:10Z")), false);
    assert.equal(archive.days[dates[1]].observed[19], null);
  }
});

test("NOAA exige el METAR horario de SPJC y respeta el cambio de fecha en UTC", () => {
  const r = reports[2];
  for (const invalid of [{icaoId:"SPQU"}, {temp:27}, {metarType:"SPECI"}, {temp:null},
    {obsTime:r.obsTime+60}, {reportTime:reports[1].reportTime}, {rawOb:r.rawOb.replace("020000","010000")},
    {rawOb:r.rawOb.replace("SPJC","SPQU")}, {rawOb:r.rawOb+"\n"+reports[0].rawOb}]) {
    assert.equal(noaaReadings([{...r,...invalid}], dates, evening).length,0);
  }
  assert.equal(noaaReadings([r], dates, now).length,0);
  assert.equal(noaaReadings([r], dates, evening)[0].hour,19);
});

test("el respaldo no sustituye el archivo ni una lectura válida de IEM", async () => {
  const archive=base();
  archive.days[dates[1]].observed[17]=30;
  const res=await liveArchive(archive, evening, async url => url.includes("aviationweather.gov")
    ? Response.json(reports) : new Response(csv+"SPJC,2027-01-01 18:00,28.00,SPJC 012300Z 28/24 Q1009"));
  assert.deepEqual(res.days[dates[1]].observed.slice(17,20),[30,28,28]);
});
