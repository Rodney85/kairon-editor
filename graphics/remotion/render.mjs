// node render.mjs plan.json : renders every scene in the plan, bundling the code once.
import { bundle } from "@remotion/bundler";
import { openBrowser, renderMedia, renderStill, selectComposition } from "@remotion/renderer";
import fs from "node:fs";
import path from "node:path";

const plan = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const index = path.join(plan.bundle, "index.html");
const serveUrl = fs.existsSync(index)
  ? plan.bundle
  : await bundle({ entryPoint: path.resolve("src/index.tsx"), outDir: plan.bundle });
const gl = { gl: "swangle" }; // software drawing: this PC has no dedicated graphics card
const browser = await openBrowser("chrome", { chromiumOptions: gl });
try {
  for (const s of plan.scenes) {
    const started = Date.now();
    const inputProps = { ...s };
    const common = { serveUrl, inputProps, puppeteerInstance: browser, chromiumOptions: gl, logLevel: "error", timeoutInMilliseconds: 60000 };
    const composition = await selectComposition({ ...common, id: "Scene" });
    const part = s.out.replace(/(\.\w+)$/, ".part$1");
    if (s.still) {
      await renderStill({ ...common, composition, frame: Math.floor(s.frames * 0.7), output: part, scale: s.scale, imageFormat: "png" });
    } else {
      await renderMedia({
        ...common, composition, outputLocation: part, scale: s.scale, muted: true, concurrency: 4,
        ...(s.alpha
          ? { codec: "prores", proResProfile: "4444", pixelFormat: "yuva444p10le", imageFormat: "png" }
          : { codec: "h264", crf: 16, x264Preset: "veryfast", imageFormat: "jpeg", jpegQuality: 92, colorSpace: "bt709" }),
      });
    }
    fs.renameSync(part, s.out);
    console.log(`${s.component} ${s.frames} frames ${((Date.now() - started) / 1000).toFixed(1)}s`);
  }
} finally {
  await browser.close({ silent: true });
}
