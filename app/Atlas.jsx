"use client";

import { useEffect, useState } from "react";
import { ArrowRight, CalendarDays, ChevronDown, Clock3, ChevronLeft, ChevronRight, Layers, MapPin, ThermometerSun, Info, Check, ArrowUpRight, ArrowDownRight, Minus } from "lucide-react";
import Chart from "./Chart";
import Filter from "./Filter";
import Methodology from "./Methodology";
import { clock, compareAccuracy, forecastLeads, signedDifference, signedTemperature, statistics, temperature } from "./temperature";

const sections = { comparar: "Comparar", historial: "Historial", metodologia: "Metodología" };
const leads = forecastLeads;
const emptyDay = Object.fromEntries([...leads, "observed"].map(key => [key, Array(24).fill(null)]));
const dateLabel = date => new Date(date + "T12:00:00Z").toLocaleDateString("es-PE", {
  day: "numeric", month: "short", year: "numeric", timeZone: "America/Lima",
});

function limaCalendar() {
  const now = new Date();
  const localDate = value => value.toLocaleDateString("sv-SE", { timeZone: "America/Lima" });
  const time = new Intl.DateTimeFormat("es-PE", { timeZone: "America/Lima", hour: "numeric", hourCycle: "h23" });
  return { today: localDate(now), yesterday: localDate(new Date(now.getTime() - 86400000)), hour: Number(time.format(now)) };
}

function useArchive(initialArchive) {
  const [archive, setArchive] = useState(initialArchive);
  useEffect(() => {
    let active = true;
    let request;
    async function refresh() {
      if (document.visibilityState === "hidden") return;
      if (request) return;
      const current = new AbortController();
      request = current;
      try {
        const response = await fetch("/api/temperaturas?minuto=" + Math.floor(Date.now() / 60000), { cache: "no-store", signal: current.signal });
        if (!response.ok) return;
        const latest = await response.json();
        if (active && !current.signal.aborted && latest.station === initialArchive.station && Object.keys(latest.days || {}).length) {
          // Una interrupción temporal de IEM no debe borrar una lectura ya recibida.
          setArchive(previous => {
            if (previous.provider !== latest.provider) return latest;
            const days = { ...latest.days };
            for (const [date, day] of Object.entries(days)) {
              const prior = previous.days[date];
              if (!prior) continue;
              const combined = { ...day };
              for (const key of latest.provider === "local" ? ["observed"] : ["observed", ...leads]) {
                combined[key] = day[key].map((n, i) => n ?? prior[key][i]);
              }
              days[date] = combined;
            }
            return { ...latest, days };
          });
        }
      } catch {
        // Ante una interrupción, se mantienen los últimos datos disponibles.
      } finally {
        request = undefined;
      }
    }
    refresh();
    const timer = window.setInterval(refresh, 60 * 1000);
    document.addEventListener("visibilitychange", refresh);
    window.addEventListener("focus", refresh);
    window.addEventListener("pageshow", refresh);
    return () => {
      active = false;
      request?.abort();
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", refresh);
      window.removeEventListener("focus", refresh);
      window.removeEventListener("pageshow", refresh);
    };
  }, [initialArchive.station]);
  return archive;
}

const weekday = new Intl.DateTimeFormat("es-PE", { weekday: "long", timeZone: "America/Lima" });
const shortDate = new Intl.DateTimeFormat("es-PE", { day: "numeric", month: "short", timeZone: "America/Lima" });

function dateOption(value, calendar) {
  const date = new Date(value + "T12:00:00Z");
  const relative = value === calendar?.today ? "Hoy" : value === calendar?.yesterday ? "Ayer" : null;
  const name = weekday.format(date);
  return {
    value, label: relative ?? dateLabel(value),
    title: relative ?? name[0].toUpperCase() + name.slice(1), detail: dateLabel(value),
  };
}

function issuedLabel(stamp) {
  const instant = new Date(stamp);
  const time = instant.toLocaleTimeString("es-PE", {
    hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZone: "America/Lima",
  });
  return shortDate.format(instant) + " · " + time;
}

function leadOption(value, date, hour, emissions) {
  const days = Number(value) / 24;
  // Lima usa UTC−5 todo el año. Restamos días completos y conservamos la hora elegida.
  const issued = new Date(date + "T12:00:00Z");
  issued.setUTCDate(issued.getUTCDate() - days);
  return {
    value, label: value + " h de anticipación", badge: value + " h",
    title: days === 1 ? "1 día antes" : days + " días antes",
    detail: emissions
      ? (emissions[value]?.[hour] ? issuedLabel(emissions[value][hour]) : "Sin emisión para esta hora")
      : shortDate.format(issued) + " · " + clock(hour),
  };
}

function Station() {
  return (
    <details className="station" onBlur={e => {
      if (!e.currentTarget.contains(e.relatedTarget)) e.currentTarget.open = false;
    }} onKeyDown={e => {
      if (e.key === "Escape") e.currentTarget.open = false;
    }}>
      <summary className="filter"><MapPin/>Callao · SPJC<ChevronDown/></summary>
      <div className="stationInfo">
        <strong>Aeropuerto Jorge Chávez</strong>
        <p>Callao, Perú · 13 m s. n. m.</p>
        <a href="https://mesonet.agron.iastate.edu/sites/site.php?network=PE__ASOS&station=SPJC" target="_blank" rel="noreferrer">Ficha de la estación ↗</a>
      </div>
    </details>
  );
}

const directionKinds = {
  above: { label: "Por encima", detail: "Por encima de la medición", Icon: ArrowUpRight },
  below: { label: "Por debajo", detail: "Por debajo de la medición", Icon: ArrowDownRight },
  equal: { label: "Coincidencia", detail: "Coincide con la medición", Icon: Minus },
};

function ErrorDirection({ error }) {
  if (error === null) return null;
  const key = error > 0 ? "above" : error < 0 ? "below" : "equal";
  const { detail, Icon } = directionKinds[key];
  return <span className={`directionHint direction-${key}`}><Icon size={17} strokeWidth={2} aria-hidden="true"/>{detail}</span>;
}

function Detail({ day, hour, setHour, lead, pending }) {
  const prediction = day[lead][hour];
  const issued = day.issued?.[lead]?.[hour];
  const measured = day.observed[hour];
  const error = signedDifference(prediction, measured);
  return (
    <aside>
      <div className="detailHeader">
        <h3>Detalle · {clock(hour)}</h3>
        <ThermometerSun size={42} strokeWidth={1.5} aria-hidden="true"/>
      </div>
      <div className="reading">Pronosticado <strong className="predicted">{temperature(prediction)}</strong></div>
      {issued && <p className="issuedStamp">Emitido el {issuedLabel(issued)}</p>}
      <div className="reading">Medido <strong>{pending ? "Pendiente" : temperature(measured)}</strong></div>
      <div className="hourError">
        <div className="reading difference">Error <strong className={error === null ? undefined : error > 0 ? "direction-above" : error < 0 ? "direction-below" : "direction-equal"}>{pending && Number.isFinite(prediction) ? "Pendiente" : signedTemperature(error)}</strong></div>
        <ErrorDirection error={error}/>
      </div>
      <div className="hourButtons">
        <button aria-label="Hora anterior" disabled={hour === 0} onClick={() => setHour(hour - 1)}><ChevronLeft/></button>
        <span>Hora de Lima</span>
        <button aria-label="Hora siguiente" disabled={hour === 23} onClick={() => setHour(hour + 1)}><ChevronRight/></button>
      </div>
    </aside>
  );
}

function ComparisonGuide({ lead, onMethod, local }) {
  return (
    <div className="comparisonGuide">
      <Info aria-hidden="true" size={22} strokeWidth={1.7}/>
      <p><strong>¿Qué estás comparando?</strong> Comparamos la temperatura del Jorge Chávez con el pronóstico de <strong>{local ? "Entre Horas" : "Open-Meteo"}</strong> para esa hora, con {local && "al menos "}{lead} horas de anticipación.</p>
      <a href="#metodologia" onClick={onMethod}>Cómo funciona <ArrowRight size={17} aria-hidden="true"/></a>
    </div>
  );
}

const accuracyNumber = new Intl.NumberFormat("es-PE", {
  minimumFractionDigits: 2, maximumFractionDigits: 2,
});
const accuracyLabel = mean => mean === null ? "Sin dato" : accuracyNumber.format(mean).replace(".", ",") + " °C";

function DailyBehavior({ stats, lead, date }) {
  const { count, above, below, equal, bias } = stats;
  const entries = [
    { kind: "above", value: above },
    { kind: "below", value: below },
    { kind: "equal", value: equal },
  ];
  const largest = Math.max(above, below, equal);
  const mostFrequent = entries.filter(entry => entry.value === largest);
  let conclusion;
  if (!count) conclusion = "Aún no hay horas con pronóstico y medición disponibles.";
  else if (mostFrequent.length > 1) {
    const labels = new Intl.ListFormat("es-PE", { style: "long", type: "conjunction" }).format(
      mostFrequent.map(entry => "«" + directionKinds[entry.kind].label.toLowerCase() + "»"));
    conclusion = `Los resultados más frecuentes fueron ${labels} (${largest} de ${count} horas cada uno).`;
  } else if (mostFrequent[0].kind === "equal") {
    conclusion = `El pronóstico coincidió con la medición en ${equal} de las ${count} horas comparadas.`;
  } else {
    const label = mostFrequent[0].kind === "above" ? "por encima" : "por debajo";
    conclusion = `El pronóstico estuvo ${label} de la medición en ${largest} de las ${count} horas comparadas.`;
  }

  const biasText = bias === null ? "Se calcula cuando hay mediciones comparables."
    : Math.abs(bias) < 0.005 ? "El error medio con signo es cercano a cero."
    : `En promedio, el pronóstico quedó ${bias > 0 ? "por encima" : "por debajo"} de la medición.`;

  return (
    <section className="behaviorSummary" aria-labelledby="behavior-title">
      <div className="behaviorHeading">
        <div>
          <h2 id="behavior-title">Comportamiento del pronóstico</h2>
          <p>{lead} h de anticipación · {dateLabel(date)}</p>
        </div>
        <span className="behaviorCoverage"><strong>{count} de 24</strong> horas comparadas</span>
      </div>
      <div className="behaviorPanel">
        <div className="behaviorDistribution">
          <div className="behaviorCounts">
            {entries.map(({ kind, value }) => {
              const { label, Icon } = directionKinds[kind];
              return <div className="behaviorCount" key={kind}>
                <span className={`behaviorLabel direction-${kind}`}><Icon size={19} aria-hidden="true"/>{label}</span>
                <strong>{count ? value : "—"} <small>{value === 1 ? "hora" : "horas"}</small></strong>
              </div>;
            })}
          </div>
          <div className="behaviorTrack" aria-hidden="true">
            {entries.map(({ kind, value }) => <span key={kind} className={`behaviorSegment segment-${kind}`} style={{ width: `${count ? value / count * 100 : 0}%` }}/>)}
          </div>
          <p className="behaviorConclusion" role="status">{conclusion}</p>
        </div>
        <div className="behaviorBias">
          <span>Error medio con signo</span>
          <strong className={bias === null || Math.abs(bias) < 0.005 ? "direction-equal" : bias > 0 ? "direction-above" : "direction-below"}>{signedTemperature(bias, 2)}</strong>
          <p>{biasText}</p>
        </div>
      </div>
    </section>
  );
}

function AccuracySummary({ days, date }) {
  const [period, setPeriod] = useState("day");
  const result = compareAccuracy(days, date, period);
  const { count, possible, entries, winners } = result;
  const tied = winners.length > 1;
  const range = period === "day" ? dateLabel(date) : dateLabel(result.start) + " – " + dateLabel(result.end);
  const scale = Math.max(1, ...entries.map(entry => entry.mean ?? 0));
  const tiedLabels = new Intl.ListFormat("es-PE", { style: "long", type: "conjunction" }).format(winners.map(lead => lead + " h"));

  return (
    <section className="accuracySummary" aria-labelledby="accuracy-title">
      <div className="accuracyHeading">
        <div>
          <h2 id="accuracy-title">¿Qué anticipación acertó más?</h2>
          <p>Compara la diferencia media absoluta de los tres plazos.</p>
        </div>
        <div className="accuracyPeriod" role="group" aria-label="Periodo de precisión">
          <button type="button" aria-pressed={period === "day"} onClick={() => setPeriod("day")}>Día</button>
          <button type="button" aria-pressed={period === "week"} onClick={() => setPeriod("week")}>7 días</button>
        </div>
      </div>
      <div className="accuracyCoverage">
        <span><CalendarDays size={17} aria-hidden="true"/> {range}</span>
        <span><strong>{count} de {possible}</strong> horas comparadas en los tres plazos</span>
      </div>
      <div className="accuracyCards">
        {entries.map(({ lead, mean }) => {
          const winner = winners.includes(lead);
          return (
            <div key={lead} className={`accuracyCard${winner ? " accuracyWinner" : ""}`}>
              <div className="accuracyCardTop">
                <span className="accuracyLead">{lead} h</span>
                {winner && <span className="accuracyBadge"><Check size={15} aria-hidden="true"/>{tied ? "Empate" : "Más preciso"}</span>}
              </div>
              <span className="accuracyLeadDetail">{Number(lead) / 24 === 1 ? "1 día antes" : Number(lead) / 24 + " días antes"}</span>
              <strong className="accuracyValue">{accuracyLabel(mean)}</strong>
              <div className="accuracyTrack" aria-hidden="true">
                <span style={{ width: `${mean === null ? 0 : mean / scale * 100}%` }}/>
              </div>
            </div>
          );
        })}
      </div>
      <div className="accuracyConclusion" role="status">
        {count === 0 ? <p>Aún no hay horas con mediciones y pronósticos disponibles para los tres plazos en este periodo.</p>
          : tied ? <p><strong>{tiedLabels}</strong> comparten la menor diferencia media en las horas comparadas.</p>
          : <p>El pronóstico de <strong>{winners[0]} horas</strong> fue el más cercano a la temperatura medida en las horas comparadas.</p>}
        <span>Cuanto menor es la diferencia, mayor es la precisión.</span>
      </div>
    </section>
  );
}

function History({ day, hour, compare, pending, local }) {
  const measured = day.observed[hour];
  return (
    <div className="history">
      <h2>Cómo cambió el pronóstico para las {clock(hour)}</h2>
      <p>Pronóstico de {local ? "Entre Horas" : "Open-Meteo"}. {Number.isFinite(measured)
        ? <>La estación registró <strong>{temperature(measured)}</strong> a esa hora.</>
        : pending ? "La medición de esa hora está pendiente." : "No hay una medición disponible para esa hora."}</p>
      <div className="cards">
        {[...leads].reverse().map(lead => {
          const error = signedDifference(day[lead][hour], measured);
          return (
            <button key={lead} onClick={() => compare(lead)}>
              <span>{lead} horas antes <ArrowRight size={20}/></span>
              <strong>{temperature(day[lead][hour])}</strong>
              {day.issued?.[lead]?.[hour] && <small className="issuedStamp">Emitido el {issuedLabel(day.issued[lead][hour])}</small>}
              Error · {pending && Number.isFinite(day[lead][hour]) ? "Pendiente" : signedTemperature(error)}
              <ErrorDirection error={error}/>
            </button>
          );
        })}
      </div>
    </div>
  );
}

export default function Atlas({ archive: initialArchive }) {
  const archive = useArchive(initialArchive);
  const [calendar, setCalendar] = useState(null);
  const local = archive.provider === "local";
  const archivedDates = Object.keys(archive.days).sort().reverse();
  const today = calendar?.today;
  const dates = today && !archive.days[today] ? [today, ...archivedDates] : archivedDates;
  const [chosenDate, setDate] = useState(null);
  const [chosenHour, setHour] = useState(null);
  const [lead, setLead] = useState("24");
  const [section, setSection] = useState("comparar");
  const date = dates.includes(chosenDate) ? chosenDate : (today ?? archivedDates[0]);
  const future = today && date > today;
  const isToday = date === today;
  const day = archive.days[date] ?? emptyDay;
  const lastMeasured = day.observed.findLastIndex(Number.isFinite);
  const firstForecast = day[lead].findIndex(Number.isFinite);
  const hour = chosenHour ?? (isToday ? (lastMeasured >= 0 ? lastMeasured : calendar.hour)
    : future && firstForecast >= 0 ? firstForecast : 15);
  const pending = !Number.isFinite(day.observed[hour]) && (future || (isToday && hour >= calendar.hour));
  const available = leads.filter(h => day[h].some(Number.isFinite));

  function selectDate(next) {
    setDate(next);
    if (next === today) setHour(null);
    if (local && next > today) {
      const options = leads.filter(h => archive.days[next]?.[h].some(Number.isFinite));
      if (options.length && !options.includes(lead)) setLead(options[0]);
      setHour(null);
    }
  }
  const stats = statistics(day, lead);

  useEffect(() => {
    const changeSection = () => {
      const hash = window.location.hash.slice(1);
      setSection(Object.hasOwn(sections, hash) ? hash : "comparar");
    };
    changeSection();
    window.addEventListener("hashchange", changeSection);
    const updateCalendar = () => setCalendar(limaCalendar());
    updateCalendar();
    const timer = window.setInterval(updateCalendar, 60 * 1000);
    return () => {
      window.removeEventListener("hashchange", changeSection);
      window.clearInterval(timer);
    };
  }, []);

  function navigate(event, key) {
    event.preventDefault();
    if (window.location.hash !== "#" + key) window.location.hash = key;
    setSection(key);
    document.getElementById("explorar").scrollIntoView({ block: "start" });
  }

  return (
    <>
      <header>
        <a className="brand" href="#" aria-label="Entre Horas, inicio">
          <img src="/marca.svg" width="106" height="50" alt=""/>ENTRE HORAS
        </a>
        <nav aria-label="Principal">
          {Object.entries(sections).map(([key, label]) => (
            <a key={key} href={"#" + key} aria-current={section === key ? "page" : undefined}
              onClick={event => navigate(event, key)}>{label}</a>
          ))}
        </nav>
      </header>
      <main id="inicio">
        <section className="hero">
          <div className="heroContent">
            <h1>El clima, hora por <span>hora.</span></h1>
            <p>Compara lo pronosticado con lo que realmente ocurrió.</p>
            <div className="actions">
              <a href="#comparar" onClick={event => navigate(event, "comparar")}>Explorar datos <ArrowRight/></a>
              <a href="#historial" onClick={event => navigate(event, "historial")}>Ver historial</a>
            </div>
          </div>
        </section>
        <section id="explorar">
          {section === "metodologia" ? <Methodology archive={archive}/> : (
            <>
              <div className="filters">
                <h2>{section === "comparar" ? "Explorar y comparar" : "Historial"}</h2>
                <Station/>
                <Filter kind="date" icon={CalendarDays} label="Fecha" value={date} onChange={selectDate}
                  options={dates.map(d => dateOption(d, calendar))}/>
                {section === "comparar" ? (
                  <Filter key="lead" kind="lead" icon={Layers} label="Anticipación" value={lead} onChange={setLead}
                    options={leads.map(h => leadOption(h, date, hour, local ? day.issued ?? {} : null))}/>
                ) : (
                  <Filter key="hour" kind="hour" icon={Clock3} label="Hora" value={hour} onChange={setHour}
                    options={day.observed.map((_, i) => ({ value: i, label: clock(i) }))}/>
                )}
              </div>
              {isToday && <div className="dayStatus" role="status">
                <strong>Hoy · En curso</strong>
                <span>{lastMeasured >= 0
                  ? `Última medición a las ${clock(lastMeasured)} · ${day.observed.filter(Number.isFinite).length} de 24 horas registradas.`
                  : "Aún no hay mediciones publicadas para hoy."} {lastMeasured < calendar.hour - 1
                    ? "Faltan lecturas recientes. Volvemos a consultar cada minuto."
                    : "La estación publica una lectura por hora."}</span>
                {lastMeasured >= 0 && chosenHour !== null && <button type="button" onClick={() => setHour(null)}
                  style={{color:"var(--sea)", textDecoration:"underline", background:"none", border:0, cursor:"pointer", font:"inherit"}}>
                  Seguir la última medición
                </button>}
              </div>}
              {local && (future || !available.includes(lead)) && <div className="dayStatus" role="status">
                <strong>{future ? "Medición pendiente" : "Registro propio"}</strong>
                <span>{available.length ? "Pronósticos disponibles a " + available.map(h => h + " h").join(", ") + "."
                  : date < archive.first[lead] ? "Las emisiones de " + lead + " h comienzan el " + dateLabel(archive.first[lead]) + "."
                  : "No hay pronósticos de Entre Horas para este día."}</span>
              </div>}
              {section === "historial" ? (
                <History local={local} day={day} hour={hour} pending={pending} compare={h => { setLead(h); window.location.hash = "comparar"; }}/>
              ) : (
                <>
                  <ComparisonGuide local={local} lead={lead} onMethod={event => navigate(event, "metodologia")}/>
                  <div className="dashboard">
                    <div className="graphPanel">
                      <h2>Temperatura por hora</h2>
                      <Chart predicted={day[lead]} observed={day.observed} hour={hour} selectHour={setHour}/>
                      <div className="legend"><span>Pronosticado</span><span>Medido</span></div>
                    </div>
                    <Detail day={day} hour={hour} setHour={setHour} lead={lead} pending={pending}/>
                  </div>
                  <div className="stats">
                    <div>Horas comparadas<strong>{stats.count} de 24</strong></div>
                    <div>Diferencia media absoluta<strong>{temperature(stats.mean)}</strong></div>
                    <div>Mayor diferencia<strong>{temperature(stats.largest)}{stats.count > 0 && " · " + clock(stats.peakHour)}</strong></div>
                  </div>
                  <DailyBehavior stats={stats} lead={lead} date={date}/>
                  <AccuracySummary days={archive.days} date={date}/>
                </>
              )}
            </>
          )}
          <footer>
            <span>Datos cargados hasta el {dateLabel(archivedDates[0])} · Hora de Lima</span>
            <span>{local ? <a href={archive.sources.forecast}>Modelo de Entre Horas</a> : <a href="https://open-meteo.com/">Open-Meteo</a>} · <a href="https://mesonet.agron.iastate.edu/sites/obhistory.php?station=SPJC&network=PE__ASOS">Iowa Environmental Mesonet</a></span>
          </footer>
        </section>
      </main>
    </>
  );
}
