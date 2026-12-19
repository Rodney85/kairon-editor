import React from "react";
import { Composition, continueRender, delayRender, registerRoot, staticFile } from "remotion";
import * as kit from "./kit";

// Fonts are local files, so a render never depends on the internet.
const FONTS: [string, string, string][] = [
  ["Poppins SemiBold", "Poppins-SemiBold.ttf", "normal"],
  ["Poppins Medium", "Poppins-Medium.ttf", "normal"],
  ["Poppins ExtraBold", "Poppins-ExtraBold.ttf", "normal"],
  ["Instrument Serif", "InstrumentSerif-Italic.ttf", "italic"],
  ["Anton", "Anton-Regular.ttf", "normal"],
  ["Caveat Brush", "CaveatBrush-Regular.ttf", "normal"],
];
const wait = delayRender("fonts");
Promise.all(FONTS.map(([name, file, style]) => new FontFace(name, `url(${staticFile("fonts/" + file)})`, { style }).load()))
  .then((all) => { all.forEach((f) => (document.fonts as any).add(f)); continueRender(wait); })
  .catch((e) => { throw e; });

// Scenes written for one video live in src/custom/<Name>.tsx and export default a component.
const custom: Record<string, React.FC<any>> = {};
const found = (require as any).context("./custom", false, /\.tsx$/);
found.keys().forEach((k: string) => { custom[k.slice(2, -4)] = found(k).default; });

const Scene: React.FC<any> = ({ component, props, theme, layout }) => {
  const C = custom[component] ?? (kit as any)[component];
  if (!C) throw new Error(`There is no graphic called ${component}`);
  return <C {...props} theme={theme} layout={layout} />;
};

registerRoot(() => (
  <Composition
    id="Scene" component={Scene} width={1080} height={1920} fps={30} durationInFrames={90}
    defaultProps={{ component: "Title", props: { text: "Title" }, theme: {}, layout: "full" } as any}
    calculateMetadata={({ props }: any) => ({ width: props.width ?? 1080, height: props.height ?? 1920, fps: props.fps ?? 30, durationInFrames: props.frames ?? 90 })}
  />
));
