import React from "react";
import { interpolateColors } from "remotion";
import { useRise, useU, World } from "../kit";

/** A year as 365 squares. Only the days that were used light up. */
const YearGrid: React.FC<any> = ({ days = [104, 227, 358], at = 1, step = 0.28, label, sub, theme, layout, y }) => {
  const u = useU(), rise = useRise(), cell = 3.05 * u, gap = 0.55 * u;
  const all = rise(at + 0.1, 0.6);
  return (
    <World {...{ theme, layout, y }}>
      <div style={{ display: "grid", gridTemplateColumns: `repeat(23, ${cell}px)`, gap }}>
        {Array.from({ length: 365 }, (_, i) => {
          const q = rise((i / 365) * 0.7, 0.3), k = days.includes(i) ? rise(at + days.indexOf(i) * step, 0.45) : 0;
          return <div key={i} style={{ width: cell, height: cell, borderRadius: 0.7 * u, opacity: q * (days.includes(i) ? 0.2 + 0.8 * k : 0.2 - 0.07 * all), background: interpolateColors(k, [0, 1], [theme.ink, theme.accent]), transform: `scale(${1 + 0.35 * k})`, boxShadow: k ? `0 0 ${3 * u * k}px ${theme.accent}88` : undefined }} />;
        })}
      </div>
      {label && <div style={{ marginTop: 4.6 * u, fontSize: 7.4 * u, letterSpacing: "-0.025em", opacity: all, transform: `translateY(${(1 - all) * 1.5 * u}px)` }}>{label}</div>}
      {sub && <div style={{ marginTop: u, fontSize: 4 * u, opacity: 0.75 * rise(at + 0.35) }}>{sub}</div>}
    </World>
  );
};
export default YearGrid;
