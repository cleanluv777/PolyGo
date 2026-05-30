import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, DatePicker, Form, Input, message } from 'antd';
import { CopyOutlined } from '@ant-design/icons';
import gsap from 'gsap';
import type { Dayjs } from 'dayjs';
import { createPlan } from '../../../services/api';
import type { PlanResponse } from '../../../services/api';
import { generateInviteCode } from '../../../utils/inviteCode';
import PeekingChars from './PeekingChars';
import type { PeekStage } from './PeekingChars';
import styles from './index.module.css';

interface CreatePlanModalProps {
  open: boolean;
  onClose: () => void;
}

type FormValues = {
  title: string;
  description?: string;
  deadline?: Dayjs;
};


const CONFETTI = [
  { left: '12%', color: '#fbbf24', delay: '0s',    dur: '2.0s' },
  { left: '28%', color: '#f87171', delay: '0.3s',  dur: '2.5s', circle: true },
  { left: '45%', color: '#34d399', delay: '0.6s',  dur: '2.2s' },
  { left: '62%', color: '#60a5fa', delay: '0.1s',  dur: '2.8s', circle: true },
  { left: '78%', color: '#fbbf24', delay: '0.9s',  dur: '2.1s' },
  { left: '55%', color: '#a78bfa', delay: '1.2s',  dur: '2.4s', circle: true },
];

function MiniChar({ color, eyeType }: { color: string; eyeType: 'white' | 'dark' }) {
  return (
    <div className={styles.miniChar}>
      <div className={styles.miniBody} style={{ width: 10, height: 15, background: color }}>
        <div className={styles.miniEyes}>
          {eyeType === 'white' ? (
            <>
              <div className={styles.miniEyeWhite} />
              <div className={styles.miniEyeWhite} />
            </>
          ) : (
            <>
              <div className={styles.miniEyeDark} />
              <div className={styles.miniEyeDark} />
            </>
          )}
        </div>
      </div>
    </div>
  );
}

function GeneratingPanel() {
  const chars = [
    { color: '#6C3FF5', w: 12, h: 26, delay: '0s',    eye: 'white' as const },
    { color: '#FF9B6B', w: 20, h: 16, delay: '0.1s',  eye: 'dark' as const, radius: '10px 10px 0 0' },
    { color: '#2D2D2D', w: 12, h: 20, delay: '0.2s',  eye: 'white' as const },
    { color: '#E8D754', w: 11, h: 22, delay: '0.15s', eye: 'dark' as const },
    { color: '#3b82f6', w: 10, h: 18, delay: '0.05s', eye: 'white' as const, radius: '5px 5px 0 0' },
  ];

  return (
    <div className={styles.generatingPanel}>
      <div className={styles.bouncingChars}>
        {chars.map((c, i) => (
          <div
            key={i}
            className={styles.bouncingChar}
            style={{
              width: c.w,
              height: c.h,
              background: c.color,
              borderRadius: c.radius ?? '4px 4px 0 0',
              animation: `dotBounce 0.5s ease-in-out ${c.delay} infinite`,
            }}
          >
            <div style={{
              position: 'absolute', top: 4, left: '50%', transform: 'translateX(-50%)',
              display: 'flex', gap: 2,
            }}>
              {c.eye === 'white' ? (
                <>
                  <div style={{ width: 3, height: 3, background: 'radial-gradient(circle at 65% 58%, #1a1a2e 38%, white 38%)', borderRadius: '50%' }} />
                  <div style={{ width: 3, height: 3, background: 'radial-gradient(circle at 65% 58%, #1a1a2e 38%, white 38%)', borderRadius: '50%' }} />
                </>
              ) : (
                <>
                  <div style={{ width: 3, height: 3, background: '#2D2D2D', borderRadius: '50%' }} />
                  <div style={{ width: 3, height: 3, background: '#2D2D2D', borderRadius: '50%' }} />
                </>
              )}
            </div>
          </div>
        ))}
      </div>
      <div className={styles.generatingText}>小伙伴们正在抽签…</div>
      <div className={styles.loadingDots}>
        <div className={styles.loadingDot} style={{ background: '#6C3FF5', animationDelay: '0s' }} />
        <div className={styles.loadingDot} style={{ background: '#3b82f6', animationDelay: '0.1s' }} />
        <div className={styles.loadingDot} style={{ background: '#E8D754', animationDelay: '0.2s' }} />
      </div>
    </div>
  );
}

function CreatedPanel({
  inviteCode,
  plan,
  onEnter,
  onRestart,
}: {
  inviteCode: string;
  plan: PlanResponse;
  onEnter: () => void;
  onRestart: () => void;
}) {
  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(inviteCode);
      message.success('邀请码已复制');
    } catch {
      message.error('复制失败，请手动复制');
    }
  }

  void plan;

  return (
    <div className={styles.createdPanel}>
      <div className={styles.codeLabel}>你的专属邀请码</div>
      <div className={styles.inviteCode}>{inviteCode}</div>
      <div className={styles.codeHint}>6 位数字，随机生成</div>
      <Button
        block
        icon={<CopyOutlined />}
        className={styles.copyBtn}
        onClick={handleCopy}
      >
        复制邀请码
      </Button>
      <div className={styles.actionRow}>
        <Button className={styles.actionBtn} onClick={onEnter}>进入计划</Button>
        <Button className={styles.actionBtn} onClick={onRestart}>重新发起</Button>
      </div>
    </div>
  );
}

export default function CreatePlanModal({ open, onClose }: CreatePlanModalProps) {
  const navigate = useNavigate();
  const [stage, setStage] = useState<PeekStage>('form');
  const [inviteCode, setInviteCode] = useState('');
  const [createdPlan, setCreatedPlan] = useState<PlanResponse | null>(null);
  const [error, setError] = useState('');
  const [form] = Form.useForm<FormValues>();

  // Refs for character face in the modal header
  const modalRef = useRef<HTMLDivElement>(null);
  const faceRef = useRef<HTMLDivElement>(null);
  const lBallRef = useRef<HTMLDivElement>(null);
  const rBallRef = useRef<HTMLDivElement>(null);
  const lPupilRef = useRef<HTMLDivElement>(null);
  const rPupilRef = useRef<HTMLDivElement>(null);
  const mouseRef = useRef({ x: 0, y: 0 });

  // Face tracking – same dual-layer as CharacterCard: whole face shifts + pupils orbit
  useEffect(() => {
    if (!open) return;
    const onMove = (e: MouseEvent) => { mouseRef.current = { x: e.clientX, y: e.clientY }; };
    window.addEventListener('mousemove', onMove);

    let raf: number;
    const tick = () => {
      if (modalRef.current && faceRef.current) {
        const rect = modalRef.current.getBoundingClientRect();
        const cx = rect.left + rect.width / 2;
        const cy = rect.top + 55;
        const dx = mouseRef.current.x - cx;
        const dy = mouseRef.current.y - cy;
        gsap.to(faceRef.current, {
          x: Math.max(-8, Math.min(8, dx / 20)),
          y: Math.max(-4, Math.min(4, dy / 28)),
          duration: 0.12, ease: 'power2.out',
        });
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
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);

    let blinkTimer: ReturnType<typeof setTimeout>;
    const scheduleBlink = () => {
      blinkTimer = setTimeout(() => {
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
  }, [open]);

  useEffect(() => {
    if (!open) {
      const t = setTimeout(() => {
        setStage('form');
        setCreatedPlan(null);
        setInviteCode('');
        setError('');
        form.resetFields();
      }, 300);
      return () => clearTimeout(t);
    }
  }, [open, form]);

  if (!open) return null;

  async function handleSubmit(values: FormValues) {
    const code = generateInviteCode();
    setInviteCode(code);
    setStage('generating');
    setError('');

    const [planResult] = await Promise.allSettled([
      createPlan({
        title: values.title,
        description: values.description,
        deadline: values.deadline?.toISOString(),
        invite_code: code,
      }),
      new Promise<void>(resolve => setTimeout(resolve, 200)),
    ]);

    if (planResult.status === 'fulfilled') {
      setCreatedPlan(planResult.value);
      setStage('created');
    } else {
      setStage('form');
      const msg = planResult.reason instanceof Error
        ? planResult.reason.message
        : '创建计划失败，请重试';
      setError(msg);
    }
  }

  function handleRestart() {
    setStage('form');
    setCreatedPlan(null);
    setInviteCode('');
    setError('');
    form.resetFields();
  }

  function handleEnter() {
    if (createdPlan) navigate(`/plans/${createdPlan.id}`);
  }

  return (
    <div
      className={styles.overlay}
      onClick={e => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div ref={modalRef} className={styles.modal}>
        <PeekingChars stage={stage} />

        <div className={styles.header}>
          {/* Close button – absolute top-right */}
          <button className={styles.closeBtn} onClick={onClose} aria-label="关闭">✕</button>

          {/* Character face: eye group shifts toward cursor, pupils orbit inside */}
          <div ref={faceRef} className={styles.headFaceWrap}>
            <div className={styles.headEyeRow}>
              <div ref={lBallRef} className={styles.headEyeball}>
                <div ref={lPupilRef} className={styles.headPupil} />
              </div>
              <div ref={rBallRef} className={styles.headEyeball}>
                <div ref={rPupilRef} className={styles.headPupil} />
              </div>
            </div>
          </div>

          {/* Text below the eyes */}
          <div className={styles.headTextBlock}>
            <div className={styles.headerTitle}>
              {stage === 'created' ? '邀请码出炉了！' : '发起一个计划'}
            </div>
            <div className={styles.headerSub}>
              {stage === 'created'
                ? '把它发给朋友，等他们说"我来了！"'
                : '填好就出发，小伙伴们在等你'}
            </div>
          </div>

          {stage === 'created' && CONFETTI.map((c, i) => (
            <div
              key={i}
              className={styles.confetto}
              style={{
                left: c.left,
                background: c.color,
                animationDelay: c.delay,
                animationDuration: c.dur,
                borderRadius: c.circle ? '50%' : undefined,
              }}
            />
          ))}
        </div>

        {stage === 'form' && (
          <div className={styles.body}>
            {error && <div className={styles.errorBox}>{error}</div>}
            <Form form={form} onFinish={handleSubmit} layout="vertical">
              <Form.Item
                name="title"
                rules={[{ required: true, message: '请输入计划名称' }]}
                style={{ marginBottom: 14 }}
                label={
                  <span className={styles.fieldLabel}>
                    <MiniChar color="#6C3FF5" eyeType="white" />
                    计划名称
                  </span>
                }
              >
                <Input placeholder="给这次计划起个名字" size="large" />
              </Form.Item>

              <Form.Item
                name="description"
                style={{ marginBottom: 14 }}
                label={
                  <span className={styles.fieldLabel}>
                    <MiniChar color="#FF9B6B" eyeType="dark" />
                    描述一下
                  </span>
                }
              >
                <Input.TextArea
                  placeholder="简单说说这次计划…"
                  rows={3}
                  style={{ borderRadius: 10, resize: 'none' }}
                />
              </Form.Item>

              <Form.Item
                name="deadline"
                style={{ marginBottom: 20 }}
                label={
                  <span className={styles.fieldLabel}>
                    <MiniChar color="#E8D754" eyeType="dark" />
                    截止时间
                  </span>
                }
              >
                <DatePicker placeholder="选择日期（可选）" size="large" />
              </Form.Item>

              <Button
                type="primary"
                htmlType="submit"
                block
                size="large"
                className={styles.submitBtn}
              >
                ✦ 生成我的专属邀请码
              </Button>
            </Form>
          </div>
        )}

        {stage === 'generating' && <GeneratingPanel />}

        {stage === 'created' && createdPlan && (
          <CreatedPanel
            inviteCode={inviteCode}
            plan={createdPlan}
            onEnter={handleEnter}
            onRestart={handleRestart}
          />
        )}
      </div>
    </div>
  );
}
