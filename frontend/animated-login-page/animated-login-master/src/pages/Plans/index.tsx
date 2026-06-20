import { useEffect, useMemo, useRef, useState } from 'react';
import { APILoader, Map, useMapContext } from '@uiw/react-amap';
import { Navigate, useNavigate, useParams } from 'react-router-dom';
import { Button, Form, Input, InputNumber, Select, Spin, Typography, message } from 'antd';
import {
  CalendarOutlined,
  CheckCircleOutlined,
  CloseOutlined,
  CompassOutlined,
  CopyOutlined,
  EditOutlined,
  EnvironmentOutlined,
  LinkOutlined,
  LoginOutlined,
  LogoutOutlined,
  ReloadOutlined,
  RobotOutlined,
  SaveOutlined,
  SearchOutlined,
  TeamOutlined,
  ThunderboltOutlined,
} from '@ant-design/icons';
import type {
  AvailabilityResponse,
  ClarificationQuestionResponse,
  CustomItineraryDraftResponse,
  LocationRecommendationBundleResponse,
  PlanResponse,
  RecommendedItineraryResponse,
  RecommendedRegionResponse,
  RegionVoteValue,
  TimePeriod,
  TimeRecommendationResponse,
  TransportationMode,
  TravelAgentResponse,
} from '../../services/api';
import {
  AUTH_EXPIRED_MESSAGE,
  addCustomItineraryStop,
  answerClarificationQuestion,
  askTravelAgent,
  clearStoredAccessToken,
  createAvailability,
  createOrRestorePlanLocationRecommendation,
  createPlan,
  deleteAvailability,
  finalizeRecommendationItinerary,
  finalizeCustomItinerary,
  generateClarificationQuestions,
  generateRecommendationItineraries,
  generateRecommendationRegions,
  getCustomItinerary,
  getCurrentUser,
  getPlan,
  getStoredAccessToken,
  getTimeRecommendation,
  isAuthExpiredError,
  joinPlanByCode,
  joinPlanByInviteUrl,
  listAvailabilities,
  optimizeCustomItinerary,
  removeCustomItineraryStop,
  reorderCustomItinerary,
  selectRecommendationRegion,
  updatePlan,
  voteRecommendationRegion,
} from '../../services/api';
import PlanLocationSearch from './PlanLocationSearch';
import styles from './index.module.css';

const { Paragraph, Title } = Typography;

type PlanHomeMode = 'entry' | 'creating' | 'joining' | 'created';
type PlanningView = 'calendar' | 'map' | 'transportation';

const AMAP_KEY = import.meta.env.VITE_AMAP_KEY?.trim() || '';
const AMAP_SECURITY_CODE = import.meta.env.VITE_AMAP_SECURITY_CODE?.trim() || '';

type AvailabilityFormValues = {
  locationName: string;
  longitude: number;
  latitude: number;
  transportation: TransportationMode;
  note?: string;
};

const TIME_PERIOD_OPTIONS: Array<{ value: TimePeriod; label: string; hours: string }> = [
  { value: 'morning', label: '上午', hours: '9-12' },
  { value: 'afternoon', label: '下午', hours: '13-17' },
  { value: 'evening', label: '晚上', hours: '18-22' },
];

const TRANSPORTATION_OPTIONS: Array<{ value: TransportationMode; label: string }> = [
  { value: 'public_transport', label: '公共交通' },
  { value: 'driving', label: '打车' },
  { value: 'walking', label: '步行' },
  { value: 'cycling', label: '骑行' },
];

const DEFAULT_AVAILABILITY_FORM: AvailabilityFormValues = {
  locationName: '',
  longitude: 113.3245,
  latitude: 23.1291,
  transportation: 'public_transport',
};

function pad(value: number) {
  return String(value).padStart(2, '0');
}

function formatDateForApi(date: Date) {
  return `${date.getFullYear()}/${pad(date.getMonth() + 1)}/${pad(date.getDate())}`;
}

function buildDateOptions() {
  const formatter = new Intl.DateTimeFormat('zh-CN', { weekday: 'short' });
  return Array.from({ length: 7 }, (_, index) => {
    const date = new Date();
    date.setHours(0, 0, 0, 0);
    date.setDate(date.getDate() + index);

    return {
      value: formatDateForApi(date),
      dayLabel: `${pad(date.getMonth() + 1)}/${pad(date.getDate())}`,
      weekday: formatter.format(date),
    };
  });
}

function getSlotKey(availableDate: string, timePeriod: TimePeriod) {
  return `${availableDate}|${timePeriod}`;
}

function parseSlotKey(key: string) {
  const [availableDate, timePeriod] = key.split('|') as [string, TimePeriod];
  return { availableDate, timePeriod };
}

function getPeriodLabel(timePeriod: TimePeriod) {
  return TIME_PERIOD_OPTIONS.find((item) => item.value === timePeriod)?.label || timePeriod;
}

function getTransportationLabel(transportation: TransportationMode) {
  return TRANSPORTATION_OPTIONS.find((item) => item.value === transportation)?.label || transportation;
}

function getRecommendationTransportationLabel(transportation: string) {
  return TRANSPORTATION_OPTIONS.find((item) => item.value === transportation)?.label || transportation;
}

function getMemberLabel(plan: PlanResponse, memberId: string, index: number) {
  return plan.member_profiles.find((item) => item.id === memberId)?.username.trim() || `成员 ${index + 1}`;
}

function formatScore(score: number) {
  return `${Math.round(score * 100)}`;
}

function getRegionSourceLabel(source: RecommendedRegionResponse['source']) {
  if (source === 'weighted_center') return '成员折中';
  if (source === 'popular_seed') return '热门区域';
  if (source === 'poi_cluster') return 'POI 聚合';
  if (source === 'transit_grid') return '交通网格';
  return '混合推荐';
}

function formatMeters(value?: number | null) {
  if (!value) {
    return '0m';
  }
  return value >= 1000 ? `${(value / 1000).toFixed(1)}km` : `${value}m`;
}

function getRecommendationStatusLabel(status: LocationRecommendationBundleResponse['session']['status']) {
  const labels: Record<LocationRecommendationBundleResponse['session']['status'], string> = {
    draft: '待生成',
    regions_generated: '已生成区域',
    region_voting: '区域投票中',
    needs_owner_confirmation: '等待创建者确认',
    region_selected: '已确认区域',
    itineraries_generated: '行程已生成',
    clarifying: '偏好澄清中',
    finalized: '最终方案已确认',
  };
  return labels[status] || status;
}

function getWeatherSummary(weather?: Record<string, unknown> | null) {
  if (!weather) return '天气估算';
  const condition = typeof weather.condition === 'string' ? weather.condition : '';
  const temperature = typeof weather.temperature_c === 'number' ? `${weather.temperature_c}°C` : '';
  const conditionLabel = condition === 'rain' ? '雨天' : condition === 'hot' ? '偏热' : condition === 'cloudy' ? '多云' : condition;
  return [conditionLabel, temperature].filter(Boolean).join(' · ') || '天气估算';
}

function hasToken() {
  return Boolean(getStoredAccessToken());
}

type LoginNavigator = (to: string, options?: { replace?: boolean }) => void;

function redirectToLogin(navigate: LoginNavigator) {
  clearStoredAccessToken();
  message.warning(AUTH_EXPIRED_MESSAGE);
  navigate('/login', { replace: true });
}

function handleAuthExpired(error: unknown, navigate: LoginNavigator): boolean {
  if (!isAuthExpiredError(error)) {
    return false;
  }

  redirectToLogin(navigate);
  return true;
}

function BrandMark() {
  return (
    <svg width="16" height="16" viewBox="0 0 28 28" fill="none">
      <path d="M7 14L12 9L17 14L12 19L7 14Z" fill="#6C3FF5" fillOpacity="0.95" />
      <path d="M13 14L18 9L21 12V16L18 19L13 14Z" fill="#6C3FF5" fillOpacity="0.55" />
    </svg>
  );
}

/* ── Plan detail floating mascot ─────────────────────────────────────────── */
function PlanDetailMascot({ allSubmitted }: { allSubmitted: boolean }) {
  const svgRef = useRef<SVGSVGElement>(null);
  const lPupilRef = useRef<SVGCircleElement>(null);
  const rPupilRef = useRef<SVGCircleElement>(null);
  const mouseRef = useRef({ x: 0, y: 0 });

  useEffect(() => {
    const onMove = (e: MouseEvent) => { mouseRef.current = { x: e.clientX, y: e.clientY }; };
    window.addEventListener('mousemove', onMove);

    let raf: number;
    const VW = 96, VH = 112;
    const LE = { x: 34, y: 62 };
    const RE = { x: 62, y: 62 };

    const tick = () => {
      const svg = svgRef.current;
      if (svg && lPupilRef.current && rPupilRef.current) {
        const rect = svg.getBoundingClientRect();
        const sx = rect.width / VW;
        const sy = rect.height / VH;
        const trackEye = (c: { x: number; y: number }, pupil: SVGCircleElement) => {
          const esx = rect.left + c.x * sx;
          const esy = rect.top + c.y * sy;
          const dx = mouseRef.current.x - esx;
          const dy = mouseRef.current.y - esy;
          const a = Math.atan2(dy, dx);
          const d = Math.min(Math.sqrt(dx * dx + dy * dy) * 0.05, 3.5);
          pupil.style.transform = `translate(${Math.cos(a) * d}px, ${Math.sin(a) * d}px)`;
        };
        trackEye(LE, lPupilRef.current);
        trackEye(RE, rPupilRef.current);
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);

    let blinkTimer: number;
    const scheduleBlink = () => {
      blinkTimer = window.setTimeout(() => {
        const le = svgRef.current?.querySelector<SVGEllipseElement>('[data-eyeball="l"]');
        const re = svgRef.current?.querySelector<SVGEllipseElement>('[data-eyeball="r"]');
        if (le && re) {
          le.style.transition = re.style.transition = 'transform 0.07s';
          le.style.transform = re.style.transform = 'scaleY(0.05)';
          setTimeout(() => {
            if (le && re) { le.style.transform = re.style.transform = 'scaleY(1)'; }
          }, 110);
        }
        scheduleBlink();
      }, 2900 + Math.random() * 4200);
    };
    scheduleBlink();

    return () => { window.removeEventListener('mousemove', onMove); cancelAnimationFrame(raf); clearTimeout(blinkTimer); };
  }, []);

  return (
    <div className={styles.detailMascotWrap}>
      <svg
        ref={svgRef}
        viewBox="0 0 96 112"
        width="96"
        height="112"
        overflow="visible"
        style={{ filter: 'drop-shadow(0 8px 20px rgba(108,63,245,0.22))' }}
      >
        {/* Drop shadow */}
        <ellipse cx="48" cy="108" rx="22" ry="5" fill="rgba(0,0,0,0.1)" />

        {/* Top accessory: sparkles when allSubmitted, clipboard when not */}
        {allSubmitted ? (
          <g>
            <text x="48" y="16" textAnchor="middle" fontSize="18" style={{ userSelect: 'none' }}>🎉</text>
          </g>
        ) : (
          <g>
            {/* Clipboard */}
            <rect x="36" y="4" width="24" height="18" rx="3" fill="#E0D7FF" />
            <rect x="40" y="2" width="16" height="5" rx="2.5" fill="#7C3AED" />
            <rect x="39" y="11" width="14" height="1.5" rx="0.75" fill="#A78BFA" />
            <rect x="39" y="14" width="10" height="1.5" rx="0.75" fill="#A78BFA" />
          </g>
        )}

        {/* Body – rounded rect, rich purple */}
        <rect x="8" y="30" width="80" height="72" rx="20" fill="#7C3AED" />
        <rect x="8" y="30" width="44" height="36" rx="14" fill="rgba(255,255,255,0.07)" />
        <rect x="8" y="30" width="80" height="9" rx="12" fill="rgba(255,255,255,0.1)" />

        {/* Left eye */}
        <ellipse data-eyeball="l" cx="34" cy="62" rx="11" ry="12" fill="white"
          style={{ transformOrigin: '34px 62px' }} />
        <circle ref={lPupilRef} cx="34" cy="62" r="6" fill="#0F0A2A"
          style={{ transformOrigin: '34px 62px' }} />
        <circle cx="37" cy="59" r="2.2" fill="white" opacity="0.6" />

        {/* Right eye */}
        <ellipse data-eyeball="r" cx="62" cy="62" rx="11" ry="12" fill="white"
          style={{ transformOrigin: '62px 62px' }} />
        <circle ref={rPupilRef} cx="62" cy="62" r="6" fill="#0F0A2A"
          style={{ transformOrigin: '62px 62px' }} />
        <circle cx="65" cy="59" r="2.2" fill="white" opacity="0.6" />

        {/* Mouth: big smile if allSubmitted, curious if not */}
        {allSubmitted ? (
          <path d="M32 82 Q48 96 64 82" stroke="rgba(255,255,255,0.95)" strokeWidth="3.2" strokeLinecap="round" fill="none" />
        ) : (
          <path d="M34 84 Q48 90 62 84" stroke="rgba(255,255,255,0.8)" strokeWidth="3" strokeLinecap="round" fill="none" />
        )}

        {/* Cheeks */}
        <ellipse cx="16" cy="74" rx="7" ry="4.5" fill="#C084FC" opacity="0.4" />
        <ellipse cx="80" cy="74" rx="7" ry="4.5" fill="#C084FC" opacity="0.4" />
      </svg>

      {/* State label */}
      <div className={styles.detailMascotLabel}>
        {allSubmitted ? '全员已投！' : '等待大家投票'}
      </div>
    </div>
  );
}

function ScoreBar({ label, value }: { label: string; value: number }) {
  return (
    <div className={styles.scoreRow}>
      <span>{label}</span>
      <div className={styles.scoreTrack}>
        <i style={{ width: `${Math.max(0, Math.min(100, Math.round(value * 100)))}%` }} />
      </div>
      <strong>{formatScore(value)}</strong>
    </div>
  );
}

function RecommendationMapOverlays({
  regions,
  selectedRegionId,
  highlightedRegionId,
  onRegionSelect,
}: {
  regions: RecommendedRegionResponse[];
  selectedRegionId?: string | null;
  highlightedRegionId: string;
  onRegionSelect: (regionId: string) => void;
}) {
  const { AMap: AMapInstance, map } = useMapContext();
  const overlaysRef = useRef<Array<AMap.Marker | AMap.Circle>>([]);

  useEffect(() => {
    if (!AMapInstance || !map) {
      return;
    }

    overlaysRef.current.forEach((overlay) => map.remove(overlay));
    overlaysRef.current = [];

    regions.forEach((region, index) => {
      const position: [number, number] = [region.center.longitude, region.center.latitude];
      const active = region.id === highlightedRegionId || region.id === selectedRegionId;
      const markerContent = document.createElement('button');
      markerContent.type = 'button';
      markerContent.className = `${styles.regionMapMarker} ${active ? styles.regionMapMarkerActive : ''}`;
      markerContent.innerHTML = `<strong>${index + 1}</strong><span>${region.name}</span>`;
      markerContent.addEventListener('click', () => onRegionSelect(region.id));

      const marker = new AMapInstance.Marker({
        position,
        anchor: 'bottom-center',
        content: markerContent,
        zIndex: active ? 120 : 100,
      });
      const circle = new AMapInstance.Circle({
        center: position,
        radius: region.radius_meters,
        strokeColor: active ? '#047857' : '#7C3AED',
        strokeOpacity: active ? 0.85 : 0.45,
        strokeWeight: active ? 3 : 2,
        fillColor: active ? '#10B981' : '#7C3AED',
        fillOpacity: active ? 0.18 : 0.08,
        zIndex: active ? 40 : 30,
      });

      map.add([circle, marker]);
      overlaysRef.current.push(circle, marker);
    });

    if (regions.length) {
      map.setFitView(null, false, [56, 56, 56, 56], 16);
    }

    return () => {
      overlaysRef.current.forEach((overlay) => map.remove(overlay));
      overlaysRef.current = [];
    };
  }, [AMapInstance, highlightedRegionId, map, onRegionSelect, regions, selectedRegionId]);

  return null;
}

function RecommendationRegionMap({
  regions,
  selectedRegionId,
  highlightedRegionId,
  onRegionSelect,
}: {
  regions: RecommendedRegionResponse[];
  selectedRegionId?: string | null;
  highlightedRegionId: string;
  onRegionSelect: (regionId: string) => void;
}) {
  const [configuredSecurityCode, setConfiguredSecurityCode] = useState<string | null>(null);

  useEffect(() => {
    if (!AMAP_SECURITY_CODE) {
      delete window._AMapSecurityConfig;
      setConfiguredSecurityCode(AMAP_SECURITY_CODE);
      return;
    }

    window._AMapSecurityConfig = { securityJsCode: AMAP_SECURITY_CODE };
    setConfiguredSecurityCode(AMAP_SECURITY_CODE);

    return () => {
      delete window._AMapSecurityConfig;
      setConfiguredSecurityCode(null);
    };
  }, []);

  if (!AMAP_KEY) {
    return <div className={styles.mapEmptyState}>请配置高德地图 Key 后启用推荐区域地图。</div>;
  }

  if (configuredSecurityCode !== AMAP_SECURITY_CODE) {
    return null;
  }

  const centerRegion = regions.find((region) => region.id === highlightedRegionId) || regions[0];
  const center: [number, number] = centerRegion
    ? [centerRegion.center.longitude, centerRegion.center.latitude]
    : [113.3245, 23.1291];

  return (
    <div className={styles.recommendationMapShell}>
      <APILoader akey={AMAP_KEY} version="2.0">
        <Map center={center} zoom={12} style={{ height: 460 }}>
          <RecommendationMapOverlays
            regions={regions}
            selectedRegionId={selectedRegionId}
            highlightedRegionId={highlightedRegionId}
            onRegionSelect={onRegionSelect}
          />
        </Map>
      </APILoader>
    </div>
  );
}

function PlanCharCreate() {
  const svgRef = useRef<SVGSVGElement>(null);
  const lPupilRef = useRef<SVGCircleElement>(null);
  const rPupilRef = useRef<SVGCircleElement>(null);
  const mouseRef = useRef({ x: 0, y: 0 });

  useEffect(() => {
    const onMove = (e: MouseEvent) => { mouseRef.current = { x: e.clientX, y: e.clientY }; };
    window.addEventListener('mousemove', onMove);

    let raf: number;
    const VW = 110, VH = 130;
    const LE = { x: 38, y: 70 };
    const RE = { x: 72, y: 70 };

    const tick = () => {
      const svg = svgRef.current;
      if (svg && lPupilRef.current && rPupilRef.current) {
        const rect = svg.getBoundingClientRect();
        const sx = rect.width / VW;
        const sy = rect.height / VH;

        const trackEye = (c: { x: number; y: number }, pupil: SVGCircleElement) => {
          const esx = rect.left + c.x * sx;
          const esy = rect.top + c.y * sy;
          const dx = mouseRef.current.x - esx;
          const dy = mouseRef.current.y - esy;
          const a = Math.atan2(dy, dx);
          const d = Math.min(Math.sqrt(dx * dx + dy * dy) * 0.05, 4);
          pupil.style.transform = `translate(${Math.cos(a) * d}px, ${Math.sin(a) * d}px)`;
        };
        trackEye(LE, lPupilRef.current);
        trackEye(RE, rPupilRef.current);
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);

    let blinkTimer: number;
    const scheduleBlink = () => {
      blinkTimer = window.setTimeout(() => {
        const le = svgRef.current?.querySelector<SVGEllipseElement>('[data-eyeball="l"]');
        const re = svgRef.current?.querySelector<SVGEllipseElement>('[data-eyeball="r"]');
        if (le && re) {
          le.style.transition = re.style.transition = 'transform 0.07s';
          le.style.transform = re.style.transform = 'scaleY(0.05)';
          setTimeout(() => {
            if (le && re) { le.style.transform = re.style.transform = 'scaleY(1)'; }
          }, 100);
        }
        scheduleBlink();
      }, 2600 + Math.random() * 4500);
    };
    scheduleBlink();

    return () => { window.removeEventListener('mousemove', onMove); cancelAnimationFrame(raf); clearTimeout(blinkTimer); };
  }, []);

  return (
    <div className={styles.planCharContainer}>
      <svg ref={svgRef} viewBox="0 0 110 130" width="110" height="130" overflow="visible">
        {/* Drop shadow */}
        <ellipse cx="55" cy="124" rx="28" ry="6" fill="rgba(0,0,0,0.1)" />

        {/* Star crown */}
        <g>
          <polygon points="55,4 57.4,11 65,11 59,15.4 61.4,23 55,18.6 48.6,23 51,15.4 45,11 52.6,11" fill="#FDCB6E" />
          <circle cx="55" cy="13" r="3" fill="rgba(255,255,255,0.4)" />
        </g>

        {/* Body – rounded rect, vivid purple */}
        <rect x="14" y="36" width="82" height="82" rx="22" fill="#7C3AED" />
        <rect x="14" y="36" width="44" height="44" rx="14" fill="rgba(255,255,255,0.07)" />

        {/* Collar / shine strip */}
        <rect x="14" y="36" width="82" height="10" rx="12" fill="rgba(255,255,255,0.12)" />

        {/* Left eyeball */}
        <ellipse data-eyeball="l" cx="38" cy="70" rx="12" ry="13" fill="white" style={{ transformOrigin: '38px 70px' }} />
        <circle ref={lPupilRef} cx="38" cy="70" r="6.5" fill="#0F0A2A" style={{ transformOrigin: '38px 70px' }} />
        <circle cx="41" cy="67" r="2.4" fill="white" opacity="0.55" />

        {/* Right eyeball */}
        <ellipse data-eyeball="r" cx="72" cy="70" rx="12" ry="13" fill="white" style={{ transformOrigin: '72px 70px' }} />
        <circle ref={rPupilRef} cx="72" cy="70" r="6.5" fill="#0F0A2A" style={{ transformOrigin: '72px 70px' }} />
        <circle cx="75" cy="67" r="2.4" fill="white" opacity="0.55" />

        {/* Big happy smile */}
        <path d="M36 92 Q55 108 74 92" stroke="rgba(255,255,255,0.92)" strokeWidth="3.5" strokeLinecap="round" fill="none" />

        {/* Rosy cheeks */}
        <ellipse cx="24" cy="82" rx="8" ry="5" fill="#C084FC" opacity="0.4" />
        <ellipse cx="86" cy="82" rx="8" ry="5" fill="#C084FC" opacity="0.4" />
      </svg>
    </div>
  );
}

function PlanCharJoin() {
  const svgRef = useRef<SVGSVGElement>(null);
  const lPupilRef = useRef<SVGCircleElement>(null);
  const rPupilRef = useRef<SVGCircleElement>(null);
  const antennaRef = useRef<SVGGElement>(null);
  const mouseRef = useRef({ x: 0, y: 0 });

  useEffect(() => {
    const onMove = (e: MouseEvent) => { mouseRef.current = { x: e.clientX, y: e.clientY }; };
    window.addEventListener('mousemove', onMove);

    let raf: number;
    const VW = 110, VH = 130;
    const LE = { x: 38, y: 72 };
    const RE = { x: 72, y: 72 };
    let prevSkew = 0;

    const tick = () => {
      const svg = svgRef.current;
      if (svg && lPupilRef.current && rPupilRef.current) {
        const rect = svg.getBoundingClientRect();
        const sx = rect.width / VW;
        const sy = rect.height / VH;

        const trackEye = (c: { x: number; y: number }, pupil: SVGCircleElement) => {
          const esx = rect.left + c.x * sx;
          const esy = rect.top + c.y * sy;
          const dx = mouseRef.current.x - esx;
          const dy = mouseRef.current.y - esy;
          const a = Math.atan2(dy, dx);
          const d = Math.min(Math.sqrt(dx * dx + dy * dy) * 0.05, 4);
          pupil.style.transform = `translate(${Math.cos(a) * d}px, ${Math.sin(a) * d}px)`;
        };
        trackEye(LE, lPupilRef.current);
        trackEye(RE, rPupilRef.current);

        const cx = rect.left + rect.width / 2;
        const skew = Math.max(-12, Math.min(12, (mouseRef.current.x - cx) / 60));
        if (Math.abs(skew - prevSkew) > 0.3 && antennaRef.current) {
          antennaRef.current.style.transition = 'transform 0.45s cubic-bezier(0.34,1.56,0.64,1)';
          antennaRef.current.style.transform = `rotate(${skew * 1.6}deg)`;
          antennaRef.current.style.transformOrigin = '55px 36px';
          prevSkew = skew;
        }
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);

    let blinkTimer: number;
    const scheduleBlink = () => {
      blinkTimer = window.setTimeout(() => {
        const le = svgRef.current?.querySelector<SVGEllipseElement>('[data-eyeball="l"]');
        const re = svgRef.current?.querySelector<SVGEllipseElement>('[data-eyeball="r"]');
        if (le && re) {
          le.style.transition = re.style.transition = 'transform 0.07s';
          le.style.transform = re.style.transform = 'scaleY(0.05)';
          setTimeout(() => {
            if (le && re) { le.style.transform = re.style.transform = 'scaleY(1)'; }
          }, 100);
        }
        scheduleBlink();
      }, 3200 + Math.random() * 4000);
    };
    scheduleBlink();

    return () => { window.removeEventListener('mousemove', onMove); cancelAnimationFrame(raf); clearTimeout(blinkTimer); };
  }, []);

  return (
    <div className={styles.planCharContainer}>
      <svg ref={svgRef} viewBox="0 0 110 130" width="110" height="130" overflow="visible">
        {/* Drop shadow */}
        <ellipse cx="55" cy="124" rx="28" ry="6" fill="rgba(0,0,0,0.1)" />

        {/* Wobbly antenna with envelope badge */}
        <g ref={antennaRef}>
          <line x1="55" y1="36" x2="55" y2="14" stroke="#0E7490" strokeWidth="3" strokeLinecap="round" />
          {/* Tiny envelope */}
          <rect x="44" y="4" width="22" height="16" rx="3" fill="#FDCB6E" />
          <path d="M44 7 L55 13 L66 7" stroke="#F59E0B" strokeWidth="1.2" fill="none" />
          <rect x="49" y="11" width="8" height="1.5" rx="0.75" fill="#F59E0B" opacity="0.7" />
        </g>

        {/* Body – dome top, flat bottom: teal */}
        <rect x="12" y="60" width="86" height="58" rx="0" fill="#0891B2" />
        <ellipse cx="55" cy="60" rx="43" ry="34" fill="#0891B2" />

        {/* Dome highlight */}
        <ellipse cx="36" cy="44" rx="20" ry="12" fill="rgba(255,255,255,0.12)" />

        {/* Left eyeball */}
        <ellipse data-eyeball="l" cx="38" cy="72" rx="12" ry="13" fill="white" style={{ transformOrigin: '38px 72px' }} />
        <circle ref={lPupilRef} cx="38" cy="72" r="6.5" fill="#0F0A2A" style={{ transformOrigin: '38px 72px' }} />
        <circle cx="41" cy="69" r="2.4" fill="white" opacity="0.55" />

        {/* Right eyeball */}
        <ellipse data-eyeball="r" cx="72" cy="72" rx="12" ry="13" fill="white" style={{ transformOrigin: '72px 72px' }} />
        <circle ref={rPupilRef} cx="72" cy="72" r="6.5" fill="#0F0A2A" style={{ transformOrigin: '72px 72px' }} />
        <circle cx="75" cy="69" r="2.4" fill="white" opacity="0.55" />

        {/* Friendly slight smile */}
        <path d="M37 92 Q55 106 73 92" stroke="rgba(255,255,255,0.9)" strokeWidth="3.5" strokeLinecap="round" fill="none" />

        {/* Rosy cheeks */}
        <ellipse cx="22" cy="84" rx="8" ry="5" fill="#22D3EE" opacity="0.35" />
        <ellipse cx="88" cy="84" rx="8" ry="5" fill="#22D3EE" opacity="0.35" />
      </svg>
    </div>
  );
}

function ShellDecorations({ onLogout, backLabel }: { onLogout?: () => void; backLabel?: string }) {
  return (
    <>
      <div className={styles.glowOrb1} />
      <div className={styles.glowOrb2} />
      <div className={styles.glowOrb3} />
      <div className={styles.clayBlobPurple} />
      <div className={styles.clayBlobTeal} />
      <div className={styles.clayBlobOrange} />
      <div className={styles.embossRing} />
      <div className={styles.geoTriangle1} />
      <div className={styles.geoTriangle2} />
      <div className={styles.floatingBrand}>
        <div className={styles.brandMark}><BrandMark /></div>
        <span className={styles.brandName}>聚行</span>
      </div>
      {onLogout && (
        <button type="button" className={styles.fixedTopAction} onClick={onLogout}>
          <LogoutOutlined />
          {backLabel ?? '退出登录'}
        </button>
      )}
    </>
  );
}

function AuthCheckingView() {
  return (
    <main className={styles.shell}>
      <ShellDecorations />
      <section className={styles.centerCard}>
        <Spin size="large" />
        <Paragraph className={styles.loadingText}>正在确认登录状态...</Paragraph>
      </section>
    </main>
  );
}

function buildShareUrl(plan: PlanResponse) {
  return `${window.location.origin}${plan.invite_url}`;
}

async function copyToClipboard(text: string) {
  try {
    await navigator.clipboard.writeText(text);
    message.success('已复制到剪贴板');
  } catch {
    message.error('复制失败，请手动复制');
  }
}

export function PlanHome() {
  const navigate = useNavigate();
  const [authChecking, setAuthChecking] = useState(true);
  const [authenticated, setAuthenticated] = useState(false);
  const [createLoading, setCreateLoading] = useState(false);
  const [joinLoading, setJoinLoading] = useState(false);
  const [createdPlan, setCreatedPlan] = useState<PlanResponse | null>(null);
  const [mode, setMode] = useState<PlanHomeMode>('entry');
  const [form] = Form.useForm<{ inviteCode: string }>();
  const [createForm] = Form.useForm<{ title: string }>();

  useEffect(() => {
    let active = true;

    async function verifyCurrentSession() {
      if (!hasToken()) {
        setAuthenticated(false);
        setAuthChecking(false);
        return;
      }

      const user = await getCurrentUser();
      if (!active) {
        return;
      }

      setAuthenticated(Boolean(user));
      setAuthChecking(false);
    }

    verifyCurrentSession();

    return () => {
      active = false;
    };
  }, []);

  if (authChecking) {
    return <AuthCheckingView />;
  }

  if (!authenticated) {
    return <Navigate to="/login" replace />;
  }

  const shareUrl = createdPlan ? buildShareUrl(createdPlan) : '';

  async function handleCreatePlan(values: { title: string }) {
    setCreateLoading(true);
    setMode('creating');
    try {
      const plan = await createPlan({ title: values.title.trim() });
      setCreatedPlan(plan);
      setMode('created');
      message.success('出行计划入口已创建');
    } catch (err) {
      if (handleAuthExpired(err, navigate)) {
        return;
      }
      setMode('entry');
      message.error(err instanceof Error ? err.message : '创建出行计划失败');
    } finally {
      setCreateLoading(false);
    }
  }

  async function handleJoinPlan(values: { inviteCode: string }) {
    setJoinLoading(true);
    setMode('joining');
    try {
      const plan = await joinPlanByCode(values.inviteCode);
      message.success('已加入出行计划');
      navigate(`/plans/${plan.id}`);
    } catch (err) {
      if (handleAuthExpired(err, navigate)) {
        return;
      }
      setMode('entry');
      message.error(err instanceof Error ? err.message : '加入出行计划失败');
    } finally {
      setJoinLoading(false);
    }
  }

  function resetEntry() {
    setCreatedPlan(null);
    setMode('entry');
  }

  function handleLogout() {
    clearStoredAccessToken();
    navigate('/login', { replace: true });
  }

  return (
    <main className={styles.shell}>
      <ShellDecorations onLogout={handleLogout} />
      <section className={styles.hero}>
        <div>
          <span className={styles.kicker}>Trip Planner</span>
          <Title className={styles.title}>创建或加入一次出行计划</Title>
          <Paragraph className={styles.subtitle}>
            先建立入口，邀请同伴加入。计划内容稍后完善。
          </Paragraph>
        </div>
      </section>

      <section className={mode === 'entry' ? styles.cardGrid : styles.focusPanel}>
        {mode === 'created' && createdPlan && (
          <article className={styles.resultView}>
            <div className={styles.resultIntro}>
              <div className={styles.cardIcon}>
                <CompassOutlined />
              </div>
              <div>
                <span className={styles.kicker}>Plan Created</span>
                <Title level={2} className={styles.cardTitle}>出行计划入口已创建</Title>
                <Paragraph className={styles.cardText}>
                  {createdPlan.title} 已创建。复制邀请码或邀请链接给同伴，对方登录后即可加入。
                </Paragraph>
              </div>
              <div className={styles.resultActions}>
                <Button type="primary" size="large" className={styles.primaryButton} onClick={() => navigate(`/plans/${createdPlan.id}`)}>
                  进入空计划页
                </Button>
                <Button size="large" onClick={resetEntry}>
                  返回入口
                </Button>
              </div>
            </div>

            <div className={styles.copyGrid}>
              <div className={styles.copyBlock}>
                <span className={styles.resultLabel}>邀请码</span>
                <strong className={styles.inviteCode}>{createdPlan.invite_code}</strong>
                <Button icon={<CopyOutlined />} onClick={() => copyToClipboard(createdPlan.invite_code)}>
                  复制邀请码
                </Button>
              </div>
              <div className={styles.copyBlock}>
                <span className={styles.resultLabel}>邀请链接</span>
                <button className={styles.copyLink} onClick={() => copyToClipboard(shareUrl)}>
                  <span>{shareUrl}</span>
                  <CopyOutlined />
                </button>
                <Button icon={<LinkOutlined />} onClick={() => copyToClipboard(shareUrl)}>
                  快捷复制邀请链接
                </Button>
              </div>
            </div>
          </article>
        )}

        {(mode === 'creating' || mode === 'joining') && (
          <article className={styles.resultView}>
            <Spin size="large" />
            <Title level={3} className={styles.cardTitle}>
              {mode === 'creating' ? '正在创建计划入口' : '正在加入出行计划'}
            </Title>
            <Paragraph className={styles.cardText}>
              {mode === 'creating' ? '系统正在生成邀请码和邀请链接。' : '正在验证邀请码并进入计划。'}
            </Paragraph>
          </article>
        )}

        {mode === 'entry' && (
          <>
            <article className={`${styles.entryCard} ${styles.entryCardCreate}`}>
              <PlanCharCreate />
              <div className={styles.cardBody}>
                <Title level={3} className={styles.cardTitle}>创建出行计划</Title>
                <Paragraph className={styles.cardText}>
                  生成一个空计划入口，并获得可分享的链接和唯一邀请码。
                </Paragraph>
                <Form form={createForm} layout="vertical" onFinish={handleCreatePlan} className={styles.createForm}>
                  <div className={styles.actionPanel}>
                    <Form.Item
                      name="title"
                      label="计划标题"
                      rules={[
                        { required: true, message: '请输入计划标题' },
                        { whitespace: true, message: '计划标题不能为空' },
                        { max: 80, message: '计划标题最多 80 个字符' },
                      ]}
                    >
                      <Input size="large" maxLength={80} showCount placeholder="例如：周末广州行" />
                    </Form.Item>
                    <Button
                      type="primary"
                      size="large"
                      block
                      htmlType="submit"
                      loading={createLoading}
                      icon={<CompassOutlined />}
                      className={styles.primaryButton}
                    >
                      创建计划入口
                    </Button>
                  </div>
                </Form>
              </div>
            </article>

            <article className={`${styles.entryCard} ${styles.entryCardJoin}`}>
              <PlanCharJoin />
              <div className={styles.cardBody}>
                <Title level={3} className={styles.cardTitle}>加入出行计划</Title>
                <Paragraph className={styles.cardText}>
                  输入同伴分享的邀请码，加入后会进入计划占位页面。
                </Paragraph>
                <Form form={form} layout="vertical" onFinish={handleJoinPlan} className={styles.joinForm}>
                  <div className={styles.actionPanel}>
                    <Form.Item
                      name="inviteCode"
                      label="邀请码"
                      rules={[{ required: true, message: '请输入邀请码' }]}
                    >
                      <Input size="large" placeholder="例如 ABCD1234" />
                    </Form.Item>
                    <Button
                      type="primary"
                      size="large"
                      block
                      htmlType="submit"
                      loading={joinLoading}
                      icon={<LoginOutlined />}
                      className={`${styles.primaryButton} ${styles.primaryButtonTeal}`}
                    >
                      加入计划
                    </Button>
                  </div>
                </Form>
              </div>
            </article>
          </>
        )}
      </section>
    </main>
  );
}

export function InviteEntry() {
  const navigate = useNavigate();
  const { inviteCode } = useParams();
  const [error, setError] = useState('');

  useEffect(() => {
    if (!hasToken()) {
      navigate('/login', { replace: true });
      return;
    }

    if (!inviteCode) {
      setError('邀请链接缺少邀请码');
      return;
    }

    let active = true;
    joinPlanByInviteUrl(inviteCode)
      .then((plan) => {
        if (active) {
          message.success('已加入出行计划');
          navigate(`/plans/${plan.id}`, { replace: true });
        }
      })
      .catch((err) => {
        if (active) {
          if (handleAuthExpired(err, navigate)) {
            return;
          }
          setError(err instanceof Error ? err.message : '加入出行计划失败');
        }
      });

    return () => {
      active = false;
    };
  }, [inviteCode, navigate]);

  if (!hasToken()) {
    return <Navigate to="/login" replace />;
  }

  return (
    <main className={styles.shell}>
      <ShellDecorations />
      <section className={styles.centerCard}>
        {error ? (
          <>
            <Title level={3}>无法加入出行计划</Title>
            <Paragraph>{error}</Paragraph>
            <Button type="primary" onClick={() => navigate('/')}>
              返回入口页
            </Button>
          </>
        ) : (
          <>
            <Spin size="large" />
            <Paragraph className={styles.loadingText}>正在加入出行计划...</Paragraph>
          </>
        )}
      </section>
    </main>
  );
}

export function PlanDetail() {
  const navigate = useNavigate();
  const { planId } = useParams();
  const [availabilityForm] = Form.useForm<AvailabilityFormValues>();
  const dateOptions = useMemo(() => buildDateOptions(), []);
  const [plan, setPlan] = useState<PlanResponse | null>(null);
  const [availabilities, setAvailabilities] = useState<AvailabilityResponse[]>([]);
  const [recommendation, setRecommendation] = useState<TimeRecommendationResponse | null>(null);
  const [selectedSlots, setSelectedSlots] = useState<string[]>([]);
  const [currentUserId, setCurrentUserId] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [submittingAvailability, setSubmittingAvailability] = useState(false);
  const [refreshingAvailability, setRefreshingAvailability] = useState(false);
  const [locating, setLocating] = useState(false);
  const [editingTitle, setEditingTitle] = useState(false);
  const [titleDraft, setTitleDraft] = useState('');
  const [updatingTitle, setUpdatingTitle] = useState(false);
  const [activePlanningView, setActivePlanningView] = useState<PlanningView>('calendar');
  const [locationBundle, setLocationBundle] = useState<LocationRecommendationBundleResponse | null>(null);
  const [locationRecommendationLoading, setLocationRecommendationLoading] = useState(false);
  const [votingRegionId, setVotingRegionId] = useState('');
  const [selectingRegionId, setSelectingRegionId] = useState('');
  const [generatingItineraries, setGeneratingItineraries] = useState(false);
  const [finalizingItineraryId, setFinalizingItineraryId] = useState('');
  const [clarifying, setClarifying] = useState(false);
  const [answeringQuestionId, setAnsweringQuestionId] = useState('');
  const [highlightedRegionId, setHighlightedRegionId] = useState('');
  const [agentQuestion, setAgentQuestion] = useState('');
  const [agentResponse, setAgentResponse] = useState<TravelAgentResponse | null>(null);
  const [agentLoading, setAgentLoading] = useState(false);
  const [customItinerary, setCustomItinerary] = useState<CustomItineraryDraftResponse | null>(null);
  const [customItineraryLoading, setCustomItineraryLoading] = useState(false);
  const [customItineraryActionId, setCustomItineraryActionId] = useState('');
  const watchedLocationName = Form.useWatch('locationName', availabilityForm);
  const watchedTransportation = Form.useWatch('transportation', availabilityForm);
  const selectedTransportation = typeof watchedTransportation === 'string'
    ? watchedTransportation as TransportationMode
    : DEFAULT_AVAILABILITY_FORM.transportation;
  const mapLocationName = typeof watchedLocationName === 'string' && watchedLocationName.trim()
    ? watchedLocationName.trim()
    : '';

  useEffect(() => {
    if (!hasToken()) {
      navigate('/login', { replace: true });
      return;
    }

    if (!planId) {
      setError('计划 ID 不存在');
      setLoading(false);
      return;
    }

    let active = true;

    async function loadPlanDetail(targetPlanId: string) {
      setLoading(true);
      setError('');

      try {
        const [planResult, availabilityResult, recommendationResult, userResult] = await Promise.all([
          getPlan(targetPlanId),
          listAvailabilities(targetPlanId),
          getTimeRecommendation(targetPlanId),
          getCurrentUser(),
        ]);

        if (!active) {
          return;
        }

        if (!userResult) {
          navigate('/login', { replace: true });
          return;
        }

        const ownAvailabilities = availabilityResult.filter(
          (availability) => availability.user_id === userResult.id,
        );
        const existingSlotKeys = Array.from(
            new globalThis.Set(
            ownAvailabilities.map((availability) =>
              getSlotKey(availability.available_date, availability.time_period),
            ),
          ),
        );
        const firstAvailability = ownAvailabilities[0];

        setPlan(planResult);
        setAvailabilities(availabilityResult);
        setRecommendation(recommendationResult);
        setCurrentUserId(userResult.id);
        setSelectedSlots(existingSlotKeys);
        availabilityForm.setFieldsValue({
          ...DEFAULT_AVAILABILITY_FORM,
          ...(firstAvailability
            ? {
                locationName: firstAvailability.location_name,
                longitude: firstAvailability.longitude,
                latitude: firstAvailability.latitude,
                transportation: firstAvailability.transportation,
                note: firstAvailability.note || undefined,
              }
            : {}),
        });

        getCustomItinerary(targetPlanId)
          .then((draft) => {
            if (active) {
              setCustomItinerary(draft);
            }
          })
          .catch((err) => {
            if (active && !handleAuthExpired(err, navigate)) {
              setCustomItinerary(null);
              message.warning(err instanceof Error ? err.message : '查询自定义行程草稿失败');
            }
          });
      } catch (err) {
        if (active) {
          if (handleAuthExpired(err, navigate)) {
            return;
          }
          setError(err instanceof Error ? err.message : '获取出行计划失败');
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    loadPlanDetail(planId);

    return () => {
      active = false;
    };
  }, [availabilityForm, dateOptions, navigate, planId]);

  const shareUrl = useMemo(() => (plan ? buildShareUrl(plan) : ''), [plan]);
  const canEditPlanTitle = Boolean(plan && currentUserId === plan.owner_id);
  const selectedSlotSet = useMemo(() => new globalThis.Set(selectedSlots), [selectedSlots]);
  const submittedUserSet = useMemo(
    () => new globalThis.Set(recommendation?.submitted_user_ids || []),
    [recommendation],
  );
  const statsBySlot = useMemo(() => {
    const result = new globalThis.Map<string, number>();
    recommendation?.stats.forEach((item) => {
      result.set(getSlotKey(item.available_date, item.time_period), item.count);
    });
    return result;
  }, [recommendation]);
  const { derivedRecommendedSlots, isFullIntersection } = useMemo(() => {
    if (!recommendation || recommendation.stats.length === 0) {
      return { derivedRecommendedSlots: [], isFullIntersection: false };
    }
    const submittedCount = recommendation.submitted_user_ids.length;
    if (submittedCount === 0) {
      return { derivedRecommendedSlots: [], isFullIntersection: false };
    }
    const fullIntersection = recommendation.stats.filter((s) => s.count === submittedCount);
    if (fullIntersection.length > 0) {
      return { derivedRecommendedSlots: fullIntersection, isFullIntersection: true };
    }
    const maxCount = Math.max(...recommendation.stats.map((s) => s.count));
    const maxSlots = recommendation.stats.filter((s) => s.count === maxCount);
    return { derivedRecommendedSlots: maxSlots, isFullIntersection: false };
  }, [recommendation]);
  const ownAvailabilityLocation = useMemo(() => {
    const ownAvailability = availabilities.find((availability) => availability.user_id === currentUserId);
    return ownAvailability?.location_name || mapLocationName || '未命名地点';
  }, [availabilities, currentUserId, mapLocationName]);
  const locationParticipantSet = useMemo(
    () => new globalThis.Set(locationBundle?.participants.map((participant) => participant.user_id) || []),
    [locationBundle],
  );
  const usersWithSubmittedLocationSet = useMemo(() => {
    const result: globalThis.Set<string> = new globalThis.Set();
    availabilities.forEach((availability) => {
      if (
        availability.location_name.trim() &&
        Number.isFinite(availability.longitude) &&
        Number.isFinite(availability.latitude) &&
        !(availability.longitude === 0 && availability.latitude === 0)
      ) {
        result.add(availability.user_id);
      }
    });
    return result;
  }, [availabilities]);
  const canManageLocationRecommendation = Boolean(
    plan && locationBundle && currentUserId === locationBundle.session.created_by,
  );
  const activeRegionId = highlightedRegionId ||
    locationBundle?.session.selected_region_id ||
    locationBundle?.regions[0]?.id ||
    '';

  function toggleSlot(slotKey: string) {
    setSelectedSlots((current) =>
      current.includes(slotKey)
        ? current.filter((item) => item !== slotKey)
        : [...current, slotKey],
    );
  }

  async function refreshAvailabilityData(targetPlanId = planId): Promise<boolean> {
    if (!targetPlanId) {
      return false;
    }

    setRefreshingAvailability(true);
    try {
      const [availabilityResult, recommendationResult] = await Promise.all([
        listAvailabilities(targetPlanId),
        getTimeRecommendation(targetPlanId),
      ]);
      setAvailabilities(availabilityResult);
      setRecommendation(recommendationResult);
      return true;
    } catch (err) {
      if (handleAuthExpired(err, navigate)) {
        return false;
      }
      message.error(err instanceof Error ? err.message : '刷新投票数据失败');
      return false;
    } finally {
      setRefreshingAvailability(false);
    }
  }

  async function runLocationRecommendationAction(
    action: () => Promise<LocationRecommendationBundleResponse>,
    fallbackMessage: string,
  ) {
    try {
      const bundle = await action();
      setLocationBundle(bundle);
      setHighlightedRegionId((current) =>
        current && bundle.regions.some((region) => region.id === current)
          ? current
          : bundle.session.selected_region_id || bundle.regions[0]?.id || '',
      );
      return true;
    } catch (err) {
      if (handleAuthExpired(err, navigate)) {
        return false;
      }
      message.error(err instanceof Error ? err.message : fallbackMessage);
      return false;
    }
  }

  async function handleCreateOrRestoreLocationRecommendation() {
    if (!planId) {
      return;
    }

    setLocationRecommendationLoading(true);
    const success = await runLocationRecommendationAction(
      () => createOrRestorePlanLocationRecommendation(planId, {
        activity_type: 'dinner',
        target_date: derivedRecommendedSlots[0]?.available_date || undefined,
      }),
      '生成推荐地点失败',
    );
    if (success) {
      message.success('推荐地点已生成');
    }
    setLocationRecommendationLoading(false);
  }

  async function handleRegenerateRegions() {
    if (!locationBundle) {
      return;
    }

    setLocationRecommendationLoading(true);
    const success = await runLocationRecommendationAction(
      () => generateRecommendationRegions(locationBundle.session.id),
      '重新生成推荐区域失败',
    );
    if (success) {
      message.success('推荐区域已刷新');
    }
    setLocationRecommendationLoading(false);
  }

  async function handleVoteRegion(regionId: string, vote: RegionVoteValue) {
    if (!locationBundle) {
      return;
    }

    setVotingRegionId(regionId);
    const success = await runLocationRecommendationAction(
      () => voteRecommendationRegion(locationBundle.session.id, regionId, vote),
      '保存区域投票失败',
    );
    if (success) {
      message.success('区域投票已保存');
    }
    setVotingRegionId('');
  }

  async function handleSelectRegion(regionId: string) {
    if (!locationBundle) {
      return;
    }

    setSelectingRegionId(regionId);
    const success = await runLocationRecommendationAction(
      () => selectRecommendationRegion(locationBundle.session.id, regionId),
      '确认推荐区域失败',
    );
    if (success) {
      message.success('推荐区域已确认');
    }
    setSelectingRegionId('');
  }

  async function handleGenerateItineraries() {
    if (!locationBundle) {
      return;
    }

    setGeneratingItineraries(true);
    const success = await runLocationRecommendationAction(
      () => generateRecommendationItineraries(locationBundle.session.id),
      '生成推荐行程失败',
    );
    if (success) {
      message.success('推荐行程已生成');
    }
    setGeneratingItineraries(false);
  }

  async function handleFinalizeItinerary(itineraryId: string) {
    if (!locationBundle) {
      return;
    }

    setFinalizingItineraryId(itineraryId);
    const success = await runLocationRecommendationAction(
      () => finalizeRecommendationItinerary(locationBundle.session.id, itineraryId),
      '确认最终行程失败',
    );
    if (success) {
      message.success('最终行程已确认');
    }
    setFinalizingItineraryId('');
  }

  async function handleGenerateClarifications(scope: 'region' | 'itinerary', targetId?: string) {
    if (!locationBundle) {
      return;
    }

    setClarifying(true);
    const success = await runLocationRecommendationAction(
      () => generateClarificationQuestions(locationBundle.session.id, scope, targetId),
      '生成澄清问题失败',
    );
    if (success) {
      message.success('已生成偏好问题');
    }
    setClarifying(false);
  }

  async function handleAnswerClarification(questionId: string, answer: string) {
    if (!locationBundle) {
      return;
    }

    setAnsweringQuestionId(questionId);
    const success = await runLocationRecommendationAction(
      () => answerClarificationQuestion(locationBundle.session.id, questionId, answer),
      '保存偏好回答失败',
    );
    if (success) {
      message.success('偏好已保存，推荐排序已更新');
    }
    setAnsweringQuestionId('');
  }

  async function handleAskAgent() {
    if (!planId || !agentQuestion.trim()) {
      message.warning('请输入想咨询的出行需求');
      return;
    }

    setAgentLoading(true);
    try {
      const response = await askTravelAgent(planId, agentQuestion.trim());
      setAgentResponse(response);
      if (response.status === 'blocked') {
        message.warning(response.reply);
      } else if (response.status === 'needs_clarification') {
        message.info('需要再补充一个关键偏好');
      } else if (response.fallback_used) {
        message.warning('已使用规则兜底推荐');
      } else {
        message.success('AI 出行助手已生成推荐');
      }
    } catch (err) {
      if (handleAuthExpired(err, navigate)) {
        return;
      }
      message.error(err instanceof Error ? err.message : 'AI 出行助手请求失败');
    } finally {
      setAgentLoading(false);
    }
  }

  async function runCustomItineraryAction(
    action: () => Promise<CustomItineraryDraftResponse>,
    fallbackMessage: string,
  ) {
    if (!planId) {
      return false;
    }
    setCustomItineraryLoading(true);
    try {
      const draft = await action();
      setCustomItinerary(draft);
      return true;
    } catch (err) {
      if (handleAuthExpired(err, navigate)) {
        return false;
      }
      message.error(err instanceof Error ? err.message : fallbackMessage);
      return false;
    } finally {
      setCustomItineraryLoading(false);
      setCustomItineraryActionId('');
    }
  }

  async function handleAddAgentRecommendationToDraft(item: TravelAgentResponse['recommendations'][number]) {
    if (!planId) {
      return;
    }
    setCustomItineraryActionId(item.poi.id);
    const success = await runCustomItineraryAction(
      () => addCustomItineraryStop(planId, item, agentQuestion.trim()),
      '加入自定义行程失败',
    );
    if (success) {
      message.success('已加入自定义行程');
    }
  }

  async function handleRemoveCustomStop(stopId: string) {
    if (!planId) {
      return;
    }
    setCustomItineraryActionId(stopId);
    const success = await runCustomItineraryAction(
      () => removeCustomItineraryStop(planId, stopId),
      '删除行程站点失败',
    );
    if (success) {
      message.success('已删除站点');
    }
  }

  async function handleMoveCustomStop(stopId: string, direction: -1 | 1) {
    if (!planId || !customItinerary) {
      return;
    }
    const index = customItinerary.stops.findIndex((stop) => stop.id === stopId);
    const targetIndex = index + direction;
    if (index < 0 || targetIndex < 0 || targetIndex >= customItinerary.stops.length) {
      return;
    }
    const nextIds = customItinerary.stops.map((stop) => stop.id);
    [nextIds[index], nextIds[targetIndex]] = [nextIds[targetIndex], nextIds[index]];
    setCustomItineraryActionId(stopId);
    await runCustomItineraryAction(
      () => reorderCustomItinerary(planId, nextIds),
      '调整行程顺序失败',
    );
  }

  async function handleOptimizeCustomItinerary() {
    if (!planId) {
      return;
    }
    setCustomItineraryActionId('optimize');
    const success = await runCustomItineraryAction(
      () => optimizeCustomItinerary(planId),
      '优化行程顺序失败',
    );
    if (success) {
      message.success('已按距离优化顺序');
    }
  }

  async function handleFinalizeCustomItinerary() {
    if (!planId) {
      return;
    }
    setCustomItineraryActionId('finalize');
    const success = await runCustomItineraryAction(
      () => finalizeCustomItinerary(planId),
      '确认自定义行程失败',
    );
    if (success) {
      message.success('自定义行程已确认');
    }
  }

  function updateAvailabilityLocation(longitude: number, latitude: number, locationName = '') {
    availabilityForm.setFieldsValue({ longitude, latitude, locationName });
  }

  function handleUseCurrentLocation() {
    if (!navigator.geolocation) {
      message.error('当前浏览器不支持定位');
      return;
    }

    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (position) => {
        updateAvailabilityLocation(
          Number(position.coords.longitude.toFixed(6)),
          Number(position.coords.latitude.toFixed(6)),
          '当前位置',
        );
        setLocating(false);
        message.success('已填入当前位置');
      },
      (error) => {
        setLocating(false);
        if (error.code === error.PERMISSION_DENIED) {
          message.error('请允许浏览器位置权限后重试');
          return;
        }
        message.error('获取位置失败，请手动输入经纬度');
      },
      {
        enableHighAccuracy: true,
        timeout: 10000,
        maximumAge: 60000,
      },
    );
  }

  function startEditingTitle() {
    if (!plan) {
      return;
    }
    setTitleDraft(plan.title);
    setEditingTitle(true);
  }

  function cancelEditingTitle() {
    setEditingTitle(false);
    setTitleDraft('');
  }

  async function handleUpdatePlanTitle() {
    if (!plan) {
      return;
    }

    const nextTitle = titleDraft.trim();
    if (!nextTitle) {
      message.error('计划标题不能为空');
      return;
    }
    if (nextTitle.length > 80) {
      message.error('计划标题最多 80 个字符');
      return;
    }

    setUpdatingTitle(true);
    try {
      const updatedPlan = await updatePlan(plan.id, { title: nextTitle });
      setPlan(updatedPlan);
      setEditingTitle(false);
      setTitleDraft('');
      message.success('计划标题已更新');
    } catch (err) {
      if (handleAuthExpired(err, navigate)) {
        return;
      }
      message.error(err instanceof Error ? err.message : '更新计划标题失败');
    } finally {
      setUpdatingTitle(false);
    }
  }

  async function handleSubmitAvailability(values: AvailabilityFormValues) {
    if (!planId || !currentUserId) {
      message.error('登录状态已失效，请重新登录');
      return;
    }

    setSubmittingAvailability(true);
    try {
      const ownAvailabilities = availabilities.filter(
        (availability) => availability.user_id === currentUserId,
      );

      await Promise.all(
        ownAvailabilities.map((availability) => deleteAvailability(planId, availability.id)),
      );
      await Promise.all(
        selectedSlots.map((slotKey) => {
          const { availableDate, timePeriod } = parseSlotKey(slotKey);
          return createAvailability(planId, {
            available_date: availableDate,
            time_period: timePeriod,
            location_name: values.locationName.trim(),
            longitude: values.longitude,
            latitude: values.latitude,
            transportation: values.transportation,
            note: values.note?.trim() || null,
          });
        }),
      );

      const refreshed = await refreshAvailabilityData(planId);
      if (!refreshed) {
        return;
      }
      message.success(selectedSlots.length > 0 ? '可用时段已提交' : '已清空可用时段');
    } catch (err) {
      if (handleAuthExpired(err, navigate)) {
        return;
      }
      message.error(err instanceof Error ? err.message : '提交可用时段失败');
    } finally {
      setSubmittingAvailability(false);
    }
  }

  function renderRegionCard(region: RecommendedRegionResponse) {
    const ownVote = region.votes.find((vote) => vote.user_id === currentUserId)?.vote || 'neutral';
    const selected = locationBundle?.session.selected_region_id === region.id;
    const finalized = locationBundle?.session.status === 'finalized';
    const canVote = locationBundle?.session.status === 'region_voting' || locationBundle?.session.status === 'clarifying';

    return (
      <div
        key={region.id}
        className={[
          styles.regionCard,
          selected ? styles.regionCardSelected : '',
          region.id === activeRegionId ? styles.regionCardActive : '',
        ].filter(Boolean).join(' ')}
        onClick={() => setHighlightedRegionId(region.id)}
      >
        <div className={styles.regionHeader}>
          <div>
            <strong>{region.name}</strong>
            <span>{getRegionSourceLabel(region.source)} · 半径 {region.radius_meters}m · {getWeatherSummary(region.weather)}</span>
          </div>
          <em>{formatScore(region.scores.total_score)}</em>
        </div>

        <div className={styles.coordinateText}>
          {region.center.longitude.toFixed(4)}, {region.center.latitude.toFixed(4)}
        </div>

        <div className={styles.scoreGrid}>
          <ScoreBar label="通勤" value={region.scores.travel_cost_score} />
          <ScoreBar label="公平" value={region.scores.fairness_score} />
          <ScoreBar label="交通" value={region.scores.transport_fit_score} />
          <ScoreBar label="天气" value={region.scores.weather_fit_score} />
          <ScoreBar label="POI" value={region.scores.poi_density_score} />
        </div>

        {region.representative_pois?.length ? (
          <div className={styles.poiPreview}>
            {region.representative_pois.slice(0, 4).map((poi) => (
              <span key={poi.id}>
                {poi.name}
                {poi.distance_meters ? ` · ${formatMeters(poi.distance_meters)}` : ''}
              </span>
            ))}
          </div>
        ) : null}

        {Object.keys(region.poi_category_summary || {}).length ? (
          <div className={styles.categorySummary}>
            {Object.entries(region.poi_category_summary).map(([category, count]) => (
              <span key={category}>{category} {count}</span>
            ))}
          </div>
        ) : null}

        <div className={styles.reasonList}>
          {region.reasons.map((reason) => <span key={reason}>{reason}</span>)}
        </div>

        <div className={styles.regionFooter}>
          <div className={styles.voteSummary}>
            <span>支持 {region.votes.filter((vote) => vote.vote === 'up').length}</span>
            <span>中立 {region.votes.filter((vote) => vote.vote === 'neutral').length}</span>
            <span>不支持 {region.votes.filter((vote) => vote.vote === 'down').length}</span>
          </div>
          <div className={styles.regionActions}>
            {(['up', 'neutral', 'down'] as RegionVoteValue[]).map((vote) => (
              <Button
                key={vote}
                size="small"
                disabled={!canVote || finalized}
                loading={votingRegionId === region.id}
                type={ownVote === vote ? 'primary' : 'default'}
                onClick={() => handleVoteRegion(region.id, vote)}
              >
                {vote === 'up' ? '支持' : vote === 'down' ? '不支持' : '中立'}
              </Button>
            ))}
            {canManageLocationRecommendation && !finalized ? (
              <Button
                size="small"
                type="primary"
                loading={selectingRegionId === region.id}
                disabled={selected}
                onClick={() => handleSelectRegion(region.id)}
              >
                {selected ? '已确认' : '确认区域'}
              </Button>
            ) : null}
          </div>
        </div>
      </div>
    );
  }

  function renderItineraryCard(itinerary: RecommendedItineraryResponse) {
    const selected = locationBundle?.session.selected_itinerary_id === itinerary.id;
    const finalized = locationBundle?.session.status === 'finalized';

    return (
      <div key={itinerary.id} className={[styles.itineraryCard, selected ? styles.itineraryCardSelected : ''].filter(Boolean).join(' ')}>
        <div className={styles.itineraryHeader}>
          <div>
            <strong>{itinerary.title}</strong>
            <span>{itinerary.summary}</span>
            <span>
              {itinerary.route_type} · 总时长 {itinerary.total_duration_minutes || 0} 分钟 · 移动约 {formatMeters(itinerary.estimated_walking_meters)}
              {itinerary.preference_summary ? ` · 偏好：${itinerary.preference_summary}` : ''}
            </span>
          </div>
          <em>{formatScore(itinerary.scores.total_score)}</em>
        </div>
        <div className={styles.stopList}>
          {itinerary.poi_sequence.map((stop) => (
            <div key={stop.id} className={styles.stopItem}>
              <i>{stop.sequence_index}</i>
              <div>
                <strong>{stop.name}</strong>
                <span>
                  {stop.category} · {stop.duration_minutes || 0} 分钟 · {stop.indoor ? '室内' : '室外'}
                  {stop.distance_from_previous_meters ? ` · 上站后移动 ${formatMeters(stop.distance_from_previous_meters)}` : ''}
                </span>
                {stop.address ? <small>{stop.address}</small> : null}
                {stop.external_links?.length ? (
                  <div className={styles.stopLinkRow}>
                    {stop.external_links.map((link) => (
                      <a key={`${stop.id}-${link.label}`} href={link.url} target="_blank" rel="noreferrer">
                        {link.label}
                      </a>
                    ))}
                  </div>
                ) : null}
              </div>
            </div>
          ))}
        </div>
        <div className={styles.reasonList}>
          {itinerary.reasons.map((reason) => <span key={reason}>{reason}</span>)}
        </div>
        {canManageLocationRecommendation ? (
          <div className={styles.itineraryActions}>
            <Button
              type="primary"
              disabled={finalized || selected}
              loading={finalizingItineraryId === itinerary.id}
              onClick={() => handleFinalizeItinerary(itinerary.id)}
            >
              {selected ? '已确认最终行程' : '确认最终行程'}
            </Button>
          </div>
        ) : null}
      </div>
    );
  }

  function renderClarificationQuestions(questions: ClarificationQuestionResponse[]) {
    if (!questions.length) {
      return null;
    }

    return (
      <div className={styles.clarificationBox}>
        <div className={styles.subBlockTitle}>偏好补充</div>
        {questions.map((question) => {
          const ownAnswer = question.answers.find((answer) => answer.user_id === currentUserId)?.answer;
          return (
            <div key={question.id} className={styles.questionItem}>
              <strong>{question.question}</strong>
              <div className={styles.questionOptions}>
                {question.options.map((option) => (
                  <Button
                    key={option}
                    size="small"
                    type={ownAnswer === option ? 'primary' : 'default'}
                    loading={answeringQuestionId === question.id}
                    onClick={() => handleAnswerClarification(question.id, option)}
                  >
                    {option}
                  </Button>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    );
  }

  function renderAgentPanel(selectedRegion?: RecommendedRegionResponse | null) {
    const agentEnabled = Boolean(selectedRegion && locationBundle?.session.selected_region_id);
    const preferenceItems = agentResponse
      ? [
          agentResponse.preferences.specific_place_or_brand ? `品牌/地点：${agentResponse.preferences.specific_place_or_brand}` : '',
          agentResponse.preferences.poi_category ? `类别：${agentResponse.preferences.poi_category}` : '',
          ...(agentResponse.preferences.keywords || []),
          ...(agentResponse.preferences.search_keywords || []).map((keyword) => `搜索：${keyword}`),
        ].filter(Boolean)
      : [];
    const preferenceText = preferenceItems.length
      ? preferenceItems.join(' / ')
      : '等待输入';
    const routeText = agentResponse?.tool_route
      ? {
          brand_search: '品牌搜索',
          category_search: '类别搜索',
          context_search: '上下文搜索',
          fallback_search: '兜底搜索',
        }[agentResponse.tool_route]
      : '';

    return (
      <div className={styles.agentPanel}>
        <div className={styles.agentHeader}>
          <div>
            <div className={styles.blockTitle}>
              <RobotOutlined />
              <span>AI 出行助手</span>
            </div>
            <p>基于已确认区域、成员出发地、高德 POI 与规则评分生成可解释推荐。</p>
          </div>
          <span className={styles.statusPill}>
            {agentEnabled ? `区域：${selectedRegion?.name}` : '等待确认区域'}
          </span>
        </div>

        {!agentEnabled ? (
          <div className={styles.recommendationWarning}>请先确认一个推荐区域，再使用 AI 出行助手。</div>
        ) : null}

        <div className={styles.agentAskRow}>
          <Input.TextArea
            value={agentQuestion}
            onChange={(event) => setAgentQuestion(event.target.value)}
            maxLength={500}
            autoSize={{ minRows: 2, maxRows: 4 }}
            disabled={!agentEnabled || agentLoading}
            placeholder="例如：附近有哪些适合两个大学生去的粤菜？预算不要太高，地铁方便一点。"
            onPressEnter={(event) => {
              if (!event.shiftKey) {
                event.preventDefault();
                handleAskAgent();
              }
            }}
          />
          <Button
            type="primary"
            icon={<SearchOutlined />}
            loading={agentLoading}
            disabled={!agentEnabled || !agentQuestion.trim()}
            onClick={handleAskAgent}
          >
            生成推荐
          </Button>
        </div>

        {agentResponse ? (
          <div className={styles.agentResult}>
            <div className={styles.agentReply}>
              <strong>{agentResponse.status === 'needs_clarification' ? '需要补充' : 'Agent 回复'}</strong>
              <span>{agentResponse.reply}</span>
              {agentResponse.clarification_question ? <em>{agentResponse.clarification_question}</em> : null}
              <small>识别偏好：{preferenceText}</small>
              {routeText ? <small>工具路由：{routeText}</small> : null}
            </div>

            {agentResponse.recommendations.length ? (
              <div className={styles.agentRecommendationGrid}>
                {agentResponse.recommendations.map((item) => (
                  <div key={item.poi.id} className={styles.agentRecommendationCard}>
                    <div className={styles.itineraryHeader}>
                      <div>
                        <strong>{item.poi.name}</strong>
                        <span>{item.poi.address || '暂无详细地址'} · {item.poi.category || item.poi.source}</span>
                      </div>
                      <em>{formatScore(item.score)}</em>
                    </div>
                    <div className={styles.reasonList}>
                      {item.reasons.map((reason) => <span key={reason}>{reason}</span>)}
                    </div>
                    <div className={styles.agentLinkRow}>
                      {item.external_links.map((link) => (
                        <a key={`${item.poi.id}-${link.label}`} href={link.url} target="_blank" rel="noreferrer">
                          {link.label}
                        </a>
                      ))}
                      <Button
                        size="small"
                        type="primary"
                        loading={customItineraryActionId === item.poi.id}
                        disabled={customItinerary?.status === 'finalized'}
                        onClick={() => handleAddAgentRecommendationToDraft(item)}
                      >
                        加入行程
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            ) : null}

            {agentResponse.trace.length ? (
              <div className={styles.agentTrace}>
                <div className={styles.subBlockTitle}>执行步骤 trace</div>
                {agentResponse.trace.map((step, index) => (
                  <div key={`${step.step}-${index}`} className={styles.agentTraceItem}>
                    <i>{index + 1}</i>
                    <div>
                      <strong>{step.step}</strong>
                      <span>{step.tool ? `${step.tool} · ${step.detail}` : step.detail}</span>
                    </div>
                    <em>{step.status === 'fallback' ? '兜底' : step.status === 'warning' ? '提示' : '完成'}</em>
                  </div>
                ))}
              </div>
            ) : null}
          </div>
        ) : null}

        <div className={styles.customItineraryPanel}>
          <div className={styles.customItineraryHeader}>
            <div>
              <div className={styles.blockTitle}>
                <CompassOutlined />
                <span>我的自定义行程</span>
              </div>
              <p>把多轮 Agent 推荐加入这里，再调整顺序形成最终路线。</p>
            </div>
            <span className={styles.statusPill}>{customItinerary?.status === 'finalized' ? '已确认' : '草稿'}</span>
          </div>

          {customItinerary?.stops.length ? (
            <>
              <div className={styles.customItinerarySummary}>
                <strong>{customItinerary.summary}</strong>
                <span>
                  总时长 {customItinerary.total_duration_minutes} 分钟 · 移动约 {formatMeters(customItinerary.estimated_walking_meters)}
                </span>
              </div>
              <div className={styles.customStopList}>
                {customItinerary.stops.map((stop, index) => (
                  <div key={stop.id} className={styles.customStopItem}>
                    <i>{stop.sequence_index}</i>
                    <div>
                      <strong>{stop.poi.name}</strong>
                      <span>
                        {stop.poi.category || stop.poi.source} · 停留 {stop.duration_minutes} 分钟
                        {stop.distance_from_previous_meters ? ` · 上站后移动 ${formatMeters(stop.distance_from_previous_meters)}` : ''}
                      </span>
                      {stop.poi.address ? <small>{stop.poi.address}</small> : null}
                      <div className={styles.agentLinkRow}>
                        {stop.external_links.map((link) => (
                          <a key={`${stop.id}-${link.label}`} href={link.url} target="_blank" rel="noreferrer">
                            {link.label}
                          </a>
                        ))}
                      </div>
                    </div>
                    <div className={styles.customStopActions}>
                      <Button
                        size="small"
                        disabled={index === 0 || customItinerary.status === 'finalized'}
                        loading={customItineraryActionId === stop.id && customItineraryLoading}
                        onClick={() => handleMoveCustomStop(stop.id, -1)}
                      >
                        上移
                      </Button>
                      <Button
                        size="small"
                        disabled={index === customItinerary.stops.length - 1 || customItinerary.status === 'finalized'}
                        loading={customItineraryActionId === stop.id && customItineraryLoading}
                        onClick={() => handleMoveCustomStop(stop.id, 1)}
                      >
                        下移
                      </Button>
                      <Button
                        size="small"
                        danger
                        disabled={customItinerary.status === 'finalized'}
                        loading={customItineraryActionId === stop.id && customItineraryLoading}
                        onClick={() => handleRemoveCustomStop(stop.id)}
                      >
                        删除
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
              <div className={styles.customItineraryActions}>
                <Button
                  disabled={customItinerary.status === 'finalized' || customItinerary.stops.length < 2}
                  loading={customItineraryActionId === 'optimize'}
                  onClick={handleOptimizeCustomItinerary}
                >
                  按距离优化顺序
                </Button>
                <Button
                  type="primary"
                  disabled={customItinerary.status === 'finalized'}
                  loading={customItineraryActionId === 'finalize'}
                  onClick={handleFinalizeCustomItinerary}
                >
                  确认自定义行程
                </Button>
              </div>
            </>
          ) : (
            <div className={styles.emptyState}>先向 Agent 提问，再把候选地点加入自定义行程。</div>
          )}
        </div>
      </div>
    );
  }

  function renderLocationRecommendationPanel() {
    const hasSubmittedLocations = usersWithSubmittedLocationSet.size > 0;
    const selectedRegion = locationBundle?.selected_region || locationBundle?.regions.find(
      (region) => region.id === locationBundle.session.selected_region_id,
    );
    const canGenerateItineraries = Boolean(
      locationBundle &&
      selectedRegion &&
      ['region_selected', 'clarifying'].includes(locationBundle.session.status),
    );

    return (
      <section className={styles.locationRecommendationPanel}>
        <div className={styles.recommendationPanelHeader}>
          <div>
            <div className={styles.blockTitle}>
              <CompassOutlined />
              <span>推荐地点</span>
            </div>
            <p>根据成员出发地和交通方式生成广州聚会区域，LLM 只用于可选偏好追问。</p>
          </div>
          <div className={styles.recommendationHeaderActions}>
            {locationBundle ? <span className={styles.statusPill}>{getRecommendationStatusLabel(locationBundle.session.status)}</span> : null}
            <Button
              icon={<ThunderboltOutlined />}
              type="primary"
              loading={locationRecommendationLoading}
              disabled={!hasSubmittedLocations}
              onClick={locationBundle ? handleRegenerateRegions : handleCreateOrRestoreLocationRecommendation}
            >
              {locationBundle ? '重新生成区域' : '生成推荐地点'}
            </Button>
          </div>
        </div>

        <div className={styles.locationMemberGrid}>
          {plan?.member_ids.map((memberId, index) => {
            const submitted = usersWithSubmittedLocationSet.has(memberId) || locationParticipantSet.has(memberId);
            const participant = locationBundle?.participants.find((item) => item.user_id === memberId);
            return (
              <div key={memberId} className={styles.locationMemberItem}>
                <strong>{getMemberLabel(plan, memberId, index)}</strong>
                <span className={submitted ? styles.doneText : styles.pendingText}>
                  {submitted ? participant?.location_name || '已提交地点' : '未提交地点'}
                </span>
                {participant ? <em>{getRecommendationTransportationLabel(participant.transportation)}</em> : null}
              </div>
            );
          })}
        </div>

        {!hasSubmittedLocations ? (
          <div className={styles.recommendationWarning}>至少需要一位成员先在“我的可用时间”里提交出发地点和交通方式。</div>
        ) : null}

        {locationBundle ? (
          <>
            <div className={styles.regionMapLayout}>
              <div className={styles.regionMapPanel}>
                {locationBundle.regions.length ? (
                  <RecommendationRegionMap
                    regions={locationBundle.regions}
                    selectedRegionId={locationBundle.session.selected_region_id}
                    highlightedRegionId={activeRegionId}
                    onRegionSelect={setHighlightedRegionId}
                  />
                ) : (
                  <div className={styles.emptyState}>暂无推荐区域</div>
                )}
              </div>
              <aside className={styles.regionScoreSidebar}>
                <div className={styles.subBlockTitle}>区域评分</div>
                <div className={styles.regionGrid}>
                  {locationBundle.regions.length ? locationBundle.regions.map(renderRegionCard) : (
                    <div className={styles.emptyState}>暂无推荐区域</div>
                  )}
                </div>
              </aside>
            </div>

            <div className={styles.recommendationFlowRow}>
              <Button
                loading={clarifying}
                disabled={!locationBundle.regions.length}
                onClick={() => handleGenerateClarifications('region', selectedRegion?.id)}
              >
                补充区域偏好
              </Button>
              {canGenerateItineraries ? (
                <Button type="primary" loading={generatingItineraries} onClick={handleGenerateItineraries}>
                  生成推荐行程
                </Button>
              ) : null}
              {locationBundle.session.status === 'needs_owner_confirmation' && !canManageLocationRecommendation ? (
                <span>等待创建者确认推荐区域</span>
              ) : null}
              {locationBundle.session.status === 'finalized' ? <span>最终方案已确认</span> : null}
            </div>

            {renderClarificationQuestions(locationBundle.clarification_questions)}

            {selectedRegion ? (
              <div className={styles.selectedRegionBox}>
                <strong>已选区域：{selectedRegion.name}</strong>
                <span>{selectedRegion.reasons.join(' · ')}</span>
              </div>
            ) : null}

            {renderAgentPanel(selectedRegion)}

            {locationBundle.itineraries.length ? (
              <div className={styles.itinerarySection}>
                <div className={styles.subBlockTitle}>推荐行程</div>
                <div className={styles.itineraryGrid}>
                  {locationBundle.itineraries.map(renderItineraryCard)}
                </div>
                <Button
                  loading={clarifying}
                  onClick={() => handleGenerateClarifications('itinerary', locationBundle.selected_itinerary?.id)}
                >
                  补充行程偏好
                </Button>
              </div>
            ) : null}
          </>
        ) : (
          <div className={styles.locationEmptyState}>
            提交地点后点击生成，即可看到按通勤公平性排序的推荐区域。
          </div>
        )}
      </section>
    );
  }

  if (!hasToken()) {
    return <Navigate to="/login" replace />;
  }

  function handleDetailLogout() {
    clearStoredAccessToken();
    navigate('/login', { replace: true });
  }

  const allSubmitted = Boolean(
    recommendation &&
    recommendation.total_members > 0 &&
    recommendation.submitted_user_ids.length >= recommendation.total_members
  );

  return (
    <main className={styles.shell}>
      <ShellDecorations onLogout={handleDetailLogout} backLabel="退出登录" />
      {plan && <PlanDetailMascot allSubmitted={allSubmitted} />}
      <section className={!loading && plan ? styles.detailSurface : styles.centerCard}>
        {loading && (
          <>
            <Spin size="large" />
            <Paragraph className={styles.loadingText}>正在加载出行计划...</Paragraph>
          </>
        )}

        {!loading && error && (
          <>
            <Title level={3}>无法打开出行计划</Title>
            <Paragraph>{error}</Paragraph>
            <Button type="primary" onClick={() => navigate('/')}>
              返回入口页
            </Button>
          </>
        )}

        {!loading && plan && (
          <article className={styles.detailView}>
            <header className={styles.detailHeader}>
              <div>
                <span className={styles.kicker}>Plan Detail</span>
                {editingTitle ? (
                  <div className={styles.titleEditRow}>
                    <Input
                      value={titleDraft}
                      onChange={(event) => setTitleDraft(event.target.value)}
                      onPressEnter={handleUpdatePlanTitle}
                      maxLength={80}
                      showCount
                      className={styles.titleEditInput}
                    />
                    <Button type="primary" icon={<SaveOutlined />} loading={updatingTitle} onClick={handleUpdatePlanTitle}>
                      保存
                    </Button>
                    <Button icon={<CloseOutlined />} onClick={cancelEditingTitle} disabled={updatingTitle}>
                      取消
                    </Button>
                  </div>
                ) : (
                  <div className={styles.titleDisplayRow}>
                    <Title level={2} className={styles.detailTitle}>{plan.title}</Title>
                    {canEditPlanTitle ? (
                      <Button icon={<EditOutlined />} onClick={startEditingTitle}>
                        修改名称
                      </Button>
                    ) : null}
                  </div>
                )}
                <div className={styles.planMeta}>
                  <span>邀请码：{plan.invite_code}</span>
                  <span>成员数：{plan.member_ids.length}</span>
                  <span>
                    已提交：
                    {recommendation
                      ? `${recommendation.submitted_user_ids.length}/${recommendation.total_members}`
                      : '0/0'}
                  </span>
                </div>
              </div>
              <div className={styles.detailActions}>
                <Button icon={<CopyOutlined />} onClick={() => copyToClipboard(shareUrl)}>
                  复制邀请链接
                </Button>
                <Button icon={<ReloadOutlined />} loading={refreshingAvailability} onClick={() => refreshAvailabilityData()}>
                  刷新
                </Button>
                <Button onClick={() => navigate('/')}>
                  返回入口
                </Button>
              </div>
            </header>

            <section className={styles.detailGrid}>
              <aside className={styles.summaryPanel}>
                <div className={styles.summaryBlock}>
                  <div className={styles.blockTitle}>
                    <TeamOutlined />
                    <span>成员状态</span>
                  </div>
                  <div className={styles.memberList}>
                    {plan.member_ids.map((memberId, index) => {
                      const submitted = submittedUserSet.has(memberId);
                      return (
                        <div key={memberId} className={styles.memberRow}>
                          <span>{getMemberLabel(plan, memberId, index)}</span>
                          <strong className={submitted ? styles.doneText : styles.pendingText}>
                            {submitted ? '已投' : '未投'}
                          </strong>
                        </div>
                      );
                    })}
                  </div>
                </div>

                <div className={styles.summaryBlock}>
                  <div className={styles.blockTitle}>
                    <CalendarOutlined />
                    <span>推荐时间</span>
                  </div>
                  {derivedRecommendedSlots.length > 0 ? (
                    <>
                      {!isFullIntersection && (
                        <div className={styles.recommendationNote}>
                          暂无全员共同时段，以下为最多人可参与的时段
                        </div>
                      )}
                      <div className={styles.recommendationList}>
                        {derivedRecommendedSlots.map((slot) => (
                          <div
                            key={getSlotKey(slot.available_date, slot.time_period)}
                            className={[
                              styles.recommendationItem,
                              isFullIntersection ? styles.recommendationFull : styles.recommendationPartial,
                            ].join(' ')}
                          >
                            <CheckCircleOutlined />
                            <div>
                              <strong>{slot.available_date} · {getPeriodLabel(slot.time_period)}</strong>
                              <span>
                                {slot.count} 人可用 ·{' '}
                                {isFullIntersection
                                  ? <em className={styles.badgeFull}>全员可用</em>
                                  : <em className={styles.badgePartial}>部分成员</em>}
                              </span>
                            </div>
                          </div>
                        ))}
                      </div>
                    </>
                  ) : (
                    <div className={styles.emptyState}>暂无可推荐时段</div>
                  )}
                </div>
              </aside>

              <section className={styles.votePanel}>
                <div className={styles.blockTitle}>
                  <CalendarOutlined />
                  <span>我的可用时间</span>
                </div>
                <div className={styles.planningTabs}>
                  <button type="button" className={activePlanningView === 'calendar' ? styles.planningTabActive : ''} onClick={() => setActivePlanningView('calendar')}>日历</button>
                  <button type="button" className={activePlanningView === 'map' ? styles.planningTabActive : ''} onClick={() => setActivePlanningView('map')}>地图</button>
                  <button type="button" className={activePlanningView === 'transportation' ? styles.planningTabActive : ''} onClick={() => setActivePlanningView('transportation')}>交通</button>
                </div>

                <Form
                  form={availabilityForm}
                  layout="vertical"
                  initialValues={DEFAULT_AVAILABILITY_FORM}
                  className={styles.availabilityForm}
                  onFinish={handleSubmitAvailability}
                >
                  {activePlanningView === 'calendar' ? (
                    <div className={styles.timeGrid}>
                      {dateOptions.map((dateItem) => (
                        <div key={dateItem.value} className={styles.dayColumn}>
                          <div className={styles.dayHeader}>
                            <strong>{dateItem.dayLabel}</strong>
                            <span>{dateItem.weekday}</span>
                          </div>
                          {TIME_PERIOD_OPTIONS.map((period) => {
                            const key = getSlotKey(dateItem.value, period.value);
                            const selected = selectedSlotSet.has(key);
                            const count = statsBySlot.get(key) || 0;

                            return (
                              <button
                                key={key}
                                type="button"
                                className={[
                                  styles.timeSlot,
                                  selected ? styles.timeSlotSelected : '',
                                ].filter(Boolean).join(' ')}
                                onClick={() => toggleSlot(key)}
                              >
                                <span>{period.label}</span>
                                <small>{period.hours}</small>
                                <em>{count} 人</em>
                              </button>
                            );
                          })}
                        </div>
                      ))}
                    </div>
                  ) : null}

                  {activePlanningView === 'map' ? (
                    <div className={styles.mapPlanningPanel}>
                      <div className={styles.locationActionRow}>
                        <Button onClick={handleUseCurrentLocation} loading={locating}>
                          使用当前位置
                        </Button>
                        <span>浏览器会请求位置权限，并将出发地点标记为当前位置。</span>
                      </div>
                      <Form.Item label="出发地点" required>
                        <PlanLocationSearch
                          amapKey={AMAP_KEY}
                          amapSecurityCode={AMAP_SECURITY_CODE}
                          value={mapLocationName}
                          onLocationSelect={({ locationName, longitude, latitude }) =>
                            updateAvailabilityLocation(longitude, latitude, locationName)
                          }
                        />
                      </Form.Item>
                      <div className={styles.locationSummaryCard}>
                        <EnvironmentOutlined />
                        <span>当前出发地点：{ownAvailabilityLocation}</span>
                      </div>
                    </div>
                  ) : null}

                  {activePlanningView === 'transportation' ? (
                    <div className={styles.transportationPanel}>
                      <Form.Item
                        name="transportation"
                        label="交通方式"
                        rules={[{ required: true, message: '请选择交通方式' }]}
                      >
                        <Select options={TRANSPORTATION_OPTIONS} />
                      </Form.Item>
                      <Form.Item name="note" label="备注">
                        <Input prefix={<EnvironmentOutlined />} maxLength={300} placeholder="例如靠近地铁站" />
                      </Form.Item>
                      <div className={styles.submitRow}>
                        <span>已选 {selectedSlots.length} 时段{mapLocationName ? ` · ${mapLocationName}` : ''} · {getTransportationLabel(selectedTransportation)}</span>
                        <Button
                          type="primary"
                          htmlType="submit"
                          loading={submittingAvailability}
                          className={styles.primaryButton}
                          style={{ color: '#ffffff' }}
                        >
                          提交可用时间
                        </Button>
                      </div>
                    </div>
                  ) : null}

                  <Form.Item
                    name="locationName"
                    hidden
                    rules={[{ required: true, whitespace: true, message: '请选择出发地点' }]}
                  >
                    <Input />
                  </Form.Item>
                  <Form.Item
                    name="longitude"
                    hidden
                    rules={[
                      { required: true, message: '请选择出发地点' },
                      { type: 'number', min: -180, max: 180, message: '经度范围应为 -180 至 180' },
                    ]}
                  >
                    <InputNumber />
                  </Form.Item>
                  <Form.Item
                    name="latitude"
                    hidden
                    rules={[
                      { required: true, message: '请选择出发地点' },
                      { type: 'number', min: -90, max: 90, message: '纬度范围应为 -90 至 90' },
                    ]}
                  >
                    <InputNumber />
                  </Form.Item>
                </Form>
              </section>
            </section>

            {renderLocationRecommendationPanel()}
          </article>
        )}
      </section>
    </main>
  );
}
