import React from "react";
import { interpolateColors, useCurrentFrame, useVideoConfig } from "remotion";
import { useRise, useU, World } from "../kit";

/** 100 people. A few light up. `lit` of 100, at `at` seconds. */
const Crowd100: React.FC<any> = ({ lit = 4, at = 1.2, label, sub, theme, layout, y }) => {
  const u = useU(), rise = useRise(), f = useCurrentFrame(), { fps } = useVideoConfig();
  const chosen = [27, 44, 61, 73, 38, 56].slice(0, lit);
  const p = rise(at, 0.7);
  return (
    <World {...{ theme, layout, y }}>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(20, 1fr)", gap: `${1.5 * u}px ${1.1 * u}px`, width: 82 * u }}>
        {Array.from({ length: 100 }, (_, i) => {
          const q = rise(0.05 + ((i % 20) + Math.floor(i / 20) * 2) * 0.018, 0.4), on = chosen.includes(i);
          const k = on ? p : 0, dim = on ? 1 : 1 - 0.62 * p;
          const color = interpolateColors(k, [0, 1], [theme.ink, theme.accent]);
          return (
            <svg key={i} viewBox="0 0 20 34" style={{ width: "100%", opacity: q * dim * 0.92, transform: `translateY(${(1 - q) * u - k * (0.5 + 0.12 * Math.sin((f / fps) * 3 + i)) * u}px)`, overflow: "visible" }}>
              <circle cx="10" cy="6.4" r="5.4" fill={color} /><path d="M1.5 33V22a8.5 8.5 0 0117 0v11z" fill={color} />
            </svg>
          );
        })}
      </div>
      {label && <div style={{ marginTop: 5 * u, fontSize: 8 * u, letterSpacing: "-0.025em", opacity: p, transform: `translateY(${(1 - p) * 1.5 * u}px)` }}>{label}</div>}
      {sub && <div style={{ marginTop: 1 * u, fontSize: 3.9 * u, opacity: 0.7 * rise(at + 0.3) }}>{sub}</div>}
    </World>
  );
};
export default Crowd100;
