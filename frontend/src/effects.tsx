// Lightweight TypeScript adaptations of React Bits patterns. See docs/refinement.md.
import { useEffect, useRef, type ReactNode } from "react";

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

export function CountUp({ value }: { value: number }) {
  const ref = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (
      !el ||
      !Number.isFinite(value) ||
      value <= 0 ||
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    )
      return;
    const start = performance.now();
    let frame: number;
    function tick(now: number) {
      const progress = Math.min(1, Math.max(0, (now - start) / 380));
      if (el)
        el.textContent = String(
          progress === 1
            ? value
            : Math.floor(value * (1 - (1 - progress) ** 3)),
        );
      if (progress < 1) frame = requestAnimationFrame(tick);
    }
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [value]);
  return (
    <>
      <span aria-hidden="true" ref={ref}>
        {value}
      </span>
      <span className="sr-only">{value}</span>
    </>
  );
}

export function BlurText({
  text,
  className = "",
}: {
  text: string;
  className?: string;
}) {
  return (
    <span className={"blur-text " + className}>
      {text.split(" ").map((word, index) => (
        <span
          key={index}
          className="blur-word"
          style={{ animationDelay: index * 45 + "ms" }}
        >
          {word}
          {index < text.split(" ").length - 1 ? " " : ""}
        </span>
      ))}
    </span>
  );
}

export function AnimatedListItem({
  children,
  index,
}: {
  children: ReactNode;
  index: number;
}) {
  return (
    <div
      className="event arrival"
      style={{ animationDelay: Math.min(index, 5) * 35 + "ms" }}
    >
      {children}
    </div>
  );
}
