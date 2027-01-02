import { useState } from "react";
import PipelineStatus from "./PipelineStatus";
import { ArrowDownRight, ArrowRight, ArrowUpRight, CalendarDays, Check, Clock3, Info, Layers, MapPin, Minus, ThermometerSun } from "lucide-react";
import { signedDifference, signedTemperature, statistics, temperature } from "./temperature";

const sources = {
  forecast: "https://open-meteo.com/en/docs/previous-runs-api",
  observed: "https://mesonet.agron.iastate.edu/request/download.phtml?network=PE__ASOS",
  station: "https://mesonet.agron.iastate.edu/sites/site.php?network=PE__ASOS&station=SPJC",
};

const timeline = [
  { lead: "72 h", day: "Sábado", kind: "forecast" },
  { lead: "48 h", day: "Domingo", kind: "forecast" },
  { lead: "24 h", day: "Lunes", kind: "forecast" },
  { lead: "Medición", day: "Martes", kind: "observed" },
];

const demo = { "24": [26.5, 25.5, 26], observed: [26, 26, 26] };
const exampleStats = statistics(demo, "24");

function SourceLink({ href, children }) {
  return <a className="methodLink" href={href} target="_blank" rel="noreferrer">{children}<ArrowUpRight size={17} aria-hidden="true"/></a>;
}

function SourceCards({ archive }) {
  const local = archive.provider === "local";
  return (
    <div className="methodSources">
      <div className="methodSource methodForecast">
        <div className="methodSourceType"><span className="methodIcon"><Layers size={25} strokeWidth={1.65} aria-hidden="true"/></span><span>Pronóstico</span></div>
        {local ? <>
          <h3>Entre Horas</h3>
          <p>Modelos propios para el entorno del aeropuerto. Cada punto de la curva corresponde a una predicción guardada antes de la hora evaluada.</p>
          <dl className="methodFacts">
            <div><dt>Anticipaciones</dt><dd>24, 48 y 72 horas</dd></div>
            <div><dt>Variables por modelo</dt><dd>36</dd></div>
            <div><dt>Ubicación</dt><dd>Callao · SPJC</dd></div>
          </dl>
          <SourceLink href={archive.sources.forecast}>Consultar el método de predicción</SourceLink>
        </> : <>
        <h3>Open-Meteo</h3>
        <p>Temperatura del aire a 2 metros, obtenida del archivo de pronósticos anteriores del proveedor. Se consultan tres anticipaciones para cada hora de interés.</p>
        <dl className="methodFacts">
          <div><dt>Anticipaciones</dt><dd>24, 48 y 72 horas</dd></div>
          <div><dt>Cuadrícula del modelo</dt><dd>{archive.grid.join(", ")}</dd></div>
          <div><dt>Temperatura</dt><dd>°C · valores con decimales</dd></div>
        </dl>
        <SourceLink href={sources.forecast}>Consultar la fuente de pronósticos</SourceLink>
        </>}
      </div>
      <div className="methodSource methodObserved">
        <div className="methodSourceType"><span className="methodIcon"><MapPin size={25} strokeWidth={1.65} aria-hidden="true"/></span><span>Medición</span></div>
        <h3>Aeropuerto Jorge Chávez</h3>
        <p>Informes meteorológicos horarios de la estación SPJC, en el Callao, publicados por Iowa Environmental Mesonet (IEM). Si falta una lectura de hoy o de ayer, consultamos los reportes METAR del mismo aeropuerto en IEM y en el Aviation Weather Center de NOAA. El registro de AlanBot se actualiza por separado.</p>
        <dl className="methodFacts">
          <div><dt>Estación</dt><dd>SPJC · {archive.elevation} m s. n. m.</dd></div>
          <div><dt>Ubicación</dt><dd>{archive.coordinates.join(", ")}</dd></div>
          <div><dt>Temperatura</dt><dd>°C · precisión de grados enteros</dd></div>
        </dl>
        <SourceLink href={sources.station}>Ficha de la estación</SourceLink>
        <SourceLink href={sources.observed}>Consultar archivo de observaciones</SourceLink>
      </div>
    </div>
  );
}

// Validación fijada en los cortes de modelos/{,h48/,h72/}prueba_2026/metricas.csv.
const validation = [
  { lead: 24, day: "lunes", hours: "8.691", own: 0.633791, external: 1.100736 },
  { lead: 48, day: "domingo", hours: "8.690", own: 0.721232, external: 1.140575 },
  { lead: 72, day: "sábado", hours: "8.689", own: 0.762307, external: 1.169099 },
];

function LocalModel({ local }) {
  const [selection, setSelection] = useState(24);
  const result = validation.find(row => row.lead === selection);
  return (
    <section className="methodSection" aria-labelledby="method-local">
      <h2 id="method-local">Cómo pronostica Entre Horas</h2>
      <div className="modelStudy">
        <div className="modelStory">
          <h3>Una predicción desde el aeropuerto</h3>
          <p>Partimos de la última temperatura disponible en el Jorge Chávez. El modelo estima cuánto cambiará hasta la hora elegida según la humedad, el viento, la presión y la evolución de los días anteriores.</p>
          <p>Entrenamos un modelo por plazo con datos de 2022 a 2025. Cada uno combina 120 árboles de decisión que aprenden a corregir los errores de los anteriores. Solo usa observaciones de SPJC y el calendario.</p>
          <p>{local ? "Guardamos cada pronóstico antes de que llegue la medición. Una corrección de la estación puede cambiar el error, pero el pronóstico original se conserva." : "Mientras la web muestra Open-Meteo, guardamos en paralelo las predicciones de Entre Horas. Al llegar la medición, evaluamos ambas para la misma hora."}</p>
          <SourceLink href="https://github.com/alanperez2006/entre-horas/tree/main/datos/incremental/sombra">Ver la prueba en vivo</SourceLink>
        </div>
        <div className="modelStudyChart">
          <div className="studyTop">
            <h3>Prueba histórica</h3>
            <div className="studySwitch" role="group" aria-label="Anticipación de la prueba histórica">
              {validation.map(({ lead }) => (
                <button type="button" key={lead} aria-pressed={lead === selection}
                  onClick={() => setSelection(lead)}>{lead} h</button>
              ))}
            </div>
          </div>
          <p>Del 1 de enero al 29 de diciembre de 2026</p>
          <div aria-live="polite" aria-atomic="true">
            <p className="studyCaption">Error absoluto medio en {result.hours} horas comparables</p>
            {[["Entre Horas", result.own], ["Open-Meteo", result.external]].map(([label, value]) => (
              <div key={label} className="studyRow">
                <div>{label}<strong>{value.toFixed(3).replace(".", ",")} °C</strong></div>
                <div className="studyTrack"><span style={{width: (value / 1.25 * 100) + "%"}}/></div>
              </div>
            ))}
            <p className="studyReading">Para estimar la temperatura del martes a las 15:00 con {selection} h de anticipación, simulamos tener mediciones hasta el {result.day} a las 14:00.</p>
          </div>
          <p className="studyFoot">Una barra más corta indica menos error. La prueba usa datos archivados y supone una hora de demora en los informes.</p>
        </div>
      </div>
    </section>
  );
}

function ForecastTimeline({ local }) {
  return (
    <div className="methodTimelinePanel">
      <div className="methodTimelineIntro">
        <div>
          <h3>Una misma hora, tres pronósticos</h3>
          <p>{local ? "Cada plazo indica la anticipación mínima. El modelo emite durante la hora anterior al límite y guarda la hora real de emisión." : "El plazo indica con cuánta anticipación se hizo el pronóstico archivado para la hora elegida."}</p>
        </div>
        <span className="methodExample"><Clock3 size={17} aria-hidden="true"/> Ejemplo ilustrativo</span>
      </div>
      <ol className="methodTimeline">
        {timeline.map(({lead, day, kind}) => (
          <li className={`methodTime methodTime-${kind}`} key={lead}>
            <span className="methodTimeLead">{lead}</span>
            <span className="methodTimeDot" aria-hidden="true"/>
            <div className="methodTimeDate"><strong>{day}</strong><span>{local && kind === "forecast" ? "14:20" : "15:00"}</span></div>
          </li>
        ))}
      </ol>
      <p className="methodTimelineNote"><Info size={19} aria-hidden="true"/> Los tres pronósticos se comparan con la misma medición del martes a las 15:00.</p>
    </div>
  );
}

function Process({ local }) {
  return (
    <div className="methodProcess">
      <div>
        <span className="methodStepIcon"><Layers size={25} strokeWidth={1.65} aria-hidden="true"/></span>
        <h3>Recolección</h3>
        <p>{local ? "Guardamos la primera predicción emitida para cada hora y plazo. Si falta, la dejamos sin dato." : "Consultamos el archivo de Open-Meteo y los informes horarios de SPJC."} Verificamos la estación y la hora de cada medición.</p>
      </div>
      <ArrowRight className="methodProcessArrow" aria-hidden="true"/>
      <div>
        <span className="methodStepIcon"><Clock3 size={25} strokeWidth={1.65} aria-hidden="true"/></span>
        <h3>Alineación</h3>
        <p>Ambas fuentes se organizan por fecha y hora de Lima (UTC−5). Cada día tiene 24 posiciones, de 00:00 a 23:00.</p>
      </div>
      <ArrowRight className="methodProcessArrow" aria-hidden="true"/>
      <div>
        <span className="methodStepIcon"><Check size={25} strokeWidth={1.65} aria-hidden="true"/></span>
        <h3>Comparación</h3>
        <p>Se cruzan los pronósticos con la medición correspondiente. Los cálculos solo incluyen horas con ambos valores.</p>
      </div>
    </div>
  );
}

function MetricExample() {
  return (
    <>
      <div className="methodMetrics">
        <div className="methodMetric">
          <h3>Diferencia absoluta</h3>
          <div className="methodFormula">| Pronosticado − Medido |</div>
          <p>Distancia entre ambos valores, sin importar si el pronóstico quedó por debajo o por encima.</p>
        </div>
        <div className="methodMetric">
          <h3>Error con signo</h3>
          <div className="methodFormula">Pronosticado − Medido</div>
          <p>Si es positivo, el pronóstico fue mayor que la medición. Si es negativo, fue menor. Cero indica coincidencia con el valor reportado.</p>
        </div>
      </div>
      <div className="methodWorked">
        <div className="methodWorkedTop">
          <h3>Así se calculan los indicadores</h3>
          <span className="methodExample">Tres horas ilustrativas</span>
        </div>
        <div className="methodTableWrap">
          <table className="methodTable">
            <thead><tr><th scope="col">Hora</th><th scope="col">Pronóstico</th><th scope="col">Medición</th><th scope="col">Error</th><th scope="col">Diferencia</th></tr></thead>
            <tbody>
              {demo["24"].map((predicted, i) => {
                const observed = demo.observed[i];
                const error = signedDifference(predicted, observed);
                const kind = error > 0 ? "above" : error < 0 ? "below" : "equal";
                const Icon = error > 0 ? ArrowUpRight : error < 0 ? ArrowDownRight : Minus;
                return <tr key={i}><th scope="row">{`1${i + 3}:00`}</th><td className="methodTableForecast">{temperature(predicted)}</td><td>{temperature(observed)}</td><td><span className={`methodError direction-${kind}`}><Icon size={16} aria-hidden="true"/>{signedTemperature(error)}</span></td><td>{temperature(Math.abs(error))}</td></tr>;
              })}
            </tbody>
          </table>
        </div>
        <div className="methodResults">
          <div>
            <span>Diferencia media absoluta</span>
            <strong>{exampleStats.mean.toFixed(2).replace(".", ",") + " °C"}</strong>
            <small>Promedio de las diferencias absolutas. Cuanto menor, mejor.</small>
          </div>
          <div>
            <span>Error medio con signo (sesgo)</span>
            <strong>{signedTemperature(exampleStats.bias, 2)}</strong>
            <small>Promedio de los errores positivos y negativos.</small>
          </div>
          <div>
            <span>Mayor diferencia</span>
            <strong>{temperature(exampleStats.largest)}</strong>
            <small>La mayor distancia frente a la medición entre las horas comparadas.</small>
          </div>
        </div>
        <p className="methodWorkedNote"><Info size={19} aria-hidden="true"/> Aunque el sesgo es cero en este ejemplo, hay errores en dos horas. Por eso también se evalúa la diferencia media absoluta. Estos valores son didácticos, no registros meteorológicos.</p>
      </div>
    </>
  );
}

export default function Methodology({ archive }) {
  const local = archive.provider === "local";
  return (
    <article className="methodology" aria-labelledby="methodology-title">
      <div className="methodIntro">
        <div>
          <h2 id="methodology-title">Metodología</h2>
          <p className="methodIntroLead">Del pronóstico a la temperatura medida.</p>
          <p>En «Pronosticado» ves las estimaciones de <strong>{local ? "Entre Horas" : "Open-Meteo"}</strong>. En «Medido» ves la temperatura que registró el aeropuerto Jorge Chávez para esa misma hora.</p>
        </div>
        <div className="methodIntroFacts">
          <span><MapPin size={20} aria-hidden="true"/> Callao · SPJC</span>
          <span><Clock3 size={20} aria-hidden="true"/> Hora de Lima (UTC−5)</span>
          <span><ThermometerSun size={20} aria-hidden="true"/> Temperatura en °C</span>
        </div>
      </div>

      <section className="methodSection" aria-labelledby="method-sources">
        <h2 id="method-sources">De dónde salen los datos</h2>
        <SourceCards archive={archive}/>
        <div className="methodNote"><Info size={21} strokeWidth={1.7} aria-hidden="true"/><p>{!local && "El punto de la cuadrícula de Open-Meteo puede estar a cierta distancia de la estación. "}Los resultados describen el entorno del aeropuerto y pueden variar en otros lugares del Callao.</p></div>
      </section>

      <LocalModel local={local}/>

      <section className="methodSection" aria-labelledby="method-comparison">
        <h2 id="method-comparison">De los datos a la comparación</h2>
        <Process local={local}/>
        <ForecastTimeline local={local}/>
      </section>

      <section className="methodSection" aria-labelledby="method-metrics">
        <h2 id="method-metrics">Cómo medimos el error</h2>
        <MetricExample/>
      </section>

      <section className="methodSection" aria-labelledby="method-precision">
        <h2 id="method-precision">Cómo interpretamos los resultados</h2>
        <div className="methodInterpretation">
          <div className="methodInterpretCard">
            <h3>Comportamiento diario</h3>
            <ul className="methodDirections">
              <li><ArrowUpRight className="direction-above" size={20} aria-hidden="true"/><span><strong>Por encima:</strong> el pronóstico supera la medición.</span></li>
              <li><ArrowDownRight className="direction-below" size={20} aria-hidden="true"/><span><strong>Por debajo:</strong> el pronóstico es menor a la medición.</span></li>
              <li><Minus className="direction-equal" size={20} aria-hidden="true"/><span><strong>Coincidencia:</strong> ambos valores son iguales.</span></li>
            </ul>
            <p>Se cuentan las horas de cada tipo para el día y la anticipación seleccionados.</p>
          </div>
          <div className="methodInterpretCard">
            <h3>Precisión por anticipación</h3>
            <p>Los tres plazos se evalúan sobre <strong>las mismas horas</strong> con medición y los tres pronósticos disponibles. Gana el que tenga menor diferencia media absoluta. Si los mínimos coinciden a dos decimales, se muestra un empate.</p>
            <div className="methodPeriods">
              <div><CalendarDays size={18} aria-hidden="true"/><strong>Día</strong><span>Hasta 24 horas del día elegido.</span></div>
              <div><CalendarDays size={18} aria-hidden="true"/><strong>7 días</strong><span>Hasta 168 horas, contando el día elegido y los seis anteriores.</span></div>
            </div>
          </div>
        </div>
      </section>

      <section className="methodSection methodQuality" aria-labelledby="method-quality">
        <h2 id="method-quality">Actualización y calidad de los datos</h2>
        <div className="methodQualityGrid">
          <div><Clock3 size={25} aria-hidden="true"/><h3>Actualización horaria</h3><p>La página consulta las mediciones al abrirla y cada minuto mientras está visible. El aeropuerto publica un informe por hora. AlanBot guarda el historial y los pronósticos por separado.</p></div>
          <div><Check size={25} aria-hidden="true"/><h3>Cobertura y datos faltantes</h3><p>Las horas futuras quedan pendientes. Si un informe mezcla estaciones, excluimos esa medición. Ante una demora conservamos el último dato válido. Los huecos se dejan sin estimar y se excluyen del cálculo.</p></div>
          <div><ThermometerSun size={25} aria-hidden="true"/><h3>Precisión de la medición</h3><p>La temperatura observada se reporta en grados enteros, aunque el pronóstico tenga decimales. Una coincidencia significa igualdad con el dato publicado, no una exactitud física ilimitada.</p></div>
        </div>
        <p className="methodCurrent"><Info size={19} aria-hidden="true"/> {local ? "Los cálculos usan los valores originales antes de redondearlos para la pantalla. Si falta una predicción propia, la hora queda sin comparar." : "Las métricas de Comparar e Historial corresponden a Open-Meteo. Los resultados de la prueba de Entre Horas se calculan por separado."}</p>
      </section>
      <PipelineStatus/>
    </article>
  );
}
