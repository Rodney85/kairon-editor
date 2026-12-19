import React, { useLayoutEffect, useRef } from "react";
import { Easing, useVideoConfig } from "remotion";
import { useRise, useU, World } from "../kit";

/** Two numbers drawn to the same scale. First the small one, close up; then the camera pulls back to reveal the large one. */
const DotScale: React.FC<any> = ({ per = 100, small, large, pull = 1.6, note, theme, layout }) => {
  const { width, height } = useVideoConfig(), u = useU(), rise = useRise(), ref = useRef<HTMLCanvasElement>(null);
  const n = Math.round(large.value / per), few = Math.max(1, Math.round(small.value / per));
  const z = rise(pull, 1.7, Easing.bezier(0.7, 0, 0.15, 1));
  useLayoutEffect(() => {
    const c = ref.current!.getContext("2d")!;
    c.clearRect(0, 0, width, height);
    const area = { w: width * 0.86, h: height * 0.56 }, gap = Math.sqrt((area.w * area.h) / n), cols = Math.floor(area.w / gap), rows = Math.ceil(n / cols);
    const start = Math.floor(rows / 2) * cols + Math.floor(cols / 2);
    const zoom = Math.exp(Math.log(26) * (1 - z)), cx = width / 2, cy = height * 0.5;
    const at = (i: number) => [((i % cols) - (start % cols)) * gap * zoom + cx, (Math.floor(i / cols) - Math.floor(start / cols)) * gap * zoom + cy];
    c.fillStyle = theme.ink;
    const r = gap * 0.31 * zoom, show = Math.min(1, z * 3);
    for (let i = 0; i < n; i++) {
      const [x, y] = at(i), far = Math.hypot((x - cx) / width, (y - cy) / height);
      if (x < -r || x > width + r || y < -r || y > height + r || (i >= start && i < start + few)) continue;
      c.globalAlpha = show * (0.42 + 0.2 * Math.sin(i * 12.9898)) * Math.max(0, Math.min(1, (z * 2.6 - far) * 2));
      c.beginPath(); c.arc(x, y, r, 0, 7); c.fill();
    }
    c.fillStyle = theme.accent; c.globalAlpha = rise(0.05, 0.4);
    for (let i = start; i < start + few; i++) { const [x, y] = at(i); c.beginPath(); c.arc(x, y, Math.max(r, 4.5 * (width / 1080)), 0, 7); c.fill(); }
    const ring = rise(pull + 1.5, 0.7);                 // so the one gold dot can still be found
    if (ring > 0) { const [x, y] = at(start); c.globalAlpha = ring; c.strokeStyle = theme.accent; c.lineWidth = width * 0.004; c.beginPath(); c.arc(x, y, width * (0.12 - 0.085 * ring), 0, 7); c.stroke(); }
  });
  const first = rise(0.15) * (1 - rise(pull, 0.35)), second = rise(pull + 0.2), settled = rise(pull + 1.4);
  const clear: React.CSSProperties = { display: "inline-block", background: theme.background, boxShadow: `0 0 ${5 * u}px ${4 * u}px ${theme.background}` };  // keeps the number clear of the moving dots
  const head: React.CSSProperties = { fontSize: 9.6 * u, letterSpacing: "-0.04em", lineHeight: 1.05, fontVariantNumeric: "tabular-nums" };
  return (
    <World {...{ theme, layout }}>
      <canvas ref={ref} width={width} height={height} style={{ position: "absolute", inset: 0, width, height }} />
      <div style={{ position: "absolute", top: height * 0.65, width: "100%", textAlign: "center", opacity: first }}>
        <div style={{ ...head, color: theme.accent }}>{small.text}</div><div style={{ fontSize: 4.6 * u, marginTop: u }}>{small.label}</div>
      </div>
      <div style={{ position: "absolute", top: height * 0.09, width: "100%", textAlign: "center", opacity: second, transform: `translateY(${(1 - second) * 2 * u}px)` }}>
        <div style={clear}><div style={head}>{large.text}</div><div style={{ fontSize: 4.6 * u, marginTop: u }}>{large.label}</div></div>
      </div>
      {note && <div style={{ position: "absolute", top: height * 0.815, width: "100%", textAlign: "center", fontSize: 3.2 * u, opacity: 0.65 * settled }}>{note}</div>}
    </World>
  );
};
export default DotScale;
