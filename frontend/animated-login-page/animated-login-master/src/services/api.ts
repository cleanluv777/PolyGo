/**
 * API 服务模块
 * 处理所有与后端的通信
 */

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, '') ||
  'http://localhost:8000';

const ACCESS_TOKEN_KEY = 'access_token';

export const AUTH_EXPIRED_MESSAGE = '登录状态已过期，请重新登录';

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  email: string;
  username: string;
  password: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: UserResponse;
}

export interface UserResponse {
  id: string;
  email: string;
  username: string;
  created: string;
  updated: string;
}

export interface PlanCreateRequest {
  title?: string;
  description?: string;
  deadline?: string;       // ISO 8601, e.g. "2026-06-01T00:00:00.000Z"
  invite_code?: string;    // frontend-generated 6-digit string
}

export interface PlanUpdateRequest {
  title: string;
}

export interface PlanMemberProfile {
  id: string;
  username: string;
}

export interface PlanResponse {
  id: string;
  title: string;
  invite_code: string;
  invite_url: string;
  owner_id: string;
  member_ids: string[];
  member_profiles: PlanMemberProfile[];
  created: string;
  updated: string;
}

export type TimePeriod = 'morning' | 'afternoon' | 'evening';
export type TransportationMode = 'driving' | 'public_transport' | 'walking' | 'cycling';

export interface AvailabilityCreateRequest {
  available_date: string;
  time_period: TimePeriod;
  location_name: string;
  longitude: number;
  latitude: number;
  transportation: TransportationMode;
  note?: string | null;
}

export interface AvailabilityResponse extends AvailabilityCreateRequest {
  id: string;
  plan_id: string;
  user_id: string;
  created: string;
  updated: string;
}

export interface TimeSlotStats {
  available_date: string;
  time_period: TimePeriod;
  count: number;
  user_ids: string[];
}

export interface TimeRecommendationResponse {
  plan_id: string;
  total_members: number;
  submitted_user_ids: string[];
  recommended_slots: TimeSlotStats[];
  stats: TimeSlotStats[];
}

export type RecommendationStatus =
  | 'draft'
  | 'regions_generated'
  | 'region_voting'
  | 'needs_owner_confirmation'
  | 'region_selected'
  | 'itineraries_generated'
  | 'clarifying'
  | 'finalized';
export type RegionSource = 'weighted_center' | 'popular_seed' | 'hybrid' | 'poi_cluster' | 'transit_grid';
export type RegionVoteValue = 'up' | 'down' | 'neutral';
export type ClarificationScope = 'region' | 'itinerary';
export type ClarificationQuestionType = 'preference' | 'constraint' | 'routing' | 'weather';

export interface GeoPoint {
  longitude: number;
  latitude: number;
}

export interface RecommendationParticipant {
  user_id: string;
  location_name: string;
  longitude: number;
  latitude: number;
  transportation: string;
}

export interface RecommendationScores {
  travel_cost_score: number;
  fairness_score: number;
  transport_fit_score: number;
  weather_fit_score: number;
  poi_density_score: number;
  centrality_score: number;
  preference_score: number;
  total_score: number;
}

export interface RegionVoteResponse {
  user_id: string;
  region_id: string;
  vote: RegionVoteValue;
  reason?: string | null;
  created?: string | null;
}

export interface RecommendationExternalLink {
  label: string;
  url: string;
}

export interface RepresentativePoi {
  id: string;
  name: string;
  category: string;
  address: string;
  longitude?: number | null;
  latitude?: number | null;
  distance_meters?: number | null;
  source: 'amap' | 'fallback';
  external_links: RecommendationExternalLink[];
}

export interface RecommendationSessionResponse {
  id: string;
  source_type: 'plan' | 'generic';
  source_id?: string | null;
  status: RecommendationStatus;
  city: string;
  activity_type: string;
  target_date?: string | null;
  weather?: Record<string, unknown> | null;
  selected_region_id?: string | null;
  selected_itinerary_id?: string | null;
  created_by: string;
  participant_ids: string[];
  created?: string | null;
  updated?: string | null;
}

export interface RecommendedRegionResponse {
  id: string;
  session_id?: string | null;
  name: string;
  center: GeoPoint;
  radius_meters: number;
  source: RegionSource;
  scores: RecommendationScores;
  reasons: string[];
  data_quality: 'live' | 'mixed' | 'estimated';
  weather?: Record<string, unknown> | null;
  votes: RegionVoteResponse[];
  representative_pois: RepresentativePoi[];
  poi_category_summary: Record<string, number>;
  generation_method: string;
}

export interface PoiStop {
  id: string;
  amap_id?: string | null;
  name: string;
  sequence_index: number;
  longitude: number;
  latitude: number;
  category: string;
  address?: string | null;
  description?: string | null;
  duration_minutes?: number | null;
  indoor: boolean;
  external_links: RecommendationExternalLink[];
  distance_from_previous_meters?: number | null;
}

export interface RecommendedItineraryResponse {
  id: string;
  session_id?: string | null;
  region_id: string;
  title: string;
  summary: string;
  poi_sequence: PoiStop[];
  scores: RecommendationScores;
  reasons: string[];
  data_quality: 'live' | 'mixed' | 'estimated';
  route_type: string;
  total_duration_minutes?: number | null;
  estimated_walking_meters?: number | null;
  preference_summary?: string | null;
}

export interface ClarificationAnswerResponse {
  question_id: string;
  user_id: string;
  answer: string;
  created?: string | null;
}

export interface ClarificationQuestionResponse {
  id: string;
  session_id: string;
  scope: ClarificationScope;
  question_type: ClarificationQuestionType;
  question: string;
  options: string[];
  target_id?: string | null;
  answers: ClarificationAnswerResponse[];
}

export interface LocationRecommendationBundleResponse {
  session: RecommendationSessionResponse;
  participants: RecommendationParticipant[];
  regions: RecommendedRegionResponse[];
  selected_region?: RecommendedRegionResponse | null;
  itineraries: RecommendedItineraryResponse[];
  selected_itinerary?: RecommendedItineraryResponse | null;
  clarification_questions: ClarificationQuestionResponse[];
}

export type TravelAgentStatus = 'answered' | 'needs_clarification' | 'blocked' | 'fallback';
export type TravelAgentToolRoute = 'brand_search' | 'category_search' | 'context_search' | 'fallback_search';

export interface TravelAgentPreferences {
  activity_type?: string | null;
  cuisine?: string | null;
  specific_place_or_brand?: string | null;
  poi_category?: string | null;
  budget?: string | null;
  transport_priority?: string | null;
  crowd_type?: string | null;
  atmosphere?: string | null;
  weather_constraint?: string | null;
  must_match_brand: boolean;
  search_keywords: string[];
  keywords: string[];
}

export interface TravelAgentTraceStep {
  step: string;
  detail: string;
  status: 'success' | 'warning' | 'fallback';
  tool?: string | null;
}

export interface TravelAgentExternalLink {
  label: string;
  url: string;
}

export interface TravelAgentPoi {
  id: string;
  name: string;
  address: string;
  longitude?: number | null;
  latitude?: number | null;
  category: string;
  distance_meters?: number | null;
  source: 'amap' | 'fallback';
}

export interface TravelAgentRecommendation {
  poi: TravelAgentPoi;
  score: number;
  reasons: string[];
  external_links: TravelAgentExternalLink[];
}

export interface TravelAgentResponse {
  status: TravelAgentStatus;
  reply: string;
  clarification_question?: string | null;
  preferences: TravelAgentPreferences;
  tool_route?: TravelAgentToolRoute | null;
  recommendations: TravelAgentRecommendation[];
  trace: TravelAgentTraceStep[];
  fallback_used: boolean;
}

export interface CustomItineraryStop {
  id: string;
  poi: TravelAgentPoi;
  sequence_index: number;
  duration_minutes: number;
  note?: string | null;
  source_query?: string | null;
  external_links: TravelAgentExternalLink[];
  distance_from_previous_meters?: number | null;
}

export interface CustomItineraryDraftResponse {
  id: string;
  plan_id: string;
  created_by: string;
  status: 'draft' | 'finalized';
  stops: CustomItineraryStop[];
  total_duration_minutes: number;
  estimated_walking_meters: number;
  summary: string;
  created?: string | null;
  updated?: string | null;
}

export interface PlanLocationRecommendationRequest {
  activity_type?: string;
  target_date?: string | null;
}

export function getStoredAccessToken(): string | null {
  const token = localStorage.getItem(ACCESS_TOKEN_KEY)?.trim() || '';

  if (!token || token === 'undefined' || token === 'null') {
    localStorage.removeItem(ACCESS_TOKEN_KEY);
    return null;
  }

  return token;
}

export function setStoredAccessToken(token: string) {
  localStorage.setItem(ACCESS_TOKEN_KEY, token);
}

export function clearStoredAccessToken() {
  localStorage.removeItem(ACCESS_TOKEN_KEY);
}

export function isAuthExpiredError(error: unknown): boolean {
  return error instanceof Error && error.message === AUTH_EXPIRED_MESSAGE;
}

function isAuthorizationFailure(status: number, detail: string): boolean {
  const normalizedDetail = detail.toLowerCase();
  return (
    status === 401 ||
    (
      status === 403 &&
      (
        normalizedDetail.includes('authorization') ||
        normalizedDetail.includes('token')
      )
    )
  );
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;

  try {
    response = await fetch(`${API_BASE_URL}${path}`, init);
  } catch {
    throw new Error(`无法连接后端服务，请确认 ${API_BASE_URL} 已启动且 CORS 配置正确`);
  }

  if (!response.ok) {
    let detail = '请求失败';

    try {
      const error = await response.json();
      detail = error.detail || detail;
    } catch {
      detail = response.statusText || detail;
    }

    if (isAuthorizationFailure(response.status, detail)) {
      clearStoredAccessToken();
      throw new Error(AUTH_EXPIRED_MESSAGE);
    }

    throw new Error(detail);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const text = await response.text();
  return text ? JSON.parse(text) : undefined as T;
}

function getAuthHeaders(): HeadersInit {
  const token = getStoredAccessToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

/**
 * 用户登录
 */
export async function login(data: LoginRequest): Promise<AuthResponse> {
  return request<AuthResponse>('/auth/login', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(data),
  });
}

/**
 * 用户注册
 */
export async function register(data: RegisterRequest): Promise<AuthResponse> {
  return request<AuthResponse>('/auth/register', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(data),
  });
}

/**
 * 验证 Token 是否有效
 */
export async function verifyToken(token: string): Promise<boolean> {
  try {
    const response = await fetch(`${API_BASE_URL}/auth/me`, {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    return response.ok;
  } catch {
    return false;
  }
}

/**
 * 获取当前用户信息
 */
export async function getCurrentUser(): Promise<UserResponse | null> {
  const token = getStoredAccessToken();
  if (!token) {
    return null;
  }

  try {
    const response = await fetch(`${API_BASE_URL}/auth/me`, {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (!response.ok) {
      clearStoredAccessToken();
      return null;
    }

    return response.json();
  } catch {
    return null;
  }
}

export async function createPlan(data: PlanCreateRequest = {}): Promise<PlanResponse> {
  return request<PlanResponse>('/plans', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify(data),
  });
}

export async function updatePlan(planId: string, data: PlanUpdateRequest): Promise<PlanResponse> {
  return request<PlanResponse>(`/plans/${encodeURIComponent(planId)}`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify(data),
  });
}

export async function joinPlanByCode(inviteCode: string): Promise<PlanResponse> {
  return request<PlanResponse>('/plans/join', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify({ invite_code: inviteCode }),
  });
}

export async function joinPlanByInviteUrl(inviteCode: string): Promise<PlanResponse> {
  return request<PlanResponse>(`/plans/invite/${encodeURIComponent(inviteCode)}`, {
    method: 'POST',
    headers: getAuthHeaders(),
  });
}

export async function getPlan(planId: string): Promise<PlanResponse> {
  return request<PlanResponse>(`/plans/${encodeURIComponent(planId)}`, {
    method: 'GET',
    headers: getAuthHeaders(),
  });
}

export async function createAvailability(
  planId: string,
  data: AvailabilityCreateRequest,
): Promise<AvailabilityResponse> {
  return request<AvailabilityResponse>(`/plans/${encodeURIComponent(planId)}/availabilities`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify(data),
  });
}

export async function listAvailabilities(planId: string): Promise<AvailabilityResponse[]> {
  return request<AvailabilityResponse[]>(`/plans/${encodeURIComponent(planId)}/availabilities`, {
    method: 'GET',
    headers: getAuthHeaders(),
  });
}

export async function deleteAvailability(planId: string, availabilityId: string): Promise<void> {
  return request<void>(
    `/plans/${encodeURIComponent(planId)}/availabilities/${encodeURIComponent(availabilityId)}`,
    {
      method: 'DELETE',
      headers: getAuthHeaders(),
    },
  );
}

export async function getTimeRecommendation(planId: string): Promise<TimeRecommendationResponse> {
  return request<TimeRecommendationResponse>(
    `/plans/${encodeURIComponent(planId)}/time-recommendation`,
    {
      method: 'GET',
      headers: getAuthHeaders(),
    },
  );
}

export async function createOrRestorePlanLocationRecommendation(
  planId: string,
  data: PlanLocationRecommendationRequest = {},
): Promise<LocationRecommendationBundleResponse> {
  return request<LocationRecommendationBundleResponse>(
    `/plans/${encodeURIComponent(planId)}/location-recommendation`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...getAuthHeaders(),
      },
      body: JSON.stringify(data),
    },
  );
}

export async function generateRecommendationRegions(sessionId: string): Promise<LocationRecommendationBundleResponse> {
  return request<LocationRecommendationBundleResponse>(
    `/recommendations/sessions/${encodeURIComponent(sessionId)}/regions:generate`,
    {
      method: 'POST',
      headers: getAuthHeaders(),
    },
  );
}

export async function voteRecommendationRegion(
  sessionId: string,
  regionId: string,
  vote: RegionVoteValue,
  reason?: string,
): Promise<LocationRecommendationBundleResponse> {
  return request<LocationRecommendationBundleResponse>(
    `/recommendations/sessions/${encodeURIComponent(sessionId)}/regions/${encodeURIComponent(regionId)}/votes`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...getAuthHeaders(),
      },
      body: JSON.stringify({ region_id: regionId, vote, reason }),
    },
  );
}

export async function selectRecommendationRegion(
  sessionId: string,
  regionId: string,
): Promise<LocationRecommendationBundleResponse> {
  return request<LocationRecommendationBundleResponse>(
    `/recommendations/sessions/${encodeURIComponent(sessionId)}/regions/${encodeURIComponent(regionId)}:select`,
    {
      method: 'POST',
      headers: getAuthHeaders(),
    },
  );
}

export async function generateRecommendationItineraries(
  sessionId: string,
): Promise<LocationRecommendationBundleResponse> {
  return request<LocationRecommendationBundleResponse>(
    `/recommendations/sessions/${encodeURIComponent(sessionId)}/itineraries:generate`,
    {
      method: 'POST',
      headers: getAuthHeaders(),
    },
  );
}

export async function finalizeRecommendationItinerary(
  sessionId: string,
  itineraryId: string,
): Promise<LocationRecommendationBundleResponse> {
  return request<LocationRecommendationBundleResponse>(
    `/recommendations/sessions/${encodeURIComponent(sessionId)}/finalize`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...getAuthHeaders(),
      },
      body: JSON.stringify({ itinerary_id: itineraryId }),
    },
  );
}

export async function generateClarificationQuestions(
  sessionId: string,
  scope: ClarificationScope,
  targetId?: string,
): Promise<LocationRecommendationBundleResponse> {
  return request<LocationRecommendationBundleResponse>(
    `/recommendations/sessions/${encodeURIComponent(sessionId)}/clarifications:generate`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...getAuthHeaders(),
      },
      body: JSON.stringify({ scope, target_id: targetId }),
    },
  );
}

export async function answerClarificationQuestion(
  sessionId: string,
  questionId: string,
  answer: string,
): Promise<LocationRecommendationBundleResponse> {
  return request<LocationRecommendationBundleResponse>(
    `/recommendations/sessions/${encodeURIComponent(sessionId)}/clarifications/${encodeURIComponent(questionId)}/answers`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...getAuthHeaders(),
      },
      body: JSON.stringify({ question_id: questionId, answer }),
    },
  );
}

export async function askTravelAgent(
  planId: string,
  message: string,
): Promise<TravelAgentResponse> {
  return request<TravelAgentResponse>(
    `/plans/${encodeURIComponent(planId)}/agent/recommendations`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...getAuthHeaders(),
      },
      body: JSON.stringify({ message }),
    },
  );
}

export async function getCustomItinerary(planId: string): Promise<CustomItineraryDraftResponse> {
  return request<CustomItineraryDraftResponse>(
    `/plans/${encodeURIComponent(planId)}/custom-itinerary`,
    { headers: getAuthHeaders() },
  );
}

export async function addCustomItineraryStop(
  planId: string,
  recommendation: TravelAgentRecommendation,
  sourceQuery?: string,
): Promise<CustomItineraryDraftResponse> {
  return request<CustomItineraryDraftResponse>(
    `/plans/${encodeURIComponent(planId)}/custom-itinerary/stops`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...getAuthHeaders(),
      },
      body: JSON.stringify({
        poi: recommendation.poi,
        external_links: recommendation.external_links,
        source_query: sourceQuery,
      }),
    },
  );
}

export async function removeCustomItineraryStop(
  planId: string,
  stopId: string,
): Promise<CustomItineraryDraftResponse> {
  return request<CustomItineraryDraftResponse>(
    `/plans/${encodeURIComponent(planId)}/custom-itinerary/stops/${encodeURIComponent(stopId)}`,
    {
      method: 'DELETE',
      headers: getAuthHeaders(),
    },
  );
}

export async function reorderCustomItinerary(
  planId: string,
  stopIds: string[],
): Promise<CustomItineraryDraftResponse> {
  return request<CustomItineraryDraftResponse>(
    `/plans/${encodeURIComponent(planId)}/custom-itinerary:reorder`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...getAuthHeaders(),
      },
      body: JSON.stringify({ stop_ids: stopIds }),
    },
  );
}

export async function optimizeCustomItinerary(planId: string): Promise<CustomItineraryDraftResponse> {
  return request<CustomItineraryDraftResponse>(
    `/plans/${encodeURIComponent(planId)}/custom-itinerary:optimize`,
    {
      method: 'POST',
      headers: getAuthHeaders(),
    },
  );
}

export async function finalizeCustomItinerary(planId: string): Promise<CustomItineraryDraftResponse> {
  return request<CustomItineraryDraftResponse>(
    `/plans/${encodeURIComponent(planId)}/custom-itinerary:finalize`,
    {
      method: 'POST',
      headers: getAuthHeaders(),
    },
  );
}

/**
 * 检查邮箱是否已存在
 */
export async function checkEmailExists(email: string): Promise<boolean> {
  try {
    const response = await fetch(`${API_BASE_URL}/auth/check-email?email=${encodeURIComponent(email)}`);
    if (!response.ok) return false;
    const data = await response.json();
    return data.exists || false;
  } catch {
    return false;
  }
}

/**
 * 检查用户名是否已存在
 */
export async function checkUsernameExists(username: string): Promise<boolean> {
  try {
    const response = await fetch(`${API_BASE_URL}/auth/check-username?username=${encodeURIComponent(username)}`);
    if (!response.ok) return false;
    const data = await response.json();
    return data.exists || false;
  } catch {
    return false;
  }
}
