import { useEffect, useRef, useState } from "react";
import { clock, temperature } from "./temperature";

export default function Chart({ predicted, observed, hour, selectHour }) {
  const panel = useRef(null);
  const [width, setWidth] = useState(945);
  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(Math.round(entry.contentRect.width)));
    observer.observe(panel.current);
    return () => observer.disconnect();
  }, []);

  const small = width < 620;
  const height = small ? 240 : Math.min(300, Math.max(245, width * .29));
  const left = small ? 38 : 84;
  const right = width - (small ? 19 : 26);
  const top = 17;
  const bottom = height - 59;
  const x = i => left + i * (right - left) / 23;
  const values = [...predicted, ...observed].filter(Number.isFinite);
  if (!values.length) values.push(0);
  const low = Math.floor(Math.min(...values)) - 1;
  const step = Math.max(1, Math.ceil((Math.max(...values) + .5 - low) / 7));
  const intervals = Math.max(3, Math.ceil((Math.max(...values) + .5 - low) / step));
  const y = val => bottom - (val - low) * (bottom - top) / (intervals * step);
  const labelX = Math.min(width - 31, Math.max(31, x(hour)));
  const tickSpacing = small ? (width < 420 ? 6 : 4) : 2;

  function onPointer(event) {
    const offset = event.clientX - panel.current.getBoundingClientRect().left;
    selectHour(Math.max(0, Math.min(23, Math.round((offset - left) * 23 / (right - left)))));
  }

  return (
    <div className="chart" ref={panel} onPointerDown={onPointer}
      onPointerMove={e => { if (e.pointerType === "mouse" || e.buttons) onPointer(e); }}>
      <svg aria-hidden="true" width="100%" height={height}>
        {!small && <text transform={'translate(15 ' + (top + bottom) / 2 + ') rotate(-90)'}>Temperatura (°C)</text>}
        {Array.from({ length: intervals + 1 }, (_, i) => low + i * step).map(tick => (
          <g key={tick}>
            <line x1={left - 6} x2={right + 6} y1={y(tick)} y2={y(tick)} className="gridline"/>
            <text x={left - 23} y={y(tick) + 5}>{tick}{small && "°"}</text>
          </g>
        ))}
        {predicted.map((_, i) => (i % tickSpacing === 0 || (small && i === 23 && width < 420)) && (
          <g key={i}>
            <line x1={x(i)} x2={x(i)} y1={top} y2={bottom} className="gridline"/>
            {i !== hour &&
              <text x={x(i)} y={bottom + 20}>{clock(i)}</text>}
          </g>
        ))}
        <path d={'M' + (left - 6) + ' ' + top + 'V' + bottom + 'H' + (right + 6)} stroke="currentColor" fill="none"/>
        <line x1={x(hour)} x2={x(hour)} y1={top} y2={bottom + 5} stroke="#b35904" strokeDasharray="5 4"/>
        {[predicted, observed].map((series, index) => (
          <g key={index} color={index ? "var(--sea)" : "var(--orange)"}>
            {series.map((value, i) => Number.isFinite(value) && (
              <g key={i}>
                {Number.isFinite(series[i - 1]) && <line
                  x1={x(i - 1)} y1={y(series[i - 1])} x2={x(i)} y2={y(value)}
                  stroke="currentColor" strokeWidth={small ? 2 : 3}/>}
                <circle cx={x(i)} cy={y(value)} r={small ? 2.5 : 4} fill="currentColor"/>
              </g>
            ))}
            {Number.isFinite(series[hour]) && <circle cx={x(hour)} cy={y(series[hour])}
              r={small ? 5 : 7} fill="currentColor" stroke="#fff8ec" strokeWidth="2"/>}
          </g>
        ))}
        <rect x={labelX - 30} y={bottom + 26} width="60" height="27" rx="13.5" fill="#f6cf97"/>
        <text x={labelX} y={bottom + 45} fontWeight="600">{clock(hour)}</text>
      </svg>
      <input type="range" min="0" max="23" value={hour} aria-label="Hora del día"
        aria-valuetext={clock(hour) + ", pronóstico " + temperature(predicted[hour]) + ", medición " + temperature(observed[hour])}
        onChange={event => selectHour(Number(event.target.value))}/>
    </div>
  );
}
