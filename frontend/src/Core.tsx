import { useEffect, useRef } from "react";
export type CoreState =
  "idle" | "listening" | "thinking" | "speaking" | "error" | "muted" | "sleep";
export default function Core({
  state,
  analyser,
}: {
  state: CoreState;
  analyser?: AnalyserNode;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const el = canvas.current;
    if (!el) return;
    const ctx = el.getContext("2d");
    if (!ctx) return;
    let frame = 0,
      last = 0;
    const bins = new Uint8Array(analyser?.frequencyBinCount || 128);
    const wave = new Uint8Array(analyser?.fftSize || 256);
    const reduced = matchMedia("(prefers-reduced-motion: reduce)");
    const draw = (now: number) => {
      frame = requestAnimationFrame(draw);
      if (now - last < (reduced.matches ? 160 : 33) || document.hidden) return;
      last = now;
      const size = 520,
        dpr = Math.min(devicePixelRatio || 1, 2);
      if (el.width !== size * dpr) {
        el.width = size * dpr;
        el.height = size * dpr;
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, size, size);
      ctx.translate(size / 2, size / 2);
      const time = reduced.matches ? 0 : now * 0.00012;
      const asleep = state === "sleep" || state === "muted";
      const pink = state === "error" ? "#fca5a5" : "#F472B6";
      let level = 0;
      if (analyser) {
        analyser.getByteFrequencyData(bins);
        analyser.getByteTimeDomainData(wave);
        level = bins.reduce((a, b) => a + b, 0) / bins.length / 255;
      } else {
        bins.fill(0);
        wave.fill(128);
      }
      const halo = ctx.createRadialGradient(0, 0, 25, 0, 0, 205);
      halo.addColorStop(
        0,
        `rgba(219,39,119,${asleep ? 0.06 : 0.13 + level * 0.2})`,
      );
      halo.addColorStop(0.6, "rgba(99,102,241,.055)");
      halo.addColorStop(1, "rgba(99,102,241,0)");
      ctx.fillStyle = halo;
      ctx.fillRect(-260, -260, 520, 520);
      for (let ring = 0; ring < 5; ring++) {
        ctx.save();
        ctx.rotate(
          time * (ring % 2 ? -1 : 1) * (state === "thinking" ? 3 : 1) + ring,
        );
        ctx.strokeStyle =
          ring % 2 ? "rgba(99,102,241,.42)" : "rgba(244,114,182,.35)";
        ctx.lineWidth = ring === 2 ? 2 : 1;
        ctx.setLineDash(ring === 1 ? [1, 12] : ring === 3 ? [28, 10] : []);
        ctx.beginPath();
        ctx.arc(
          0,
          0,
          112 + ring * 24,
          ring % 2 ? 0.2 : 0,
          Math.PI * (ring === 2 ? 1.75 : 2),
        );
        ctx.stroke();
        ctx.restore();
      }
      for (let i = 0; i < 64; i++) {
        const angle = (i / 64) * Math.PI * 2;
        const height = analyser
          ? (bins[Math.floor((i * bins.length) / 64)] / 255) * 34
          : 0;
        ctx.strokeStyle = i % 3 === 0 ? pink : "rgba(99,102,241,.7)";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(Math.cos(angle) * 151, Math.sin(angle) * 151);
        ctx.lineTo(
          Math.cos(angle) * (153 + height),
          Math.sin(angle) * (153 + height),
        );
        ctx.stroke();
      }
      ctx.save();
      ctx.rotate(time);
      ctx.strokeStyle = "rgba(244,114,182,.13)";
      ctx.beginPath();
      ctx.moveTo(0, 0);
      ctx.lineTo(0, -216);
      ctx.stroke();
      for (let i = 0; i < 22; i++) {
        const angle = i * 2.399;
        const r = 172 + (i % 4) * 17;
        ctx.fillStyle = i % 2 ? "#F472B6" : "#818CF8";
        ctx.globalAlpha = asleep ? 0.15 : 0.55;
        ctx.beginPath();
        ctx.arc(
          Math.cos(angle) * r,
          Math.sin(angle) * r,
          i % 3 === 0 ? 2 : 1,
          0,
          Math.PI * 2,
        );
        ctx.fill();
      }
      ctx.restore();
      const core = ctx.createRadialGradient(-18, -25, 3, 0, 0, 96 + level * 12);
      core.addColorStop(0, "rgba(245,243,255,.9)");
      core.addColorStop(0.08, "rgba(244,114,182,.8)");
      core.addColorStop(0.38, "rgba(219,39,119,.38)");
      core.addColorStop(0.7, "rgba(99,102,241,.2)");
      core.addColorStop(1, "rgba(16,11,32,0)");
      ctx.fillStyle = core;
      ctx.beginPath();
      ctx.arc(0, 0, 104 + level * 12, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = pink;
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      for (let i = 0; i < wave.length; i++) {
        const x = (i / (wave.length - 1) - 0.5) * 170,
          y = ((wave[i] - 128) / 128) * 50;
        i ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
      }
      ctx.stroke();
    };
    frame = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(frame);
  }, [state, analyser]);
  return (
    <canvas
      ref={canvas}
      className={`core-canvas ${state}`}
      aria-label={`${state} assistant core. Waveform responds to actual microphone or playback audio.`}
      role="img"
    />
  );
}
