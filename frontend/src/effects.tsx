// React Bits-inspired components powered by Motion with reduced-motion support.
import { useEffect, useRef, type ReactNode } from "react";
import { motion } from "motion/react";

export function SpotlightCard({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={"spotlight " + className}
      onPointerMove={(event) => {
        if (
          event.pointerType !== "mouse" ||
          window.matchMedia("(prefers-reduced-motion: reduce)").matches
        )
          return;
        const el = event.currentTarget,
          rect = el.getBoundingClientRect();
        el.style.setProperty("--light-x", event.clientX - rect.left + "px");
        el.style.setProperty("--light-y", event.clientY - rect.top + "px");
      }}
    >
      {children}
    </div>
  );
}

export function CountUp({
  value,
  decimals = 0,
  suffix = "",
}: {
  value: number;
  decimals?: number;
  suffix?: string;
}) {
  const ref = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (
      !el ||
      !Number.isFinite(value) ||
      value < 0 ||
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    )
      return;
    const start = performance.now();
    let frame: number;
    function tick(now: number) {
      const progress = Math.min(1, Math.max(0, (now - start) / 480));
      const eased = 1 - (1 - progress) ** 3;
      const current = progress === 1 ? value : value * eased;
      if (el) {
        el.textContent =
          (decimals > 0
            ? current.toFixed(decimals)
            : Math.round(current).toLocaleString()) + suffix;
      }
      if (progress < 1) frame = requestAnimationFrame(tick);
    }
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [value, decimals, suffix]);
  const formatted =
    (decimals > 0 ? value.toFixed(decimals) : value.toLocaleString()) + suffix;
  return (
    <>
      <span aria-hidden="true" ref={ref}>
        {formatted}
      </span>
      <span className="sr-only">{formatted}</span>
    </>
  );
}

export function AnimatedList({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return <div className={"animated-list " + className}>{children}</div>;
}

export function AnimatedListItem({
  children,
  index,
  className = "event",
}: {
  children: ReactNode;
  index: number;
  className?: string;
}) {
  if (typeof Element === "undefined") {
    return <div className={className}>{children}</div>;
  }
  return (
    <motion.div
      className={className}
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{
        duration: 0.22,
        delay: Math.min(index, 8) * 0.035,
        ease: [0.22, 1, 0.36, 1],
      }}
    >
      {children}
    </motion.div>
  );
}
