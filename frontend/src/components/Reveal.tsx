import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react';

function useInView<T extends Element>(once = true) {
  const ref = useRef<T>(null);
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (typeof IntersectionObserver === 'undefined') {
      setSeen(true);
      return;
    }
    const io = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setSeen(true);
          if (once) io.disconnect();
        }
      },
      { threshold: 0.15, rootMargin: '0px 0px -40px 0px' },
    );
    io.observe(el);
    return () => io.disconnect();
  }, [once]);
  return [ref, seen] as const;
}

interface RevealProps {
  children: ReactNode;
  delay?: number;
  className?: string;
}

/** Scroll'da görünür olunca aşağıdan yumuşakça belirir. */
export function Reveal({ children, delay = 0, className = '' }: RevealProps) {
  const [ref, seen] = useInView<HTMLDivElement>();
  const style: CSSProperties = { transitionDelay: `${delay}ms` };
  return (
    <div ref={ref} style={style} className={`reveal ${seen ? 'reveal-in' : ''} ${className}`}>
      {children}
    </div>
  );
}

interface CountUpProps {
  to: number;
  duration?: number;
  suffix?: string;
}

/** Görünür olunca 0'dan hedef sayıya sayar. */
export function CountUp({ to, duration = 1100, suffix = '' }: CountUpProps) {
  const [ref, seen] = useInView<HTMLSpanElement>();
  const [value, setValue] = useState(0);
  useEffect(() => {
    if (!seen) return;
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      setValue(to);
      return;
    }
    let raf = 0;
    const start = performance.now();
    const tick = (now: number) => {
      const p = Math.min(1, (now - start) / duration);
      setValue(Math.round(to * (1 - Math.pow(1 - p, 3))));
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [seen, to, duration]);
  return (
    <span ref={ref}>
      {value}
      {suffix}
    </span>
  );
}
