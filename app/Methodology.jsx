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
  return (
    <div className="methodSources">
      <div className="methodSource methodForecast">
        <div className="methodSourceType"><span className="methodIcon"><Layers size={25} strokeWidth={1.65} aria-hidden="true"/></span><span>Pronóstico</span></div>
        <h3>Open-Meteo</h3>
        <p>Temperatura del aire a 2 metros, obtenida del archivo de pronósticos anteriores del proveedor. Se consultan tres anticipaciones para cada hora de interés.</p>
        <dl className="methodFacts">
          <div><dt>Anticipaciones</dt><dd>24, 48 y 72 horas</dd></div>
          <div><dt>Cuadrícula del modelo</dt><dd>{archive.grid.join(", ")}</dd></div>
          <div><dt>Temperatura</dt><dd>°C · valores con decimales</dd></div>
        </dl>
        <SourceLink href={sources.forecast}>Consultar la fuente de pronósticos</SourceLink>
      </div>
      <div className="methodSource methodObserved">
        <div className="methodSourceType"><span className="methodIcon"><MapPin size={25} strokeWidth={1.65} aria-hidden="true"/></span><span>Medición</span></div>
        <h3>Aeropuerto Jorge Chávez</h3>
        <p>Informes meteorológicos horarios de la estación SPJC, en el Callao, publicados por Iowa Environmental Mesonet (IEM).</p>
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

function ForecastTimeline() {
  return (
    <div className="methodTimelinePanel">
      <div className="methodTimelineIntro">
        <div>
          <h3>Una misma hora, tres pronósticos</h3>
          <p>La anticipación indica cuántas horas antes de la hora que queremos evaluar corresponde el pronóstico archivado.</p>
        </div>
        <span className="methodExample"><Clock3 size={17} aria-hidden="true"/> Ejemplo ilustrativo</span>
      </div>
      <ol className="methodTimeline">
        {timeline.map(({lead, day, kind}) => (
          <li className={`methodTime methodTime-${kind}`} key={lead}>
            <span className="methodTimeLead">{lead}</span>
            <span className="methodTimeDot" aria-hidden="true"/>
            <div className="methodTimeDate"><strong>{day}</strong><span>15:00</span></div>
          </li>
        ))}
      </ol>
      <p className="methodTimelineNote"><Info size={19} aria-hidden="true"/> Los tres pronósticos se refieren al martes a las 15:00. Se contrastan con una sola medición: la registrada a esa hora.</p>
    </div>
  );
}

function Process() {
  return (
    <div className="methodProcess">
      <div>
        <span className="methodStepIcon"><Layers size={25} strokeWidth={1.65} aria-hidden="true"/></span>
        <h3>Recolección</h3>
        <p>Consultamos los pronósticos archivados y los informes horarios de SPJC. Verificamos que cada informe corresponda a la estación y a la hora indicadas.</p>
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
        <p>Se cruzan los pronósticos con la medición correspondiente. Solo los pares completos entran en los cálculos; los demás quedan sin dato.</p>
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
          <p>Un error positivo indica sobreestimación; uno negativo, subestimación. Cero indica coincidencia con el valor reportado.</p>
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
  return (
    <article className="methodology" aria-labelledby="methodology-title">
      <div className="methodIntro">
        <div>
          <h2 id="methodology-title">Metodología</h2>
          <p className="methodIntroLead">Del pronóstico a la temperatura medida.</p>
          <p>Entre Horas evalúa qué tan cerca estuvieron los pronósticos de la temperatura registrada en el aeropuerto Jorge Chávez, hora por hora.</p>
        </div>
        <div className="methodIntroFacts">
          <span><MapPin size={20} aria-hidden="true"/> Callao · SPJC</span>
          <span><Clock3 size={20} aria-hidden="true"/> Hora de Lima (UTC−5)</span>
          <span><ThermometerSun size={20} aria-hidden="true"/> Temperatura en °C</span>
        </div>
      </div>

      <section className="methodSection" aria-labelledby="method-sources">
        <h2 id="method-sources">Fuentes de información</h2>
        <SourceCards archive={archive}/>
        <div className="methodNote"><Info size={21} strokeWidth={1.7} aria-hidden="true"/><p>La predicción se refiere a un punto de la cuadrícula meteorológica y la medición a una estación específica. Su ubicación y la resolución del modelo pueden influir en las diferencias; los resultados representan el entorno del aeropuerto, no necesariamente todo el Callao.</p></div>
      </section>

      <section className="methodSection" aria-labelledby="method-comparison">
        <h2 id="method-comparison">De los datos a la comparación</h2>
        <Process/>
        <ForecastTimeline/>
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
            <p>Los tres plazos se evalúan sobre <strong>las mismas horas</strong> con medición y los tres pronósticos disponibles. Gana el que tenga menor diferencia media absoluta; si los valores mínimos coinciden a dos decimales, se muestra un empate.</p>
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
          <div><Clock3 size={25} aria-hidden="true"/><h3>Actualización horaria</h3><p>El proceso automático busca las mediciones disponibles cada hora y consulta nuevamente los días recientes. La publicación puede demorarse según las fuentes y la ejecución programada.</p></div>
          <div><Check size={25} aria-hidden="true"/><h3>Cobertura y datos faltantes</h3><p>Las horas futuras quedan pendientes. Si un informe mezcla estaciones, excluimos esa medición. Ante una demora conservamos el último dato válido. Los huecos se dejan sin estimar y se excluyen del cálculo.</p></div>
          <div><ThermometerSun size={25} aria-hidden="true"/><h3>Precisión de la medición</h3><p>La temperatura observada se reporta en grados enteros, aunque el pronóstico tenga decimales. Una coincidencia significa igualdad con el dato publicado, no una exactitud física ilimitada.</p></div>
        </div>
        <p className="methodCurrent"><Info size={19} aria-hidden="true"/> En esta etapa, Entre Horas utiliza pronósticos de Open-Meteo. El modelo predictivo propio aún no está integrado.</p>
      </section>
    </article>
  );
}
