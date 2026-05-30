import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, Form, Input, Spin, message } from 'antd';
import gsap from 'gsap';
import { joinPlanByCode } from '../../services/api';
import CornerCharacters from '../../components/CornerCharacters';
import CreatePlanModal from './CreatePlanModal';
import styles from './index.module.css';

type Mode = 'entry' | 'joining';

interface PlanItem {
  id: string;
  title: string;
  deadline?: string;
  memberCount: number;
}

// ── Paper Airplane SVG ───────────────────────────────────────────────────────
function PaperAirplane({ hovered }: { hovered: boolean }) {
  return (
    <svg width="90" height="90" viewBox="0 0 90 90" fill="none">
      {/* Glow behind when hovered */}
      <ellipse cx="50" cy="52" rx="26" ry="8" fill="rgba(255,255,255,0.12)"
        style={{ opacity: hovered ? 1 : 0, transition: '0.4s' }} />

      <g style={{
        transform: hovered ? 'translate(8px, -8px) rotate(-8deg)' : 'translate(0,0) rotate(0deg)',
        transformOrigin: '50px 45px',
        transition: '0.5s cubic-bezier(0.175,0.885,0.32,1.275)',
      }}>
        {/* Drop shadow */}
        <path d="M18 58 L68 28 L56 64 L44 55 Z"
          fill="rgba(0,0,0,0.18)" transform="translate(3,4)" />

        {/* Main body – top panel */}
        <path d="M18 58 L68 28 L56 64 L44 55 Z" fill="rgba(255,255,255,0.95)" />

        {/* Right fold / under-wing */}
        <path d="M44 55 L56 64 L50 66 Z" fill="rgba(255,255,255,0.55)" />

        {/* Left trailing edge shadow crease */}
        <path d="M44 55 L68 28" stroke="rgba(0,0,0,0.15)" strokeWidth="1.2" strokeLinecap="round" />

        {/* Belly fold crease */}
        <path d="M32 52 L56 38" stroke="rgba(0,0,0,0.1)" strokeWidth="1" strokeLinecap="round" />

        {/* Nose tip detail */}
        <path d="M65 30 L72 24 L68 32 Z" fill="rgba(255,255,255,0.6)" />

        {/* Cockpit window hint */}
        <circle cx="58" cy="36" r="2.5" fill="rgba(180,220,255,0.55)" />
      </g>

      {/* Speed trails (appear on hover) */}
      {[0, 1, 2].map((i) => (
        <path key={i}
          d={`M ${18 - i * 8} ${56 + i * 4} L ${8 - i * 8} ${54 + i * 4}`}
          stroke="rgba(255,255,255,0.6)"
          strokeWidth={1.5 - i * 0.4}
          strokeLinecap="round"
          style={{ opacity: hovered ? 1 - i * 0.3 : 0, transition: `opacity 0.3s ${i * 0.08}s` }}
        />
      ))}
    </svg>
  );
}

// ── Join icon ────────────────────────────────────────────────────────────────
function JoinIcon({ hovered }: { hovered: boolean }) {
  return (
    <svg width="90" height="90" viewBox="0 0 90 90" fill="none">
      {/* Envelope body */}
      <g style={{
        transform: hovered ? 'translateY(-5px)' : 'none',
        transition: '0.4s cubic-bezier(0.175,0.885,0.32,1.275)',
      }}>
        <rect x="14" y="30" width="54" height="38" rx="6" fill="rgba(255,255,255,0.9)" />
        {/* Flap open on hover */}
        <path d={hovered ? 'M14 30 L41 46 L68 30' : 'M14 30 L41 22 L68 30'}
          fill="rgba(255,255,255,0.7)"
          style={{ transition: '0.35s ease' }} />
        <path d="M14 30 L41 46 L68 30" stroke="rgba(0,0,0,0.1)" strokeWidth="1" fill="none" />
        {/* Letter lines */}
        <rect x="24" y="50" width="24" height="2.5" rx="1.25" fill="rgba(0,0,0,0.15)" />
        <rect x="24" y="56" width="36" height="2.5" rx="1.25" fill="rgba(0,0,0,0.1)" />
        <rect x="24" y="62" width="28" height="2.5" rx="1.25" fill="rgba(0,0,0,0.08)" />
      </g>

      {/* Entry arrow badge */}
      <circle cx="68" cy="28" r="11" fill="rgba(255,255,255,0.25)"
        style={{ transform: hovered ? 'scale(1.15)' : 'scale(1)', transformOrigin: '68px 28px', transition: '0.3s' }} />
      <path d="M64 28 L70 28 M67 24 L72 28 L67 32"
        stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"
        style={{ opacity: hovered ? 1 : 0.7, transition: '0.3s' }} />
    </svg>
  );
}

// ── Character card with tracking eyes ────────────────────────────────────────
function CharacterCard({
  color,
  children,
  excitedKey,
  onMouseEnter,
  onMouseLeave,
  className,
}: {
  color: string;
  children: React.ReactNode;
  excitedKey?: number;
  onMouseEnter?: () => void;
  onMouseLeave?: () => void;
  className?: string;
}) {
  const cardRef = useRef<HTMLDivElement>(null);
  const faceRef = useRef<HTMLDivElement>(null);
  const lBallRef = useRef<HTMLDivElement>(null);
  const rBallRef = useRef<HTMLDivElement>(null);
  const lPupilRef = useRef<HTMLDivElement>(null);
  const rPupilRef = useRef<HTMLDivElement>(null);
  const mouseRef = useRef({ x: 0, y: 0 });
  const excitedRef = useRef(false);
  const prevKeyRef = useRef(excitedKey);

  useEffect(() => {
    const onMove = (e: MouseEvent) => { mouseRef.current = { x: e.clientX, y: e.clientY }; };
    window.addEventListener('mousemove', onMove);

    let raf: number;
    const tick = () => {
      if (!excitedRef.current) {
        // Face-level tracking: entire face group shifts toward cursor (like AnimatedCharacters)
        if (cardRef.current && faceRef.current) {
          const rect = cardRef.current.getBoundingClientRect();
          const cx = rect.left + rect.width / 2;
          const cy = rect.top + rect.height * 0.28;
          const dx = mouseRef.current.x - cx;
          const dy = mouseRef.current.y - cy;
          const faceX = Math.max(-7, Math.min(7, dx / 22));
          const faceY = Math.max(-4, Math.min(4, dy / 32));
          gsap.to(faceRef.current, { x: faceX, y: faceY, duration: 0.12, ease: 'power2.out' });
        }

        const track = (ball: HTMLDivElement | null, pupil: HTMLDivElement | null) => {
          if (!ball || !pupil) return;
          const r = ball.getBoundingClientRect();
          const dx = mouseRef.current.x - (r.left + r.width / 2);
          const dy = mouseRef.current.y - (r.top + r.height / 2);
          const a = Math.atan2(dy, dx);
          const d = Math.min(Math.sqrt(dx * dx + dy * dy), 4.5);
          gsap.to(pupil, { x: Math.cos(a) * d, y: Math.sin(a) * d, duration: 0.08, ease: 'power2.out' });
        };
        track(lBallRef.current, lPupilRef.current);
        track(rBallRef.current, rPupilRef.current);
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);

    // Blink via transform – zero layout impact
    let blinkTimer: number;
    const scheduleBlink = () => {
      blinkTimer = window.setTimeout(() => {
        const lb = lBallRef.current, rb = rBallRef.current;
        if (lb && rb) {
          gsap.timeline()
            .to([lb, rb], { scaleY: 0.05, duration: 0.07, transformOrigin: 'center' })
            .to([lb, rb], { scaleY: 1, duration: 0.12 })
            .call(scheduleBlink);
        } else scheduleBlink();
      }, 3000 + Math.random() * 5000);
    };
    scheduleBlink();

    return () => {
      window.removeEventListener('mousemove', onMove);
      cancelAnimationFrame(raf);
      clearTimeout(blinkTimer);
    };
  }, []);

  // Excited orbital spin when excitedKey changes
  useEffect(() => {
    if (excitedKey === prevKeyRef.current || excitedKey === undefined) return;
    prevKeyRef.current = excitedKey;
    excitedRef.current = true;

    const proxy = { angle: 0 };
    const radius = 5;

    gsap.to(proxy, {
      angle: Math.PI * 2 * 3.5, // 3.5 full revolutions
      duration: 1.6,
      ease: 'power2.inOut',
      onUpdate() {
        if (lPupilRef.current) {
          gsap.set(lPupilRef.current, {
            x: Math.cos(proxy.angle) * radius,
            y: Math.sin(proxy.angle) * radius,
          });
        }
        if (rPupilRef.current) {
          gsap.set(rPupilRef.current, {
            x: Math.cos(proxy.angle + Math.PI * 0.6) * radius,
            y: Math.sin(proxy.angle + Math.PI * 0.6) * radius,
          });
        }
      },
      onComplete() {
        excitedRef.current = false;
      },
    });
  }, [excitedKey]);

  return (
    <div
      ref={cardRef}
      className={`${styles.charCard} ${className || ''}`}
      style={{ '--card-color': color } as React.CSSProperties}
      onMouseEnter={onMouseEnter}
      onMouseLeave={onMouseLeave}
    >
      {/* Face group – moves as a whole toward cursor, then pupils track inside */}
      <div ref={faceRef} className={styles.cardFaceWrap}>
        <div className={styles.cardEyeRow}>
          <div ref={lBallRef} className={styles.cardEyeball}>
            <div ref={lPupilRef} className={styles.cardPupil} />
          </div>
          <div ref={rBallRef} className={styles.cardEyeball}>
            <div ref={rPupilRef} className={styles.cardPupil} />
          </div>
        </div>
      </div>

      {/* Content area */}
      <div className={styles.cardContent}>
        {children}
      </div>
    </div>
  );
}

// ── Plan list ────────────────────────────────────────────────────────────────
function PlanListSection({
  title, plans, emptyText, onCardClick, accentColor,
}: {
  title: string; plans: PlanItem[]; emptyText: string; onCardClick: (id: string) => void; accentColor: string;
}) {
  return (
    <div className={styles.listSection} style={{ '--accent-color': accentColor } as React.CSSProperties}>
      <h3 className={styles.listTitle}>
        <span className={styles.listDot} style={{ background: accentColor }} />
        {title}
      </h3>
      {plans.length === 0 ? (
        <p className={styles.emptyState}>{emptyText}</p>
      ) : (
        <div className={styles.planCards}>
          {plans.map((plan) => (
            <div key={plan.id} className={styles.planCard} onClick={() => onCardClick(plan.id)}>
              <span className={styles.planName}>{plan.title}</span>
              {plan.deadline && <span className={styles.planMeta}>{plan.deadline}</span>}
              <span className={styles.planMeta}>👥 {plan.memberCount} 人</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ── Main component ───────────────────────────────────────────────────────────
export default function Home() {
  const navigate = useNavigate();
  const [mode, setMode] = useState<Mode>('entry');
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [joinLoading, setJoinLoading] = useState(false);
  const [hoveredCard, setHoveredCard] = useState<'create' | 'join' | null>(null);
  const [createExcitedKey, setCreateExcitedKey] = useState(0);
  const [joinExcitedKey, setJoinExcitedKey] = useState(0);
  const [form] = Form.useForm<{ inviteCode: string }>();

  // if (!hasToken()) return <Navigate to="/login" replace />;

  async function handleJoinPlan(values: { inviteCode: string }) {
    setJoinLoading(true);
    setMode('joining');
    try {
      const plan = await joinPlanByCode(values.inviteCode);
      setJoinExcitedKey((k) => k + 1);
      message.success('已加入出行计划');
      navigate(`/plans/${plan.id}`);
    } catch (err) {
      setMode('entry');
      message.error(err instanceof Error ? err.message : '加入计划失败');
    } finally {
      setJoinLoading(false);
    }
  }

  function handleLogout() {
    localStorage.removeItem('access_token');
    navigate('/login', { replace: true });
  }

  function handleModalClose() {
    setShowCreateModal(false);
    setCreateExcitedKey((k) => k + 1);
  }

  return (
    <div className={styles.page}>
      {/* Floating ambient glow orbs */}
      <div className={styles.glow1} />
      <div className={styles.glow2} />
      <div className={styles.glow3} />
      <div className={styles.glow4} />

      {/* Decorative background elements */}
      <div className={styles.geoGrid} />
      <div className={styles.clayBubblePurple} />
      <div className={styles.clayBubbleOrange} />
      <div className={styles.clayBubbleMint} />
      <div className={styles.embossRingHome} />
      <div className={styles.embossSquare} />
      <div className={styles.floatingTri1} />
      <div className={styles.floatingTri2} />

      <CornerCharacters />

      {/* Floating brand – light glass pill, top-left */}
      <div className={styles.floatingBrand}>
        <div className={styles.brandLogoWrap}>
          <svg width="16" height="16" viewBox="0 0 28 28" fill="none">
            <path d="M7 14L12 9L17 14L12 19L7 14Z" fill="#6C3FF5" fillOpacity="0.95" />
            <path d="M13 14L18 9L21 12V16L18 19L13 14Z" fill="#6C3FF5" fillOpacity="0.55" />
          </svg>
        </div>
        <span className={styles.brandName}>聚行</span>
      </div>

      {/* Logout button – top-right */}
      <button className={styles.logoutBtn} onClick={handleLogout}>退出登录</button>

      {/* Main content */}
      <main className={styles.main}>
        <div className={styles.greeting}>
          <h2 className={styles.greetingTitle}>准备好出发了吗？</h2>
          <p className={styles.greetingSubtitle}>一键开启你的完美聚会</p>
        </div>

        {mode === 'entry' && (
          <>
            <div className={styles.entrySection}>
              {/* Create plan card – purple, matches Login palette */}
              <CharacterCard
                color="#2E7AF1"
                excitedKey={createExcitedKey}
                onMouseEnter={() => setHoveredCard('create')}
                onMouseLeave={() => setHoveredCard(null)}
              >
                <div className={styles.cardIconWrap}>
                  <PaperAirplane hovered={hoveredCard === 'create'} />
                </div>
                <h3 className={styles.cardTitle}>出发！我来组局</h3>
                <p className={styles.cardSubtitle}>一个邀请码搞定所有人</p>
                <Button block className={styles.cardBtn} onClick={() => setShowCreateModal(true)}>
                  立即发起
                </Button>
              </CharacterCard>

              {/* Join plan card – orange, matches Login palette */}
              <CharacterCard
                color="#FB923C"
                excitedKey={joinExcitedKey}
                onMouseEnter={() => setHoveredCard('join')}
                onMouseLeave={() => setHoveredCard(null)}
              >
                <div className={styles.cardIconWrap}>
                  <JoinIcon hovered={hoveredCard === 'join'} />
                </div>
                <h3 className={styles.cardTitle}>我来了！</h3>
                <p className={styles.cardSubtitle}>收到邀请码了？输进来，马上加入</p>
                <Form form={form} onFinish={handleJoinPlan} style={{ width: '100%' }}>
                  <div className={styles.inviteGroup}>
                    <Form.Item
                      name="inviteCode"
                      rules={[{ required: true, message: '请输入邀请码' }]}
                      style={{ flex: 1, marginBottom: 0 }}
                    >
                      <Input placeholder="粘贴或输入邀请码" className={styles.inviteGroupInput} size="large" />
                    </Form.Item>
                    <Button htmlType="submit" loading={joinLoading} className={styles.inviteGroupBtn}>
                      加入
                    </Button>
                  </div>
                </Form>
              </CharacterCard>
            </div>

            {/* Plan lists */}
            <div className={styles.planLists}>
              <PlanListSection
                title="我发起的计划"
                accentColor="#06B6D4"
                plans={[]}
                emptyText="空空如也……大家都在等你发起第一个计划呢！"
                onCardClick={(id) => navigate(`/plans/${id}`)}
              />
              <PlanListSection
                title="我参与的计划"
                accentColor="#FDCB6E"
                plans={[]}
                emptyText="还没收到邀请？把链接甩给朋友，让他们先约你！"
                onCardClick={(id) => navigate(`/plans/${id}`)}
              />
            </div>
          </>
        )}

        {mode === 'joining' && (
          <div className={styles.loadingPanel}>
            <Spin size="large" />
            <p>正在加入计划...</p>
          </div>
        )}
      </main>

      <CreatePlanModal open={showCreateModal} onClose={handleModalClose} />
    </div>
  );
}
