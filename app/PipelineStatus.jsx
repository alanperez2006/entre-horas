"use client";

import { useEffect, useState } from "react";
import { Activity, ArrowUpRight, Clock3, Radio } from "lucide-react";

const fmt = new Intl.DateTimeFormat("es-PE", {day:"numeric", month:"short", hour:"2-digit", minute:"2-digit",hourCycle:"h23",timeZone:"America/Lima"});
const time = stamp => stamp ? fmt.format(new Date(stamp)) : "Sin registro";
const states = {ok:["Disponible","good"], parcial:["Parcial","warn"], fallo:["Falló","bad"], error:["Error","bad"], pendiente:["Pendiente","warn"], limite:["Límite de solicitudes","warn"], demora:["Demora de la fuente","warn"], sin_consulta:["Sin consulta","neutral"], sin_registro:["Sin registro","neutral"]};
const sourceLabels = {iem:"Mediciones del Jorge Chávez", meteo:"Open-Meteo · Histórico", gfs:"Open-Meteo · GFS histórico", gfs_global_run:"GFS · Ciclos identificados"};
const leads = ["24","48","72"];
const url = "https://github.com/alanperez2006/entre-horas/tree/main/datos/incremental/monitoreo";

function State({value, emissions=false, complete=false}) {
  const [label,kind] = states[value] ?? states.sin_registro;
  return <span className={"pipelineState "+kind}><i aria-hidden="true"/>{value==="ok" ? complete ? "Completa" : emissions ? "Guardado" : label : label}</span>;
}

export default function PipelineStatus() {
  const [data,setData] = useState(null);
  const [error,setError] = useState(false);
  const [now,setNow] = useState(null);
  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    async function refresh() {
      try {
        const response = await fetch("/api/estado",{cache:"no-store",signal:controller.signal});
        if (!response.ok) throw Error("Estado no disponible");
        const body = await response.json();
        if (active && body.version === 1) {setData(body);setError(false);}
      } catch {
        if(active) setError(true);
      }
      if(active) setNow(Date.now());
    }
    refresh();
    const timer = setInterval(refresh,300000);
    return () => {active=false;controller.abort();clearInterval(timer);};
  },[]);
  const last = data?.ultima;
  const automatic = data?.ultima_automatica;
  const w = data?.ventana;
  const scheduleStart = data?.inicio_seguimiento ? new Date(data.inicio_seguimiento).getTime()+20*60000 : null;
  const expected = automatic?.inicio ? new Date(automatic.inicio).getTime()+90*60000 : scheduleStart ? scheduleStart+40*60000 : null;
  const delayed = now && expected && now>expected;
  const age = last?.ultima_medicion && now ? Math.max(0,Math.floor((now-new Date(last.ultima_medicion).getTime())/60000)) : null;
  const staleReading = last?.inicio && (!last.ultima_medicion || last.ultima_medicion.slice(0,13) < last.inicio.slice(0,13));
  return (
    <section className="methodSection" aria-labelledby="pipeline-title">
      <h2 id="pipeline-title">Estado de actualización</h2>
      <div className="pipelinePanel">
        <div className="pipelineHeader">
          <div><h3><Activity size={24} aria-hidden="true"/> Seguimiento del proceso horario</h3><p>Registro de AlanBot · Hora de Lima</p></div>
          {last && <State complete value={delayed ? "demora" : last.estado === "ok" && staleReading ? "pendiente" : last.estado}/>}
        </div>
        {!last ? <p>{error ? "El registro de estado no está disponible en este momento." : data ? "El primer registro de monitoreo aparecerá tras una ejecución del pipeline." : "Cargando el último registro…"}</p> : <>
          {delayed && <p className="pipelineWarning" role="status">No hay un registro reciente de AlanBot. Puede haber una demora en la ejecución o publicación.</p>}
          {error && <p className="pipelineWarning">No se pudo consultar el estado actualizado. Se muestra el último registro disponible.</p>}
          <div className="pipelineFacts">
            <div><span>Última ejecución registrada</span><strong>{time(last.inicio)}</strong><small>{last.ejecutor} · {last.duracion_s} s de ejecución</small></div>
            <div><span>Última ejecución de AlanBot</span><strong>{time(automatic?.inicio)}</strong><small>{automatic?.retraso_s != null ? "Desfase respecto al horario: "+Math.round(automatic.retraso_s/60)+" min" : "Desfase no registrado"}</small></div>
            <div><span>Última medición archivada</span><strong>{time(last.ultima_medicion)}</strong><small>{age != null ? "Antigüedad: "+Math.floor(age/60)+" h "+age%60+" min" : "Antigüedad pendiente"}</small></div>
          </div>
          <div className="pipelineColumns">
            <div>
              <h3><Radio size={20} aria-hidden="true"/> Fuentes de datos</h3>
              <dl className="pipelineRows">{Object.entries(sourceLabels).map(([key,label])=><div key={key}><dt>{label}</dt><dd><State value={last.fuentes[key]}/></dd></div>)}</dl>
            </div>
            <div>
              <h3><Clock3 size={20} aria-hidden="true"/> Última ronda de pronósticos</h3>
              <table className="pipelineTable">
                <thead><tr><th>Plazo</th><th>Entre Horas</th><th>Open-Meteo en vivo</th></tr></thead>
                <tbody>{leads.map(h=><tr key={h}><th scope="row">{h} h</th><td><State emissions value={last.emisiones[h].local}/></td><td><State emissions value={last.emisiones[h].referencia}/></td></tr>)}</tbody>
              </table>
              <p className="pipelineEval">Evaluación de los modelos <State value={last.evaluacion}/></p>
            </div>
          </div>
          <div className="pipelineCoverage">
            <h3>Últimas 24 horas cerradas</h3>
            {data.advertencia ? <p>No se pudo verificar el diario de emisiones.</p> : !w?.horas ? <p>Aún no hay horas completas desde el inicio del seguimiento.</p> : <>
              <div className="pipelineWindow"><strong>{w.con_ejecucion} de {w.horas} horas con registro de AlanBot</strong><span>{w.horas-w.con_ejecucion} sin registro</span></div>
              <div className="pipelineSlots" style={{gridTemplateColumns:"repeat("+w.horas+", minmax(0, 1fr))"}} aria-label="Horas con registro de AlanBot">{w.detalle.map(x=><span key={x.hora} title={time(x.hora)+" · "+(x.ejecucion?"Con registro":"Sin registro")} className={x.ejecucion?"present":"absent"}/>)}</div>
              <table className="pipelineTable pipelineCoverageTable"><thead><tr><th>Plazo</th><th>Emisiones propias</th><th>Referencias en vivo</th></tr></thead><tbody>{leads.map(h=><tr key={h}><th scope="row">{h} h</th><td>{w.emisiones[h].local} de {w.horas}</td><td>{w.emisiones[h].referencia} de {w.horas}</td></tr>)}</tbody></table>
              <p className="pipelineEval">Corte del registro {time(w.hasta)}. Una hora sin registro indica falta de evidencia de ejecución publicada.</p>
            </>}
          </div>
        </>}
        <a className="methodLink" href={url} target="_blank" rel="noreferrer">Consultar el registro de operación <ArrowUpRight size={17} aria-hidden="true"/></a>
      </div>
    </section>
  );
}
