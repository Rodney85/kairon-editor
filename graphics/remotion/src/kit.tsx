/* The graphics kit. One world, one set of movements, so every scene in a video belongs together.
   `at` (seconds, per item) lets each element land on the spoken word. Elements are kept modest in size on purpose. */
import { ThreeCanvas } from "@remotion/three";
import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";

type Theme = { ink: string; background: string; accent: string; main: string; strong: string; accentFont: string };
type Base = { theme: Theme; layout: "over" | "half" | "full"; y?: number };
export type Scene<P = {}> = React.FC<P & Base>;

const OUT = Easing.bezier(0.16, 1, 0.3, 1);
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

/** 0 to 1, starting at `at` seconds. */
export const useRise = () => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  return (at = 0, dur = 0.6, easing = OUT) => interpolate(f, [at * fps, (at + dur) * fps], [0, 1], { ...clamp, easing });
};

/** Size unit: 1 = one hundredth of the short side. Half-screen scenes shrink with it. */
export const useU = () => {
  const { width, height } = useVideoConfig();
  return Math.min(width, height * 1.05) / 100;
};

/** The shared world: quiet background, one soft light, depth at the edges, and a gentle drift so nothing is ever dead still. */
export const World: React.FC<{ theme: Theme; layout: string; y?: number; children: React.ReactNode }> = ({ theme, layout, y = 0.5, children }) => {
  const f = useCurrentFrame();
  const { durationInFrames, fps, height } = useVideoConfig();
  const u = useU();
  const leave = interpolate(f, [durationInFrames - 0.25 * fps, durationInFrames - 1], [1, 0], { ...clamp, easing: Easing.in(Easing.cubic) });
  const enter = interpolate(f, [0, 0.35 * fps], [0, 1], clamp);
  const drift = interpolate(f, [0, durationInFrames], [1, 1.035]);
  const over = layout === "over";
  return (
    <AbsoluteFill style={{ color: theme.ink, fontFamily: theme.main, opacity: over ? leave : 1 }}>
      {over ? (
        <AbsoluteFill style={{ opacity: enter, background: `radial-gradient(120% 60% at 50% ${y * 100}%, rgba(0,0,0,.88), rgba(0,0,0,.5) 60%, rgba(0,0,0,.12))` }} />
      ) : (
        <AbsoluteFill style={{ background: theme.background }}>
          <AbsoluteFill style={{ background: `radial-gradient(70% 55% at ${46 + drift * 4}% 38%, ${theme.accent}26, transparent 70%)` }} />
          {[[-8, 12, 34], [86, 74, 42], [78, -10, 22]].map(([l, t, s], i) => (
            <div key={i} style={{ position: "absolute", left: `${l}%`, top: `${t}%`, width: s * u, height: s * u, borderRadius: "50%", filter: `blur(${5 * u}px)`, background: i === 1 ? theme.accent : theme.ink, opacity: 0.07, transform: `translateY(${(drift - 1) * 180 * (i - 1)}px)` }} />
          ))}
        </AbsoluteFill>
      )}
      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", top: over ? (y - 0.5) * height : 0, transform: over ? `translateY(${(1 - leave) * 2 * u}px)` : `scale(${drift})` }}>{children}</AbsoluteFill>
    </AbsoluteFill>
  );
};

/** Words that arrive one after another. Text between *stars* is set in the accent font and colour. */
export const Words: React.FC<{ text: string; theme: Theme; size: number; at?: number; step?: number; times?: number[]; width?: number }> = ({ text, theme, size, at = 0, step = 0.07, times, width }) => {
  const rise = useRise();
  const u = useU();
  let on = false;
  return (
    <div style={{ fontSize: size * u, lineHeight: 1.12, letterSpacing: "-0.025em", textAlign: "center", maxWidth: (width ?? 84) * u, textWrap: "balance" } as any}>
      {text.split(/\s+/).map((raw, i) => {
        const starts = raw.startsWith("*"), ends = /\*[.,!?]?$/.test(raw);
        if (starts) on = true;
        const accent = on;
        if (ends) on = false;
        const p = rise(times?.[i] ?? at + i * step, 0.5);
        return (
          <React.Fragment key={i}>
            <span style={{ display: "inline-block", opacity: p, transform: `translateY(${(1 - p) * 0.45}em)`, ...(accent ? { fontFamily: theme.accentFont, fontStyle: "italic", color: theme.accent, fontSize: "1.14em", letterSpacing: "-0.01em" } : {}) }}>{raw.replaceAll("*", "")}</span>{" "}
          </React.Fragment>
        );
      })}
    </div>
  );
};

const card = (u: number, theme: Theme): React.CSSProperties => ({ background: `color-mix(in srgb, ${theme.background} 86%, ${theme.ink})`, borderRadius: 3.2 * u, boxShadow: `0 ${3 * u}px ${8 * u}px rgba(0,0,0,.38), inset 0 0.15px 0 ${theme.ink}55` });
const small = (theme: Theme): React.CSSProperties => ({ opacity: 0.72, color: theme.ink });

export const Title: Scene<{ text: string; sub?: string; times?: number[] }> = ({ text, sub, times, theme, layout, y }) => {
  const u = useU(), rise = useRise();
  return (
    <World {...{ theme, layout, y }}>
      <Words {...{ text, theme, times }} size={text.length > 40 ? 7.6 : 10} />
      {sub && <div style={{ ...small(theme), fontSize: 3.6 * u, marginTop: 3.5 * u, opacity: 0.72 * rise(0.5), maxWidth: 76 * u, textAlign: "center" }}>{sub}</div>}
    </World>
  );
};

export const Chapter: Scene<{ n: number; total?: number; title: string; done?: boolean }> = ({ n, total = 3, title, done, theme, layout, y = 0.66 }) => {
  const u = useU(), rise = useRise();
  return (
    <World {...{ theme, layout, y }}>
      <div style={{ display: "flex", alignItems: "center", marginBottom: 4.5 * u }}>
        {Array.from({ length: total }, (_, i) => {
          const full = done || i < n, fill = done ? rise(0.15 + i * 0.16) : i === n - 1 ? rise(0.25) : i < n ? 1 : 0, p = rise(i * 0.07);
          return (
            <React.Fragment key={i}>
              {i > 0 && <div style={{ width: 9 * u, height: 0.35 * u, background: `${theme.ink}40` }}><div style={{ height: "100%", width: `${fill * 100}%`, background: theme.accent }} /></div>}
              <div style={{ width: 11 * u, height: 11 * u, borderRadius: "50%", display: "grid", placeItems: "center", position: "relative", overflow: "hidden", border: `0.35px solid ${theme.ink}70`, boxSizing: "border-box", opacity: p, transform: `scale(${0.8 + 0.2 * p})`, fontSize: 5 * u, color: full && fill > 0.5 ? theme.background : theme.ink }}>
                <div style={{ position: "absolute", inset: 0, background: theme.accent, borderRadius: "50%", transform: `scale(${fill})` }} />
                <span style={{ position: "relative" }}>{i + 1}</span>
              </div>
            </React.Fragment>
          );
        })}
      </div>
      <Words text={title} theme={theme} size={6.4} at={0.35} />
    </World>
  );
};

export const Counter: Scene<{ from?: number; to: number; prefix?: string; suffix?: string; label?: string; decimals?: number; at?: number }> = ({ from = 0, to, prefix = "", suffix = "", label, decimals = 0, at = 0.1, theme, layout, y }) => {
  const u = useU(), rise = useRise();
  const v = from + (to - from) * rise(at, 1.3, Easing.bezier(0.2, 0.8, 0.2, 1));
  const text = v.toLocaleString("en-US", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
  return (
    <World {...{ theme, layout, y }}>
      <div style={{ fontSize: 17 * u, letterSpacing: "-0.05em", lineHeight: 1, fontVariantNumeric: "tabular-nums", opacity: rise(0, 0.3), display: "flex", alignItems: "baseline", gap: 1.4 * u }}>
        {prefix && <span style={{ fontSize: "0.42em", color: theme.accent, letterSpacing: 0 }}>{prefix}</span>}{text}{suffix && <span style={{ fontSize: "0.5em", color: theme.accent }}>{suffix}</span>}
      </div>
      {label && <div style={{ ...small(theme), fontSize: 4 * u, marginTop: 3 * u, opacity: 0.75 * rise(at + 0.5), maxWidth: 74 * u, textAlign: "center" }}>{label}</div>}
    </World>
  );
};

export const Bars: Scene<{ title?: string; unit?: string; items: { label: string; value: number; show?: string; strong?: boolean }[]; at?: number[] }> = ({ title, unit = "", items, at, theme, layout, y }) => {
  const u = useU(), rise = useRise(), max = Math.max(...items.map((i) => i.value));
  return (
    <World {...{ theme, layout, y }}>
      <div style={{ width: 80 * u }}>
        {title && <div style={{ fontSize: 5 * u, letterSpacing: "-0.02em", marginBottom: 4.5 * u, opacity: rise(0) }}>{title}</div>}
        {items.map((it, i) => {
          const t = at?.[i] ?? 0.2 + i * 0.16, p = rise(t, 0.9);
          return (
            <div key={i} style={{ marginBottom: 3.4 * u, opacity: rise(t, 0.3) }}>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 3.5 * u, marginBottom: 1.2 * u }}>
                <span style={{ ...small(theme), opacity: it.strong ? 1 : 0.72 }}>{it.label}</span><span style={{ fontVariantNumeric: "tabular-nums" }}>{it.show ?? Math.round(it.value * p).toLocaleString("en-US") + unit}</span>
              </div>
              <div style={{ height: 2.6 * u, borderRadius: 2 * u, background: `${theme.ink}1c` }}><div style={{ height: "100%", borderRadius: 2 * u, width: `${(it.value / max) * 100 * p}%`, background: it.strong ? theme.accent : `${theme.ink}8c` }} /></div>
            </div>
          );
        })}
      </div>
    </World>
  );
};

export const List: Scene<{ title?: string; items: string[]; at?: number[]; mark?: "check" | "cross" | "number" }> = ({ title, items, at, mark = "check", theme, layout, y }) => {
  const u = useU(), rise = useRise();
  return (
    <World {...{ theme, layout, y }}>
      <div style={{ ...card(u, theme), width: 78 * u, padding: `${4.5 * u}px ${5 * u}px`, opacity: rise(0, 0.3), transform: `translateY(${(1 - rise(0)) * 4 * u}px)` }}>
        {title && <div style={{ fontSize: 4.6 * u, letterSpacing: "-0.02em", marginBottom: 2.6 * u }}>{title}</div>}
        {items.map((it, i) => {
          const p = rise(at?.[i] ?? 0.3 + i * 0.35, 0.5);
          return (
            <div key={i} style={{ display: "flex", alignItems: "center", gap: 2.8 * u, padding: `${1.7 * u}px 0`, opacity: 0.25 + 0.75 * p }}>
              <div style={{ width: 5.4 * u, height: 5.4 * u, borderRadius: 1.6 * u, flex: "none", display: "grid", placeItems: "center", background: `color-mix(in srgb, ${theme.accent} ${p * 100}%, ${theme.ink}22)`, color: theme.background, fontSize: 3.2 * u }}>
                {mark === "number" ? i + 1 : (
                  <svg width={3.2 * u} height={3.2 * u} viewBox="0 0 24 24" fill="none" stroke={theme.background} strokeWidth={3.4} strokeLinecap="round" strokeLinejoin="round">
                    <path d={mark === "check" ? "M5 13l4.5 4.5L19 7" : "M6 6l12 12M18 6L6 18"} pathLength={1} strokeDasharray={1} strokeDashoffset={1 - p} />
                  </svg>
                )}
              </div>
              <div style={{ fontSize: 3.9 * u, lineHeight: 1.25, transform: `translateX(${(1 - p) * 1.5 * u}px)` }}>{it}</div>
            </div>
          );
        })}
      </div>
    </World>
  );
};

export const Slider: Scene<{ left: string; right: string; from?: number; to?: number; at?: number; label?: string }> = ({ left, right, from = 0.06, to = 0.94, at = 0.5, label, theme, layout, y = 0.68 }) => {
  const u = useU(), rise = useRise(), v = from + (to - from) * rise(at, 1.1, Easing.bezier(0.65, 0, 0.25, 1));
  return (
    <World {...{ theme, layout, y }}>
      <div style={{ width: 74 * u, opacity: rise(0, 0.4), transform: `translateY(${(1 - rise(0)) * 3 * u}px)` }}>
        {label && <div style={{ fontSize: 5 * u, textAlign: "center", marginBottom: 5 * u }}>{label}</div>}
        <div style={{ height: 1.8 * u, borderRadius: u, background: `${theme.ink}33`, position: "relative" }}>
          <div style={{ position: "absolute", inset: 0, width: `${v * 100}%`, borderRadius: u, background: theme.accent }} />
          <div style={{ position: "absolute", left: `${v * 100}%`, top: "50%", width: 6 * u, height: 6 * u, margin: -3 * u, borderRadius: "50%", background: theme.ink, boxShadow: `0 ${u}px ${3 * u}px rgba(0,0,0,.45)` }} />
        </div>
        <div style={{ display: "flex", justifyContent: "space-between", fontSize: 4.1 * u, marginTop: 4.2 * u }}><span style={{ opacity: 1 - 0.55 * v }}>{left}</span><span style={{ opacity: 0.4 + 0.6 * v, color: v > 0.6 ? theme.accent : theme.ink }}>{right}</span></div>
      </div>
    </World>
  );
};

export const Phone: Scene<{ title: string; rows: { label: string; value?: string; strong?: boolean }[]; at?: number[] }> = ({ title, rows, at, theme, layout, y }) => {
  const u = useU(), rise = useRise(), p = rise(0, 0.9);
  return (
    <World {...{ theme, layout, y }}>
      <div style={{ perspective: 160 * u }}>
        <div style={{ width: 47 * u, height: (layout === "half" ? 84 : 92) * u, borderRadius: 7.5 * u, padding: 1.3 * u, background: "#050506", boxShadow: `0 ${6 * u}px ${14 * u}px rgba(0,0,0,.5), 0 0 0 0.25px ${theme.ink}60`, opacity: rise(0, 0.3), transform: `translateY(${(1 - p) * 14 * u}px) rotateY(${-16 + 10 * p}deg) rotateX(${7 - 4 * p}deg)` }}>
          <div style={{ height: "100%", boxSizing: "border-box", borderRadius: 6.3 * u, background: theme.ink, color: theme.background, padding: `${9 * u}px ${3.4 * u}px`, position: "relative" }}>
            <div style={{ position: "absolute", top: 2 * u, left: "50%", width: 13 * u, height: 3.4 * u, marginLeft: -6.5 * u, borderRadius: 3 * u, background: "#050506" }} />
            <div style={{ fontSize: 4.2 * u, letterSpacing: "-0.02em", marginBottom: 3 * u }}>{title}</div>
            {rows.map((r, i) => {
              const q = rise(at?.[i] ?? 0.4 + i * 0.22, 0.5);
              return <div key={i} style={{ display: "flex", justifyContent: "space-between", gap: u, fontSize: 2.8 * u, padding: `${2.3 * u}px ${2.2 * u}px`, marginBottom: 1.3 * u, borderRadius: 2 * u, background: r.strong ? theme.accent : "rgba(0,0,0,.06)", opacity: q, transform: `translateY(${(1 - q) * 2 * u}px)` }}><span>{r.label}</span><span style={{ fontVariantNumeric: "tabular-nums" }}>{r.value}</span></div>;
            })}
          </div>
        </div>
      </div>
    </World>
  );
};

export const Quote: Scene<{ text: string; by?: string; times?: number[] }> = ({ text, by, times, theme, layout, y }) => {
  const u = useU(), rise = useRise();
  return (
    <World {...{ theme, layout, y }}>
      <div style={{ width: 8 * u, height: 0.5 * u, background: theme.accent, marginBottom: 5 * u, transform: `scaleX(${rise(0)})` }} />
      <div style={{ fontFamily: theme.accentFont, fontStyle: "italic" }}><Words text={text} theme={{ ...theme, main: theme.accentFont }} size={7.4} times={times} step={0.09} /></div>
      {by && <div style={{ ...small(theme), fontSize: 3.4 * u, marginTop: 4 * u, opacity: 0.7 * rise(0.8) }}>{by}</div>}
    </World>
  );
};

const Solid: React.FC<{ shape: string; theme: Theme }> = ({ shape, theme }) => {
  const f = useCurrentFrame(), { fps } = useVideoConfig(), rise = useRise(), p = rise(0, 1.1);
  const spin = (1 - p) * -2.6 + (f / fps) * 0.5;
  return (
    <group rotation={[0.28, spin, 0.08]} scale={0.6 + 0.4 * p} position={[0, Math.sin(f / fps * 1.4) * 0.05 - (1 - p) * 0.6, 0]}>
      {shape === "box" ? <mesh><boxGeometry args={[1.7, 1.7, 1.7]} /><meshStandardMaterial color={theme.accent} roughness={0.38} metalness={0.15} /></mesh>
        : shape === "bars" ? [0.7, 1.15, 1.75].map((h, i) => <mesh key={i} position={[(i - 1) * 0.8, (h * rise(0.15 * i, 0.9)) / 2 - 0.8, 0]}><boxGeometry args={[0.55, Math.max(0.01, h * rise(0.15 * i, 0.9)), 0.55]} /><meshStandardMaterial color={i === 2 ? theme.accent : theme.ink} roughness={0.45} /></mesh>)
        : <group rotation={[Math.PI / 2, 0, 0]}><mesh><cylinderGeometry args={[1.15, 1.15, 0.2, 72]} /><meshStandardMaterial color={theme.accent} roughness={0.3} metalness={0.55} /></mesh><mesh><torusGeometry args={[0, 0, 3, 3]} /><meshStandardMaterial /></mesh>{[0.11, -0.11].map((z) => <mesh key={z} position={[0, z, 0]} rotation={[Math.PI / 2, 0, 0]}><torusGeometry args={[0.88, 0.035, 12, 72]} /><meshStandardMaterial color={theme.ink} roughness={0.35} metalness={0.4} /></mesh>)}</group>}
    </group>
  );
};

export const Object3D: Scene<{ shape?: "coin" | "box" | "bars"; text?: string; times?: number[] }> = ({ shape = "coin", text, times, theme, layout, y }) => {
  const { width, height } = useVideoConfig(), u = useU();
  return (
    <World {...{ theme, layout, y }}>
      <div style={{ width, height: 62 * u }}>
        <ThreeCanvas width={width} height={Math.round(62 * u)} camera={{ position: [0, 0, 5.2], fov: 38 }}>
          <ambientLight intensity={0.75} /><directionalLight position={[3, 4, 5]} intensity={2.6} /><directionalLight position={[-4, 1, -2]} intensity={1.6} color={theme.accent} />
          <Solid shape={shape} theme={theme} />
        </ThreeCanvas>
      </div>
      {text && <Words {...{ text, theme, times }} size={6.8} at={0.35} />}
    </World>
  );
};
