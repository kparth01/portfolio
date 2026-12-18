import { useEffect, useRef } from "react";
import { isCoarsePointer, useAnimationFrame, useInView, useReducedMotion } from "../hooks/useMotion";

interface P {
  x: number;
  y: number;
  vx: number;
  vy: number;
  r: number;
  a: number;
}

/**
 * Floating particles with a gravity feel: they sink slowly, sway, wrap around, and get pushed away
 * from the cursor (or touch), then drift back. Canvas only; pauses off-screen / hidden tab,
 * fewer particles on phones, off entirely for prefers-reduced-motion.
 */
export default function ParticleField({ className = "" }: { className?: string }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const particles = useRef<P[]>([]);
  const pointer = useRef<{ x: number; y: number; active: boolean }>({ x: 0, y: 0, active: false });
  const size = useRef({ w: 0, h: 0, dpr: 1 });
  const reduced = useReducedMotion();
  const inView = useInView(canvasRef);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || reduced) return;
    const parent = canvas.parentElement!;
    const resize = () => {
      const rect = parent.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      size.current = { w: rect.width, h: rect.height, dpr };
      canvas.width = rect.width * dpr;
      canvas.height = rect.height * dpr;
      const target = Math.round(Math.min(isCoarsePointer() ? 26 : 70, (rect.width * rect.height) / 9000));
      const ps = particles.current;
      while (ps.length < target) {
        ps.push({
          x: Math.random() * rect.width,
          y: Math.random() * rect.height,
          vx: (Math.random() - 0.5) * 10,
          vy: Math.random() * 10,
          r: 0.8 + Math.random() * 2.2,
          a: 0.25 + Math.random() * 0.55,
        });
      }
      ps.length = target;
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(parent);

    const move = (e: PointerEvent) => {
      const rect = canvas.getBoundingClientRect();
      pointer.current = { x: e.clientX - rect.left, y: e.clientY - rect.top, active: true };
    };
    const leave = () => (pointer.current.active = false);
    parent.addEventListener("pointermove", move, { passive: true });
    parent.addEventListener("pointerdown", move, { passive: true });
    parent.addEventListener("pointerleave", leave);
    parent.addEventListener("pointerup", () => isCoarsePointer() && leave());
    return () => {
      ro.disconnect();
      parent.removeEventListener("pointermove", move);
      parent.removeEventListener("pointerdown", move);
      parent.removeEventListener("pointerleave", leave);
    };
  }, [reduced]);

  useAnimationFrame((dt) => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    const { w, h, dpr } = size.current;
    const t = performance.now() / 1000;
    const pt = pointer.current;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    for (const p of particles.current) {
      p.vy += 9 * p.r * dt; // gentle gravity, heavier particles fall faster
      p.vx += Math.sin(t * 0.7 + p.y * 0.02) * 6 * dt; // sway
      if (pt.active) {
        const dx = p.x - pt.x;
        const dy = p.y - pt.y;
        const d2 = dx * dx + dy * dy;
        const R = 120;
        if (d2 < R * R && d2 > 0.01) {
          const d = Math.sqrt(d2);
          const f = (1 - d / R) * 900 * dt;
          p.vx += (dx / d) * f;
          p.vy += (dy / d) * f;
        }
      }
      p.vx *= 1 - 1.6 * dt; // air drag
      p.vy *= 1 - 1.6 * dt;
      const vmax = 14 + p.r * 6; // terminal velocity
      if (p.vy > vmax) p.vy = vmax;
      p.x += p.vx * dt;
      p.y += p.vy * dt;
      if (p.y > h + 6) { p.y = -6; p.x = Math.random() * w; p.vy = Math.random() * 4; }
      if (p.y < -12) p.y = h + 4;
      if (p.x < -6) p.x = w + 6;
      if (p.x > w + 6) p.x = -6;
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(255,255,255,${p.a})`;
      ctx.fill();
    }
  }, inView && !reduced);

  if (reduced) return null;
  return <canvas ref={canvasRef} aria-hidden className={`pointer-events-none absolute inset-0 h-full w-full ${className}`} />;
}
