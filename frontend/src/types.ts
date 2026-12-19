export type SeatType = 'standard' | 'accessible' | 'companion'
export type BookedBy = 'self' | 'caregiver'
export type VenueMode = 'normal' | 'winter_watch' | 'cold_wave'
export type ReservationStatus =
  | 'confirmed'
  | 'waiting'
  | 'checked_in'
  | 'completed'
  | 'cancelled'
  | 'expired'
  | 'no_show'

export type Language = 'en' | 'hi' | 'mr'
export type TabId = 'reserve' | 'pass' | 'demo' | 'coordinator' | 'architecture'

export interface VenueMeta {
  id: string
  name: string
  short_name: string
  category: string
  city: string
  state: string
  lat: number
  lon: number
  timezone: string
  indoor_seating_note: string
  arrival_instructions: string
  default_standard: number
  default_accessible: number
  default_companion: number
  default_winter_mode: VenueMode
  default_slots: string[]
  is_demo: boolean
}

export interface StorageInfo {
  mode: 'dynamodb' | 'dynamodb_local' | 'local_adapter' | string
  mode_label: string
  table_name: string
  region: string
  is_real_aws_cloud: boolean
  is_official_dynamodb_local: boolean
  ephemeral_warning?: boolean
}

export interface AppMeta {
  app: string
  version: string
  tagline: string
  timezone: string
  date_ist: string
  storage: StorageInfo
  demo_mode: boolean
  coordinator_passcode_configured: boolean
  venues: VenueMeta[]
  notice: string
}

export interface WeatherContext {
  available: boolean
  source: string
  source_url?: string
  is_live: boolean
  city: string
  temperature_c: number | null
  apparent_temperature_c: number | null
  condition: string
  humidity_pct: number | null
  wind_kmh: number | null
  is_chilly?: boolean
  forecast_period?: string
  updated_at: string | null
  reason?: string
  guidance: string
  disclaimer: string
}

export interface SeatCounts {
  standard: number
  accessible: number
  companion: number
}

export interface SlotView {
  time: string
  standard_total: number
  accessible_total: number
  companion_total: number
  unavailable_standard: number
  unavailable_accessible: number
  unavailable_companion: number
  used: SeatCounts
  remaining: SeatCounts
  waiting_from_here: number
}

export interface Booking {
  ref: string
  seq: number
  earliest_arrival: string
  preferred_slot: string | null
  seat_type: SeatType
  with_companion: boolean
  travel_buffer_minutes: number
  booked_by: BookedBy
  status: ReservationStatus
  slot: string | null
  wait_skips: number
  created_at: string
  updated_at: string
  promoted_at?: string
  checked_in_at?: string
  completed_at?: string
  released_from_slot?: string | null
}

export interface EventEntry {
  at: string
  type: string
  actor: string
  message: string
  ref?: string
}

export interface Analytics {
  capacity: {
    total: number
    occupied: number
    available: number
    utilization_pct: number
    standard_free: number
    standard_total: number
    accessible_free: number
    accessible_total: number
    companion_free: number
    companion_total: number
  }
  queue: {
    confirmed: number
    checked_in: number
    waiting: number
    caregiver_assisted: number
  }
  lifecycle: {
    total_created: number
    total_promoted: number
    total_cancelled: number
    total_completed: number
    total_expired: number
    total_no_show: number
    total_waitlisted: number
    conflicts_handled: number
  }
  data_notice: string
}

export interface VenueStateView {
  venue: VenueMeta
  date_ist: string
  is_open: boolean
  closed_reason: string
  winter_mode: VenueMode
  arrival_instructions: string
  grace_period_minutes: number
  travel_buffer_default: number
  slots: SlotView[]
  bookings: Booking[]
  events: EventEntry[]
  analytics: Analytics
  fairness_policy: {
    summary: string
    limitation: string
  }
}

export interface RecommendationCandidate {
  time: string
  compatible: boolean
  remaining: SeatCounts
  pressure: number
  delay_minutes: number
  label: string
  score: number
  leave_by_note: string
}

export interface RecommendationResult {
  recommended_slot: string | null
  explanation: string
  candidates: RecommendationCandidate[]
  factors: {
    winter_mode: VenueMode
    effective_travel_buffer_minutes: number
    weather_available: boolean
    weather_source: string
    weather_updated_at: string | null
    data_notice: string
  }
}

export interface SavedPass {
  ref: string
  venue_id: string
  venue_name: string
  date_ist?: string
  manage_key?: string | null
  visitor_token?: string
  slot: string | null
  seat_type: SeatType
  with_companion: boolean
  status: ReservationStatus
  earliest_arrival: string
  created_at: string
}

export interface ConcurrencyLabOutcome {
  worker: number
  ref: string
  status: ReservationStatus
  slot: string | null
  db_version: number
  retries: number
  conflicts: number
  elapsed_ms: number
}

export interface ConcurrencyLabResult {
  session_id: string
  venue_id: string
  slot_time: string
  seat_type: 'accessible' | 'standard'
  storage_mode: string
  storage_label: string
  request_count: number
  invariant_passed: boolean
  summary: {
    confirmed_in_target_slot: number
    confirmed_in_later_slot: number
    waitlisted: number
    total_conditional_conflicts: number
    unique_references: number
    final_db_version: number
    total_elapsed_ms: number
  }
  outcomes: ConcurrencyLabOutcome[]
  state: VenueStateView
}

export interface AuditItem {
  sk: string
  version: number
  summary: string
  created_at: string
}
