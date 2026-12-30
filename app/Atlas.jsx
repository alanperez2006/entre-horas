"use client";

import { useEffect, useState } from "react";
import { ArrowRight, CalendarDays, ChevronDown, Clock3, ChevronLeft, ChevronRight, Layers, MapPin, ThermometerSun, Info, Check, ArrowUpRight, ArrowDownRight, Minus } from "lucide-react";
import Chart from "./Chart";
import Filter from "./Filter";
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
      request?.abort();
      request = new AbortController();
      try {
        const response = await fetch("/api/temperaturas", { cache: "no-store", signal: request.signal });
        if (!response.ok) return;
        const latest = await response.json();
        if (active && latest.station === initialArchive.station && Object.keys(latest.days || {}).length) {
          setArchive(latest);
        }
      } catch {
        // Ante una interrupción, se mantienen los últimos datos disponibles.
      }
    }
    const timer = window.setInterval(refresh, 5 * 60 * 1000);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      active = false;
      request?.abort();
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", refresh);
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

function leadOption(value, date, hour) {
  const days = Number(value) / 24;
  // Lima usa UTC−5 todo el año. Restamos días completos y conservamos la hora elegida.
  const issued = new Date(date + "T12:00:00Z");
  issued.setUTCDate(issued.getUTCDate() - days);
  return {
    value, label: value + " h de anticipación", badge: value + " h",
    title: days === 1 ? "1 día antes" : days + " días antes",
    detail: shortDate.format(issued) + " · " + clock(hour),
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
  const measured = day.observed[hour];
  const error = signedDifference(prediction, measured);
  return (
    <aside>
      <div className="detailHeader">
        <h3>Detalle · {clock(hour)}</h3>
        <ThermometerSun size={42} strokeWidth={1.5} aria-hidden="true"/>
      </div>
      <div className="reading">Pronosticado <strong className="predicted">{temperature(prediction)}</strong></div>
      <div className="reading">Medido <strong>{pending ? "Pendiente" : temperature(measured)}</strong></div>
      <div className="hourError">
        <div className="reading difference">Error <strong className={error === null ? undefined : error > 0 ? "direction-above" : error < 0 ? "direction-below" : "direction-equal"}>{pending ? "Pendiente" : signedTemperature(error)}</strong></div>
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

function ComparisonGuide({ lead, onMethod }) {
  return (
    <div className="comparisonGuide">
      <Info aria-hidden="true" size={22} strokeWidth={1.7}/>
      <p><strong>¿Qué estás comparando?</strong> Para cada hora del día elegido, comparamos la temperatura medida en el aeropuerto con el pronóstico de <strong>{lead} horas antes.</strong></p>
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

function History({ day, hour, compare, pending }) {
  const measured = day.observed[hour];
  return (
    <div className="history">
      <h2>Cómo cambió el pronóstico para las {clock(hour)}</h2>
      <p>{Number.isFinite(measured)
        ? <>La estación registró <strong>{temperature(measured)}</strong> a esa hora.</>
        : pending ? "La medición de esa hora está pendiente." : "No hay una medición disponible para esa hora."}</p>
      <div className="cards">
        {[...leads].reverse().map(lead => {
          const error = signedDifference(day[lead][hour], measured);
          return (
            <button key={lead} onClick={() => compare(lead)}>
              <span>{lead} horas antes <ArrowRight size={20}/></span>
              <strong>{temperature(day[lead][hour])}</strong>
              Error · {pending ? "Pendiente" : signedTemperature(error)}
              <ErrorDirection error={error}/>
            </button>
          );
        })}
      </div>
    </div>
  );
}

function Method({ archive }) {
  return (
    <article>
      <h2>Cómo hacemos la comparación</h2>
      <h3>Pronóstico</h3>
      <p>Consultamos los pronósticos archivados por <a href="https://open-meteo.com/en/docs/previous-runs-api">Open-Meteo</a>
        {" "}con 24, 48 y 72 horas de anticipación. Por ejemplo, para las 15:00 del martes, puedes ver qué se esperaba el lunes (24 h antes), el domingo (48 h antes) o el sábado (72 h antes) a las 15:00. En los tres casos se compara con la misma medición del martes.</p>
      <h3>Medición</h3>
      <p>Usamos los informes horarios del aeropuerto Jorge Chávez (SPJC) publicados por
        {" "}<a href="https://mesonet.agron.iastate.edu/request/download.phtml?network=PE__ASOS">Iowa Environmental Mesonet</a>.
        Las temperaturas de la estación se reportan en grados enteros. Todas las horas corresponden a Lima (UTC−5).</p>
      <p>La estación está en {archive.coordinates.join(", ")} a {archive.elevation} m de altitud.
        El punto de la cuadrícula del modelo está en {archive.grid.join(", ")}.
        Esta distancia también puede influir en la diferencia. La comparación representa el entorno del aeropuerto.</p>
      <p>El día actual se actualiza cada hora conforme se publican las mediciones. Los pronósticos cubren las 24 horas cuando están disponibles. Las horas futuras y las mediciones pendientes permanecen sin valor hasta que la estación publique el informe correspondiente.</p>
      <h3>Diferencia absoluta</h3>
      <p>Si se pronosticaron 29,9 °C y se midieron 30 °C, la diferencia es 0,1 °C.
        El promedio diario considera solo las horas con ambos valores. Dejamos un espacio en la curva cuando falta un registro.</p>
      <h3>Dirección del error</h3>
      <p>El error es la temperatura pronosticada menos la medida. Un valor positivo indica un pronóstico por encima de la medición, uno negativo indica que quedó por debajo y cero indica coincidencia. El comportamiento diario cuenta las horas de cada tipo para la anticipación seleccionada, excluyendo las horas sin datos comparables.</p>
      <p>El error medio con signo (sesgo) promedia esos errores. Los positivos y negativos pueden compensarse, por lo que un sesgo cercano a cero no implica necesariamente una alta precisión. La diferencia media absoluta sigue midiendo cuánto se aleja el pronóstico sin que unos errores cancelen a otros.</p>
      <h3>Precisión por anticipación</h3>
      <p>Para comparar los tres plazos, usamos únicamente horas con una medición y los tres pronósticos. Calculamos la diferencia media absoluta de cada plazo sobre esas mismas horas. El periodo de 7 días incluye el día elegido y los seis anteriores. Las diferencias se muestran con dos decimales y, si los resultados mínimos coinciden a esa precisión, se indica un empate.</p>
    </article>
  );
}

export default function Atlas({ archive: initialArchive }) {
  const archive = useArchive(initialArchive);
  const [calendar, setCalendar] = useState(null);
  const archivedDates = Object.keys(archive.days).sort().reverse();
  const today = calendar?.today;
  const dates = today && !archive.days[today] ? [today, ...archivedDates] : archivedDates;
  const [chosenDate, setDate] = useState(null);
  const [chosenHour, setHour] = useState(null);
  const [lead, setLead] = useState("24");
  const [section, setSection] = useState("comparar");
  const date = chosenDate ?? dates[0];
  const isToday = date === today;
  const day = archive.days[date] ?? emptyDay;
  const lastMeasured = day.observed.findLastIndex(Number.isFinite);
  const hour = chosenHour ?? (isToday ? (lastMeasured >= 0 ? lastMeasured : calendar.hour) : 15);
  const pending = isToday && !Number.isFinite(day.observed[hour]) && hour >= calendar.hour;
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
          {section === "metodologia" ? <Method archive={archive}/> : (
            <>
              <div className="filters">
                <h2>{section === "comparar" ? "Explorar y comparar" : "Historial"}</h2>
                <Station/>
                <Filter kind="date" icon={CalendarDays} label="Fecha" value={date} onChange={setDate}
                  options={dates.map(d => dateOption(d, calendar))}/>
                {section === "comparar" ? (
                  <Filter key="lead" kind="lead" icon={Layers} label="Anticipación" value={lead} onChange={setLead}
                    options={leads.map(h => leadOption(h, date, hour))}/>
                ) : (
                  <Filter key="hour" kind="hour" icon={Clock3} label="Hora" value={hour} onChange={setHour}
                    options={day.observed.map((_, i) => ({ value: i, label: clock(i) }))}/>
                )}
              </div>
              {isToday && <div className="dayStatus" role="status">
                <strong>Hoy · En curso</strong>
                <span>{lastMeasured >= 0
                  ? `Última medición a las ${clock(lastMeasured)} · ${day.observed.filter(Number.isFinite).length} de 24 horas registradas.`
                  : "Aún no hay mediciones publicadas para hoy."} Actualización cada hora.</span>
              </div>}
              {section === "historial" ? (
                <History day={day} hour={hour} pending={pending} compare={h => { setLead(h); window.location.hash = "comparar"; }}/>
              ) : (
                <>
                  <ComparisonGuide lead={lead} onMethod={event => navigate(event, "metodologia")}/>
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
            <span><a href="https://open-meteo.com/">Open-Meteo</a> · <a href="https://mesonet.agron.iastate.edu/sites/obhistory.php?station=SPJC&network=PE__ASOS">Iowa Environmental Mesonet</a></span>
          </footer>
        </section>
      </main>
    </>
  );
}
