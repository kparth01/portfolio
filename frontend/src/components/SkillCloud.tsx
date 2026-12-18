import { useEffect, useRef } from "react";
import { Link } from "react-router-dom";
import { isCoarsePointer, useAnimationFrame, useInView, useReducedMotion } from "../hooks/useMotion";

interface Body {
  x: number; // offset from the chip's laid-out position (px)
  y: number;
  vx: number;
  vy: number;
  phase: number;
}

const GROUP_STYLE: Record<string, string> = {
  AI: "from-g-pink/25 to-g-violet/25 border-g-pink/40",
  Cloud: "from-g-blue/25 to-sky-400/20 border-g-blue/40",
  "Programming Languages": "from-g-violet/25 to-g-blue/25 border-g-violet/40",
  Database: "from-g-purple/25 to-g-pink/20 border-g-purple/40",
};

/**
 * Skill chips under simple physics: on first view they fall from above and land with a spring bounce,
 * then drift gently and get pushed away from the cursor, springing back to their place.
 * Chips stay in normal flex layout (readable, accessible, responsive); only a transform offset moves.
 */
export default function SkillCloud({ skills }: { skills: Record<string, string[]> }) {
  const wrapRef = useRef<HTMLDivElement>(null);
  const chipRefs = useRef<(HTMLAnchorElement | null)[]>([]);
  const bodies = useRef<Body[]>([]);
  const pointer = useRef({ x: 0, y: 0, active: false });
  const dropped = useRef(false);
  const reduced = useReducedMotion();
  const inView = useInView(wrapRef, "0px");
  const coarse = isCoarsePointer();

  const flat = Object.entries(skills).flatMap(([group, items]) => items.map((s) => ({ group, s })));

  // start every chip above its slot, then let "gravity" drop it in when the cloud is first seen
  useEffect(() => {
    bodies.current = flat.map((_, i) => ({
      x: (Math.random() - 0.5) * 40,
      y: reduced ? 0 : -160 - Math.random() * 140 - i * 6,
      vx: 0,
      vy: 0,
      phase: Math.random() * Math.PI * 2,
    }));
    if (reduced) dropped.current = true;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [flat.length, reduced]);

  useEffect(() => {
    const el = wrapRef.current;
    if (!el || reduced) return;
    const move = (e: PointerEvent) => {
      pointer.current = { x: e.clientX, y: e.clientY, active: true };
    };
    const leave = () => (pointer.current.active = false);
    el.addEventListener("pointermove", move, { passive: true });
    el.addEventListener("pointerleave", leave);
    return () => {
      el.removeEventListener("pointermove", move);
      el.removeEventListener("pointerleave", leave);
    };
  }, [reduced]);

  if (inView) dropped.current = true;

  useAnimationFrame((dt) => {
    if (!dropped.current) return;
    const t = performance.now() / 1000;
    const pt = pointer.current;
    bodies.current.forEach((b, i) => {
      const el = chipRefs.current[i];
      if (!el) return;
      // spring toward a small floating target around the home slot (no float on phones)
      const floatX = coarse ? 0 : Math.sin(t * 0.8 + b.phase) * 3;
      const floatY = coarse ? 0 : Math.cos(t * 0.9 + b.phase) * 4;
      const k = 38; // stiffness
      const c = 5.2; // damping -> one or two visible bounces on landing
      let ax = -k * (b.x - floatX) - c * b.vx;
      let ay = -k * (b.y - floatY) - c * b.vy + 260 * (b.y < -2 ? 1 : 0); // extra gravity while falling
      if (pt.active && !coarse) {
        const r = el.getBoundingClientRect();
        const cx = r.left + r.width / 2;
        const cy = r.top + r.height / 2;
        const dx = cx - pt.x;
        const dy = cy - pt.y;
        const d = Math.hypot(dx, dy);
        const R = 110;
        if (d < R && d > 0.1) {
          const f = (1 - d / R) * 2600;
          ax += (dx / d) * f;
          ay += (dy / d) * f;
        }
      }
      b.vx += ax * dt;
      b.vy += ay * dt;
      b.x += b.vx * dt;
      b.y += b.vy * dt;
      el.style.transform = `translate3d(${b.x.toFixed(2)}px, ${b.y.toFixed(2)}px, 0)`;
      el.style.opacity = String(Math.max(0, Math.min(1, 1 + b.y / 160)));
    });
  }, inView && !reduced);

  let i = -1;
  return (
    <div ref={wrapRef} className="space-y-5">
      {Object.entries(skills).map(([group, items]) => (
        <div key={group}>
          <h3 className="mb-2.5 text-xs font-semibold uppercase tracking-[0.18em] text-slate-500 dark:text-slate-400">{group}</h3>
          <div className="flex flex-wrap gap-2.5">
            {items.map((s) => {
              i += 1;
              const idx = i;
              return (
                <Link
                  key={s}
                  ref={(el) => (chipRefs.current[idx] = el)}
                  to={`/resume?skill=${encodeURIComponent(s)}`}
                  style={reduced ? undefined : { transform: "translate3d(0,-200px,0)", opacity: 0 }}
                  className={`inline-flex select-none items-center rounded-full border bg-gradient-to-br px-4 py-2 text-sm font-semibold text-slate-800 shadow-sm will-change-transform hover:brightness-125 dark:text-white ${GROUP_STYLE[group] ?? "border-white/20 from-white/10 to-white/5"}`}
                >
                  {s}
                </Link>
              );
            })}
          </div>
        </div>
      ))}
    </div>
  );
}
