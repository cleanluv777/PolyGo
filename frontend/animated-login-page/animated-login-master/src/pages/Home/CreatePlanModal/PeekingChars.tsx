import styles from './PeekingChars.module.css';

export type PeekStage = 'form' | 'generating' | 'created';

interface PeekingCharsProps {
  stage: PeekStage;
}

export default function PeekingChars({ stage }: PeekingCharsProps) {
  const isGenerating = stage === 'generating';
  const isCreated = stage === 'created';

  function charClass(color: string) {
    const base = `${styles.char} ${styles[color]}`;
    if (isGenerating) return `${base} ${styles.bouncing}`;
    if (isCreated)    return `${base} ${styles.created}`;
    return base;
  }

  return (
    <div className={styles.row}>
      {/* 紫色：最好奇 */}
      <div className={charClass('purple')}>
        <div className={styles.body} style={{ width: 38, height: 72, background: '#6C3FF5' }}>
          <div className={styles.eyes}>
            <div className={styles.eyeball}><div className={styles.pupil} /></div>
            <div className={styles.eyeball}><div className={styles.pupil} /></div>
          </div>
        </div>
      </div>

      {/* 橙色：憨憨 */}
      <div className={charClass('orange')}>
        <div className={styles.body} style={{ width: 52, height: 38, background: '#FF9B6B', borderRadius: '26px 26px 0 0' }}>
          <div className={styles.eyes} style={{ top: 10, gap: 12 }}>
            <div className={styles.dotEye} />
            <div className={styles.dotEye} />
          </div>
        </div>
      </div>

      {/* 黑色：害羞 */}
      <div className={charClass('black')}>
        <div className={styles.body} style={{ width: 32, height: 55, background: '#2D2D2D' }}>
          <div className={styles.eyes} style={{ gap: 6 }}>
            <div className={styles.eyeball} style={{ width: 8, height: 8 }}><div className={styles.pupil} style={{ width: 4, height: 4 }} /></div>
            <div className={styles.eyeball} style={{ width: 8, height: 8 }}><div className={styles.pupil} style={{ width: 4, height: 4 }} /></div>
          </div>
        </div>
      </div>

      {/* 黄色：活泼 */}
      <div className={charClass('yellow')}>
        <div className={styles.body} style={{ width: 34, height: 60, background: '#E8D754' }}>
          <div className={styles.eyes} style={{ top: 12, gap: 8 }}>
            <div className={styles.dotEye} />
            <div className={styles.dotEye} />
          </div>
          <div className={styles.mouth} style={{ width: isCreated ? 18 : 12 }} />
        </div>
      </div>

      {/* 蓝色：小旁观者 */}
      <div className={charClass('blue')}>
        <div className={styles.body} style={{ width: 28, height: 48, background: '#3b82f6', borderRadius: '14px 14px 0 0' }}>
          <div className={styles.eyes} style={{ gap: 5 }}>
            <div className={styles.eyeball} style={{ width: 8, height: 8 }}><div className={styles.pupil} style={{ width: 4, height: 4 }} /></div>
            <div className={styles.eyeball} style={{ width: 8, height: 8 }}><div className={styles.pupil} style={{ width: 4, height: 4 }} /></div>
          </div>
        </div>
      </div>
    </div>
  );
}
