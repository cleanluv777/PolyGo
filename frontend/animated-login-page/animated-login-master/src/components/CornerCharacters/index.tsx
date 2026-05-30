import React, { useEffect, useRef } from 'react';
import gsap from 'gsap';
import styles from './index.module.css';

// ── Shared mouse tracker ─────────────────────────────────────────────────────
function useMouse() {
  const ref = useRef({ x: 0, y: 0 });
  useEffect(() => {
    const h = (e: MouseEvent) => { ref.current.x = e.clientX; ref.current.y = e.clientY; };
    window.addEventListener('mousemove', h);
    return () => window.removeEventListener('mousemove', h);
  }, []);
  return ref;
}

// ── Left corner: purple rectangle, AnimatedCharacters style ──────────────────
function LeftCornerChar({ mouseRef }: { mouseRef: React.MutableRefObject<{ x: number; y: number }> }) {
  const svgRef = useRef<SVGSVGElement>(null);
  const lPupilRef = useRef<SVGGElement>(null);
  const rPupilRef = useRef<SVGGElement>(null);
  const hatRef = useRef<SVGGElement>(null);

  const VW = 180, VH = 300;
  const LE = { x: 60, y: 92 };
  const RE = { x: 104, y: 92 };

  useEffect(() => {
    let raf: number;
    let prevSkew = 0;

    const tick = () => {
      const svg = svgRef.current;
      if (svg && lPupilRef.current && rPupilRef.current) {
        const rect = svg.getBoundingClientRect();
        const sx = rect.width / VW;
        const sy = rect.height / VH;

        const trackEye = (c: { x: number; y: number }, g: SVGGElement) => {
          const esx = rect.left + c.x * sx;
          const esy = rect.top + c.y * sy;
          const dx = mouseRef.current.x - esx;
          const dy = mouseRef.current.y - esy;
          const a = Math.atan2(dy, dx);
          const d = Math.min(Math.sqrt(dx * dx + dy * dy), 3.5);
          gsap.to(g, { x: (Math.cos(a) * d) / sx, y: (Math.sin(a) * d) / sy, duration: 0.07, ease: 'power2.out' });
        };

        trackEye(LE, lPupilRef.current);
        trackEye(RE, rPupilRef.current);

        const cx = rect.left + rect.width / 2;
        const skew = Math.max(-10, Math.min(10, (mouseRef.current.x - cx) / 90));
        if (Math.abs(skew - prevSkew) > 0.25) {
          gsap.to(svg, { skewX: skew, duration: 0.45, ease: 'power2.out', transformOrigin: 'bottom center' });
          if (hatRef.current) {
            gsap.to(hatRef.current, {
              rotation: -skew * 1.5, // 稍微加大摇晃感
              duration: 0.75,
              ease: 'elastic.out(1, 0.3)',
              transformOrigin: '82px 52px', // 改为帽子底部中心点旋转
            });
          }
          prevSkew = skew;
        }
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);

    // 额外的彩旗轻微晃动动画
    if (hatRef.current) {
      gsap.to(".hat-flags", {
        y: "+=1",
        repeat: -1,
        yoyo: true,
        duration: 1.5,
        ease: "sine.inOut"
      });
    }

    let blinkTimer: number;
    const scheduleBlink = () => {
      blinkTimer = window.setTimeout(() => {
        const svg = svgRef.current;
        if (svg) {
          const eyes = Array.from(svg.querySelectorAll<SVGCircleElement>('[data-eyeball]'));
          gsap.timeline()
              .to(eyes, { scaleY: 0.05, duration: 0.07, transformOrigin: 'center' })
              .to(eyes, { scaleY: 1, duration: 0.12 })
              .call(scheduleBlink);
        } else scheduleBlink();
      }, 2800 + Math.random() * 5000);
    };
    scheduleBlink();

    return () => { cancelAnimationFrame(raf); clearTimeout(blinkTimer); };
  }, [mouseRef]);

  return (
      <svg ref={svgRef} viewBox={`0 0 ${VW} ${VH}`} width={VW} height={VH} overflow="visible">
        {/* Deep Blue Body */}
        <rect x="10" y="48" width="160" height="252" rx="22" fill="#1E40AF" />
        <rect x="10" y="48" width="80" height="115" rx="14" fill="rgba(255,255,255,0.05)" />

        {/* Upgraded Party Hat with Flags */}
        <g ref={hatRef}>
          {/* Hat Base */}
          <polygon points="82,10 58,52 106,52" fill="#1e3a8a" />

          {/* Small Flags on the hat */}
          <g className="hat-flags">
            <path d="M 64 42 Q 82 46 100 42" stroke="white" strokeWidth="0.8" fill="none" opacity="0.6" />
            {/* Flag 1 - Yellow */}
            <polygon points="68,43 74,44 71,50" fill="#FDCB6E" />
            {/* Flag 2 - Light Blue */}
            <polygon points="78,44 86,45 82,51" fill="#60A5FA" />
            {/* Flag 3 - Purple-ish */}
            <polygon points="90,44 96,43 93,49" fill="#A855F7" />
          </g>

          {/* Hat Texture */}
          <polygon points="82,10 78,30 86,30" fill="rgba(255,255,255,0.1)" />

          {/* Top Pompom - Animated subtly via GSAP */}
          <circle cx="82" cy="10" r="8" fill="#FDCB6E" />
          <circle cx="82" cy="10" r="4" fill="rgba(255,255,255,0.3)" />

          {/* Brim */}
          <rect x="54" y="48" width="56" height="8" rx="4" fill="#172554" />
        </g>

        {/* Eyes */}
        <circle data-eyeball="l" cx={LE.x} cy={LE.y} r="16" fill="white" />
        <g ref={lPupilRef}>
          <circle cx={LE.x} cy={LE.y} r="8" fill="#0F172A" />
          <circle cx={LE.x - 3} cy={LE.y - 3} r="2.8" fill="white" opacity="0.6" />
        </g>

        <circle data-eyeball="r" cx={RE.x} cy={RE.y} r="16" fill="white" />
        <g ref={rPupilRef}>
          <circle cx={RE.x} cy={RE.y} r="8" fill="#0F172A" />
          <circle cx={RE.x - 3} cy={RE.y - 3} r="2.8" fill="white" opacity="0.6" />
        </g>

        {/* Happy Smile */}
        <path d="M 44 120 Q 82 145 120 120" stroke="rgba(255,255,255,0.85)" strokeWidth="4" fill="none" strokeLinecap="round" />

        {/* Cheeks */}
        <ellipse cx="40" cy="112" rx="10" ry="6" fill="#60A5FA" opacity="0.3" />
        <ellipse cx="124" cy="112" rx="10" ry="6" fill="#60A5FA" opacity="0.3" />
      </svg>
  );
}

// ── Right corner: orange dome, AnimatedCharacters style ──────────────────────
function RightCornerChar({ mouseRef }: { mouseRef: React.MutableRefObject<{ x: number; y: number }> }) {
  const svgRef = useRef<SVGSVGElement>(null);
  const lPupilRef = useRef<SVGGElement>(null);
  const rPupilRef = useRef<SVGGElement>(null);
  const antennaRef = useRef<SVGGElement>(null);

  const VW = 220, VH = 230;
  const LE = { x: 70, y: 98 };
  const RE = { x: 118, y: 98 };

  useEffect(() => {
    let raf: number;
    let prevSkew = 0;

    const tick = () => {
      const svg = svgRef.current;
      if (svg && lPupilRef.current && rPupilRef.current) {
        const rect = svg.getBoundingClientRect();
        const sx = rect.width / VW;
        const sy = rect.height / VH;

        const trackEye = (c: { x: number; y: number }, g: SVGGElement) => {
          const esx = rect.left + c.x * sx;
          const esy = rect.top + c.y * sy;
          const dx = mouseRef.current.x - esx;
          const dy = mouseRef.current.y - esy;
          const a = Math.atan2(dy, dx);
          const d = Math.min(Math.sqrt(dx * dx + dy * dy), 3.5);
          gsap.to(g, { x: Math.cos(a) * d / sx, y: Math.sin(a) * d / sy, duration: 0.07, ease: 'power2.out' });
        };

        trackEye(LE, lPupilRef.current);
        trackEye(RE, rPupilRef.current);

        const cx = rect.left + rect.width / 2;
        const skew = Math.max(-10, Math.min(10, (mouseRef.current.x - cx) / 90));
        if (Math.abs(skew - prevSkew) > 0.25) {
          gsap.to(svg, { skewX: skew, duration: 0.45, ease: 'power2.out', transformOrigin: 'bottom center' });
          if (antennaRef.current) {
            gsap.to(antennaRef.current, {
              rotation: skew * 1.4,
              duration: 0.7,
              ease: 'elastic.out(1, 0.3)',
              transformOrigin: '94px 18px',
            });
          }
          prevSkew = skew;
        }
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);

    let blinkTimer: number;
    const scheduleBlink = () => {
      blinkTimer = window.setTimeout(() => {
        const svg = svgRef.current;
        if (svg) {
          const eyes = Array.from(svg.querySelectorAll<SVGCircleElement>('[data-eyeball]'));
          gsap.timeline()
            .to(eyes, { scaleY: 0.05, duration: 0.07, transformOrigin: 'center' })
            .to(eyes, { scaleY: 1, duration: 0.12 })
            .call(scheduleBlink);
        } else scheduleBlink();
      }, 3500 + Math.random() * 5000);
    };
    scheduleBlink();

    return () => { cancelAnimationFrame(raf); clearTimeout(blinkTimer); };
  }, [mouseRef]);

  return (
    <svg ref={svgRef} viewBox={`0 0 ${VW} ${VH}`} width={VW} height={VH} overflow="visible">
      {/* Wide dome body – like AnimatedCharacters orange character */}
      <rect x="14" y="65" width="192" height="165" rx="0" fill="#8B5CF6" />
      <ellipse cx="110" cy="65" rx="96" ry="68" fill="#8B5CF6" />
      {/* Highlight */}
      <ellipse cx="68" cy="44" rx="46" ry="28" fill="rgba(255,255,255,0.1)" />

      {/* Wobbly antenna */}
      <g ref={antennaRef}>
        <line x1="94" y1="18" x2="94" y2="-8" stroke="#E07B55" strokeWidth="3.5" strokeLinecap="round" />
        <circle cx="94" cy="-14" r="9" fill="#FDCB6E" />
        <circle cx="94" cy="-14" r="4.5" fill="#F39C12" />
      </g>

      {/* Left eyeball */}
      <circle data-eyeball="l" cx={LE.x} cy={LE.y} r="15" fill="white" />
      <g ref={lPupilRef}>
        <circle cx={LE.x} cy={LE.y} r="7.5" fill="#0F0A2A" />
        <circle cx={LE.x - 3} cy={LE.y - 3} r="2.8" fill="white" opacity="0.55" />
      </g>

      {/* Right eyeball */}
      <circle data-eyeball="r" cx={RE.x} cy={RE.y} r="15" fill="white" />
      <g ref={rPupilRef}>
        <circle cx={RE.x} cy={RE.y} r="7.5" fill="#0F0A2A" />
        <circle cx={RE.x - 3} cy={RE.y - 3} r="2.8" fill="white" opacity="0.55" />
      </g>

      {/* Cheeky smirk */}
      <path d="M 56 124 Q 94 148 132 124" stroke="#0F0A2A" strokeWidth="4" fill="none" strokeLinecap="round" />
      {/* Rosy cheeks */}
      <ellipse cx="50" cy="116" rx="10" ry="6" fill="#FF8C42" opacity="0.35" />
      <ellipse cx="138" cy="116" rx="10" ry="6" fill="#FF8C42" opacity="0.35" />
    </svg>
  );
}

// ── Single flying hover ────────────
function FlyingChar() {
  return (
      <div className={styles.flyOuter}>
        <div className={styles.flyInner}>
          <svg
              className={styles.paperPlane}
              viewBox="0 0 100 100"
              width="80"
              height="80"
              xmlns="http://www.w3.org/2000/svg"
          >
            <defs>
              <filter id="planeGlow" x="-20%" y="-20%" width="140%" height="140%">
                <feGaussianBlur stdDeviation="1.5" result="blur" />
                <feComposite in="SourceGraphic" in2="blur" operator="over" />
              </filter>
              {/* Gradient for the main wing to show light hitting the surface */}
              <linearGradient id="planeGrad" x1="0%" y1="0%" x2="100%" y2="0%">
                <stop offset="0%" stopColor="#FDE047" />
                <stop offset="100%" stopColor="#FACC15" />
              </linearGradient>
            </defs>

            <g filter="url(#planeGlow)">
              {/* Shadow/Underside facet */}
              <path d="M 20 45 L 85 50 L 45 55 Z" fill="#92400E" opacity="0.4" />

              {/* Main top wing */}
              <path d="M 20 45 L 85 50 L 35 25 Z" fill="url(#planeGrad)" />

              {/* Vertical side body */}
              <path d="M 20 45 L 85 50 L 55 65 L 45 55 Z" fill="#EAB308" />

              {/* Bottom fold shadow */}
              <path d="M 45 55 L 85 50 L 55 65 Z" fill="#CA8A04" />

              {/* Sharp leading edge and crease highlight */}
              <path
                  d="M 20 45 L 85 50"
                  stroke="white"
                  strokeWidth="0.5"
                  strokeOpacity="0.7"
                  strokeLinecap="round"
              />
            </g>
          </svg>

          <div className={styles.trails}>
            <div className={styles.trailLine} />
            <div className={styles.trailLine} />
            <div className={styles.trailLine} />
          </div>
        </div>
      </div>
  );
}

// ── Main export ──────────────────────────────────────────────────────────────
export default function CornerCharacters() {
  const mouseRef = useMouse();

  return (
    <>
      {/* Bottom-left corner: purple rectangle */}
      <div className={`${styles.outerWrapper} ${styles.cornerBigLeft}`}>
        <LeftCornerChar mouseRef={mouseRef} />
      </div>

      {/* Bottom-right corner: orange dome */}
      <div className={`${styles.outerWrapper} ${styles.cornerBigRight}`}>
        <RightCornerChar mouseRef={mouseRef} />
      </div>

      {/* One yellow character that flies back and forth between both corners */}
      <FlyingChar />
    </>
  );
}
