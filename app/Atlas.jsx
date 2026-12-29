"use client";

import { useEffect, useState } from "react";
import { ArrowRight, CalendarDays, ChevronDown, ChevronLeft, ChevronRight, Layers, MapPin, ThermometerSun } from "lucide-react";
import Chart from "./Chart";
import { clock, difference, statistics, temperature } from "./temperature";

const sections = { comparar: "Comparar", historial: "Historial", metodologia: "Metodología" };
const leads = ["24", "48", "72"];
const dateLabel = date => new Date(date + "T12:00:00Z").toLocaleDateString("es-PE", {
  day: "numeric", month: "short", year: "numeric", timeZone: "America/Lima",
});

function Filter({ icon: Icon, label, value, onChange, children }) {
  return (
    <label className="filter">
      <Icon aria-hidden="true" />
      <select aria-label={label} value={value} onChange={event => onChange(event.target.value)}>
        {children}
      </select>
      <ChevronDown aria-hidden="true" />
    </label>
  );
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

function Detail({ day, hour, setHour, lead }) {
  const prediction = day[lead][hour];
  const measured = day.observed[hour];
  return (
    <aside>
      <div className="detailHeader">
        <h3>Detalle · {clock(hour)}</h3>
        <ThermometerSun size={42} strokeWidth={1.5} aria-hidden="true"/>
      </div>
      <div className="reading">Pronosticado <strong className="predicted">{temperature(prediction)}</strong></div>
      <div className="reading">Medido <strong>{temperature(measured)}</strong></div>
      <div className="reading difference">Diferencia <strong>{temperature(difference(prediction, measured))}</strong></div>
      <div className="hourButtons">
        <button aria-label="Hora anterior" disabled={hour === 0} onClick={() => setHour(hour - 1)}><ChevronLeft/></button>
        <span>Hora de Lima</span>
        <button aria-label="Hora siguiente" disabled={hour === 23} onClick={() => setHour(hour + 1)}><ChevronRight/></button>
      </div>
    </aside>
  );
}

function History({ day, hour, compare }) {
  return (
    <div className="history">
      <h2>Cómo cambió el pronóstico para las {clock(hour)}</h2>
      <p>La estación registró <strong>{temperature(day.observed[hour])}</strong> a esa hora.</p>
      <div className="cards">
        {[...leads].reverse().map(lead => (
          <button key={lead} onClick={() => compare(lead)}>
            <span>{lead} horas antes <ArrowRight size={20}/></span>
            <strong>{temperature(day[lead][hour])}</strong>
            Diferencia · {temperature(difference(day[lead][hour], day.observed[hour]))}
          </button>
        ))}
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
        {" "}con 24, 48 y 72 horas de anticipación. Cada plazo se refiere a la hora que elegiste. El historial muestra esos tres cortes.</p>
      <h3>Medición</h3>
      <p>Usamos los informes horarios del aeropuerto Jorge Chávez (SPJC) publicados por
        {" "}<a href="https://mesonet.agron.iastate.edu/request/download.phtml?network=PE__ASOS">Iowa Environmental Mesonet</a>.
        Las temperaturas de la estación se reportan en grados enteros. Todas las horas corresponden a Lima (UTC−5).</p>
      <p>La estación está en {archive.coordinates.join(", ")} a {archive.elevation} m de altitud.
        El punto de la cuadrícula del modelo está en {archive.grid.join(", ")}.
        Esta distancia también puede influir en la diferencia. La comparación representa el entorno del aeropuerto.</p>
      <h3>Diferencia absoluta</h3>
      <p>Si se pronosticaron 29,9 °C y se midieron 30 °C, la diferencia es 0,1 °C.
        El promedio diario considera solo las horas con ambos valores. Dejamos un espacio en la curva cuando falta un registro.</p>
    </article>
  );
}

export default function Atlas({ archive }) {
  const dates = Object.keys(archive.days).sort().reverse();
  const [date, setDate] = useState(dates[0]);
  const [hour, setHour] = useState(15);
  const [lead, setLead] = useState("24");
  const [section, setSection] = useState("comparar");
  const [yesterday, setYesterday] = useState("");
  const day = archive.days[date];
  const stats = statistics(day, lead);

  useEffect(() => {
    const changeSection = () => {
      const hash = window.location.hash.slice(1);
      setSection(Object.hasOwn(sections, hash) ? hash : "comparar");
    };
    changeSection();
    window.addEventListener("hashchange", changeSection);
    setYesterday(new Date(Date.now() - 86400000).toLocaleDateString("sv-SE", { timeZone: "America/Lima" }));
    return () => window.removeEventListener("hashchange", changeSection);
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
                <Filter icon={CalendarDays} label="Fecha" value={date} onChange={setDate}>
                  {dates.map(d => <option key={d} value={d}>{d === yesterday ? "Ayer" : dateLabel(d)}</option>)}
                </Filter>
                {section === "comparar" ? (
                  <Filter icon={Layers} label="Anticipación" value={lead} onChange={setLead}>
                    {leads.map(h => <option key={h} value={h}>{h} h de anticipación</option>)}
                  </Filter>
                ) : (
                  <Filter icon={Layers} label="Hora" value={hour} onChange={h => setHour(Number(h))}>
                    {day.observed.map((_, i) => <option key={i} value={i}>{clock(i)}</option>)}
                  </Filter>
                )}
              </div>
              {section === "historial" ? (
                <History day={day} hour={hour} compare={h => { setLead(h); window.location.hash = "comparar"; }}/>
              ) : (
                <>
                  <div className="dashboard">
                    <div className="graphPanel">
                      <h2>Temperatura por hora</h2>
                      <Chart predicted={day[lead]} observed={day.observed} hour={hour} selectHour={setHour}/>
                      <div className="legend"><span>Pronosticado</span><span>Medido</span></div>
                    </div>
                    <Detail day={day} hour={hour} setHour={setHour} lead={lead}/>
                  </div>
                  <div className="stats">
                    <div>Horas comparadas<strong>{stats.count} de 24</strong></div>
                    <div>Diferencia media absoluta<strong>{temperature(stats.mean)}</strong></div>
                    <div>Mayor diferencia<strong>{temperature(stats.largest)}{stats.count > 0 && " · " + clock(stats.peakHour)}</strong></div>
                  </div>
                </>
              )}
            </>
          )}
          <footer>
            <span>Datos hasta el {dateLabel(dates[0])} · Hora de Lima</span>
            <span><a href="https://open-meteo.com/">Open-Meteo</a> · <a href="https://mesonet.agron.iastate.edu/sites/obhistory.php?station=SPJC&network=PE__ASOS">Iowa Environmental Mesonet</a></span>
          </footer>
        </section>
      </main>
    </>
  );
}
