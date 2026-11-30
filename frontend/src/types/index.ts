export interface Household {
  city: string | null; latitude: number | null; longitude: number | null; timezone: string | null;
  household_size: number | null; commute_mode: string | null; commute_distance_km: number | null;
  commute_days_per_week: number | null; vehicle_efficiency_km_per_l: number | null; routine_type: string | null;
  work_start: string | null; work_end: string | null; wake_time: string | null; outdoor_activities: string[] | null;
  outdoor_minutes_per_day: number | null; cooking_fuel: string | null; has_air_purifier: boolean | null;
  purifier_cadr_m3h: number | null; has_exhaust_fan: boolean | null; has_ac: boolean | null;
  has_mech_ventilation: boolean | null; has_indoor_plants: boolean | null; preferences: Record<string, unknown> | null;
  notes: string | null; onboarding_completed: boolean;
}
export interface User { id: number; name: string; email: string; is_demo: boolean; public_alias: string | null; created_at: string; household: Household | null }

export interface Category { key: string; label: string; range: string; color: string; risk_level: string }
export interface Source {
  provider: string; is_demo: boolean; kind: string; fetched_at: string; note: string | null; aqi_standard: string;
  timezone?: string; timezone_abbreviation?: string | null; utc_offset_seconds?: number;
}
export interface Weather {
  temperature_c: number | null; apparent_temperature_c: number | null; humidity_pct: number | null; wind_speed_kmh: number | null;
  wind_direction_deg: number | null; weather_code: number | null; description: string; time: string | null; is_demo: boolean;
}
export interface HourPoint { time: string; aqi: number | null; pm2_5: number | null; pm10?: number | null; category?: Category | null; temperature_c?: number | null; wind_speed_kmh?: number | null }
export interface BestWindow { start: string; end: string; avg_aqi: number; category: Category; suitable_for_exercise: boolean; is_demo: boolean; note: string }
export interface Current {
  location: { name: string; latitude: number; longitude: number; is_default?: boolean };
  observed_at: string; aqi: number | null; aqi_standard: string; category: Category | null;
  pollutants: { pm2_5: number | null; pm10: number | null; no2: number | null; o3: number | null; co: number | null; so2: number | null; unit: string };
  pm2_5_change_3h: number | null; weather: Weather | null; health_advisory: { general: string; sensitive: string };
  trend: string; last_24h: HourPoint[]; scale: { key: string; label: string; low: number; high: number; color: string }[]; source: Source;
}
export interface Forecast { hourly: HourPoint[]; trend: string; best_window: BestWindow | null; best_window_unavailable_reason: string | null; peak_hours: { time: string; aqi: number }[]; max_aqi_next_24h: number | null; source: Source }
export interface DailyRow { date: string; avg_aqi: number; max_aqi: number; min_aqi: number; avg_pm2_5: number | null; avg_pm10: number | null; category: Category; hours: number }
export interface History { hourly: HourPoint[]; daily: DailyRow[]; source: Source }
export interface NearbyPoint { label: string; latitude: number; longitude: number; distance_km: number; aqi: number | null; pm2_5: number | null; pm10: number | null; category: Category | null }
export interface Nearby { points: NearbyPoint[]; radius_km: number; source: Source & { note?: string } }

export interface Metric { label: string; value: number | string; unit: string }
export interface Impact { type: "personal_exposure" | "household_emissions" | "community_emissions"; summary: string; metrics: Metric[]; assumptions: string[]; methodology: string; note?: string }
export interface Recommendation {
  id: number; key: string; title: string; category: string; priority: "critical" | "high" | "medium" | "low";
  why: string; expected_benefit: string; impact: Impact; action: { label: string; kind: "complete" | "navigate"; target?: string };
  evidence: string; completed: boolean; ai_note?: string | null; exposure_note?: string | null;
  generated_with?: { rules: boolean; ai_personalised: boolean; data_is_demo: boolean; aqi_at_generation: number };
}
export interface CriticalWarning { level: "warning" | "critical"; category: string; aqi: number; message: string; source: string }
export interface DailyRecs { date: string; critical_warning: CriticalWarning | null; recommendations: Recommendation[]; completed_count: number; ai_personalised: boolean; ai_status: AiStatus; conditions: { aqi: number; category: Category; observed_at: string; is_demo: boolean } }
export interface AiStatus { available: boolean; provider: string | null; mode: "llm" | "fallback"; message: string | null }

export interface Exposure {
  available: boolean; score: number; level: string; exposure_weighted_pm2_5: number; ambient_pm2_5_avg: number;
  breakdown: { label: string; minutes: number; share_pct: number }[]; largest_contributor: string | null;
  inputs: { outdoor_minutes: number; outdoor_exercise_minutes: number; commute_minutes: number; commute_mode: string; purifier_hours: number; wore_respirator: boolean };
  methodology: string; assumptions: string[]; disclaimer: string; date: string; based_on_reported_activities: boolean; is_demo_data: boolean; reason?: string;
}

export interface ChatStructured {
  answer: string; risk_level: string; risk_category: string | null; recommendations: { title: string; detail: string }[];
  reasoning_summary: string; environmental_impact: string; warnings: string[]; follow_up_questions: string[]; disclaimer: string | null;
  data: { location: string; aqi: number | null; pm2_5: number | null; observed_at: string; is_demo: boolean; source: string; aqi_standard: string; home_location?: string; home_aqi?: number };
  mode: "llm" | "fallback"; provider: string | null; tools_used: string[];
}
export interface ChatMessage { id: number; role: "user" | "assistant"; content: string; structured: ChatStructured | null; created_at: string; pending?: boolean }

export interface PlanItem { id: number; time: string; title: string; description: string | null; category: string; reason: string | null; completed: boolean; user_edited: boolean }
export interface Plan {
  id: number; date: string; summary: string; is_demo_data: boolean; ai_enhanced: boolean; generated_at: string;
  conditions: { aqi: number; category: Category; pm2_5: number; best_window: BestWindow | null; observed_at: string; source: string; is_demo: boolean };
  progress: { completed: number; total: number; pct: number }; items: PlanItem[];
}

export interface CalcResult {
  impact_type: string; monthly_co2_kg: number; annual_co2_kg: number; monthly_money_saved: number; currency: string;
  monthly_vehicle_km_avoided: number; monthly_distance_km?: number; monthly_fuel_saved_l?: number; monthly_kwh_saved?: number;
  emissions_avoided: { nox_g?: number; pm2_5_g?: number; note?: string }; assumptions: string[]; methodology: string; confidence: string;
  notes?: string[]; indoor_air_benefit?: string;
}
export interface GreenerChoice { key: string; category: string; title: string; description: string; applies_to_you: boolean; calculation: CalcResult; caveat: string | null; committed: boolean }

export interface FamilyMember { id: number; name: string; age_group: "child" | "adult" | "older_adult"; age: number | null; respiratory_sensitive: boolean; outdoor_activities: string[]; notes: string | null }
export interface MemberGuidance { member_id: number; name: string; age_group: string; sensitive_group: boolean; status: "ok" | "caution" | "avoid"; outdoor_guidance: string; indoor_alternatives: string[]; tips: string[] }

export interface Alert { id: number; type: string; severity: "info" | "warning" | "critical"; title: string; message: string; read: boolean; is_demo_data: boolean; created_at: string }
export interface AlertSettings { aqi_threshold: number; pm25_threshold: number; pm25_rise_alerts: boolean; forecast_alerts: boolean; filter_reminders: boolean; routine_reminders: boolean; family_alerts: boolean; email_enabled: boolean }
