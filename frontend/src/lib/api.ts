import type {
  AppMeta,
  AuditItem,
  Booking,
  ConcurrencyLabResult,
  RecommendationResult,
  SavedPass,
  SeatType,
  VenueMode,
  VenueStateView,
  WeatherContext,
} from '../types'

const SESSION_KEY = 'ww_session_id'
const PASSES_KEY = 'ww_saved_passes'
const COORD_TOKEN_KEY = 'ww_coord_token'

export type SessionScope = 'live' | 'sandbox'

export function getOrCreateSessionId(): string {
  let id = localStorage.getItem(SESSION_KEY)
  if (!id || id.length < 8) {
    const arr = new Uint8Array(8)
    crypto.getRandomValues(arr)
    id = 's-' + Array.from(arr, (b) => b.toString(16).padStart(2, '0')).join('')
    localStorage.setItem(SESSION_KEY, id)
  }
  return id
}

/**
 * Shared "live" partition connects phone, tablet, and desktop to the same DynamoDB venue state.
 * "sandbox" keeps Try Demo and Race Lab isolated in this browser's private s-* partition.
 */
export function getSessionId(scope: SessionScope = 'live'): string {
  return scope === 'sandbox' ? getOrCreateSessionId() : 'live'
}

export function getCoordinatorToken(): string | null {
  return sessionStorage.getItem(COORD_TOKEN_KEY)
}

export function setCoordinatorToken(token: string | null): void {
  if (token) {
    sessionStorage.setItem(COORD_TOKEN_KEY, token)
  } else {
    sessionStorage.removeItem(COORD_TOKEN_KEY)
  }
}

export function loadSavedPasses(): SavedPass[] {
  try {
    const raw = localStorage.getItem(PASSES_KEY)
    return raw ? (JSON.parse(raw) as SavedPass[]) : []
  } catch {
    return []
  }
}

export function savePassLocal(pass: SavedPass): void {
  const existing = loadSavedPasses().filter((p) => p.ref !== pass.ref)
  const next = [pass, ...existing].slice(0, 12)
  localStorage.setItem(PASSES_KEY, JSON.stringify(next))
}

export function updatePassStatusLocal(ref: string, status: Booking['status'], slot: string | null): void {
  const next = loadSavedPasses().map((p) => (p.ref === ref ? { ...p, status, slot } : p))
  localStorage.setItem(PASSES_KEY, JSON.stringify(next))
}

export function clearPassesForVenueLocal(venueId: string): void {
  const next = loadSavedPasses().filter((p) => p.venue_id !== venueId)
  localStorage.setItem(PASSES_KEY, JSON.stringify(next))
}

export function removeSavedPassLocal(ref: string): void {
  const next = loadSavedPasses().filter((p) => p.ref !== ref)
  localStorage.setItem(PASSES_KEY, JSON.stringify(next))
}

/** On mobile/tablet widths, smoothly bring the updated result section into view. */
export function scrollToOnMobile(el: HTMLElement | null): void {
  if (!el || typeof window === 'undefined') return
  if (window.innerWidth > 960) return
  const prefersReduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
  window.setTimeout(() => {
    el.scrollIntoView({ behavior: prefersReduced ? 'auto' : 'smooth', block: 'start' })
  }, 60)
}

async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  scope: SessionScope = 'live',
): Promise<T> {
  const headers = new Headers(options.headers || {})
  headers.set('X-Session-Id', getSessionId(scope))
  headers.set('Cache-Control', 'no-cache')
  const coordToken = getCoordinatorToken()
  if (scope === 'live' && coordToken && !headers.has('X-Coordinator-Token')) {
    headers.set('X-Coordinator-Token', coordToken)
  }
  if (options.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  const resp = await fetch(path, { ...options, headers, cache: 'no-store' })
  let data: any = {}
  try {
    data = await resp.json()
  } catch {
    data = {}
  }
  if (!resp.ok) {
    throw new Error(data.detail || data.error || `Request failed (${resp.status})`)
  }
  return data as T
}

export const api = {
  getMeta: () => apiFetch<AppMeta>('/api/meta'),
  getVenueState: (venueId: string, includeWeather = true, scope: SessionScope = 'live') =>
    apiFetch<{
      session_id: string
      version: number
      storage_mode: string
      storage_label: string
      state: VenueStateView
      weather?: WeatherContext
    }>(
      `/api/venues/${encodeURIComponent(venueId)}/state?include_weather=${includeWeather}`,
      {},
      scope,
    ),
  getWeather: (venueId: string) =>
    apiFetch<WeatherContext>(`/api/venues/${encodeURIComponent(venueId)}/weather`),
  recommend: (
    venueId: string,
    body: {
      earliest_arrival: string
      preferred_slot?: string | null
      seat_type: SeatType
      with_companion: boolean
      travel_buffer_minutes: number
    },
  ) =>
    apiFetch<{ recommendation: RecommendationResult; weather: WeatherContext }>(
      `/api/venues/${encodeURIComponent(venueId)}/recommend`,
      { method: 'POST', body: JSON.stringify({ venue_id: venueId, ...body }) },
    ),
  createReservation: (
    body: {
      venue_id: string
      earliest_arrival: string
      preferred_slot?: string | null
      seat_type: SeatType
      with_companion: boolean
      travel_buffer_minutes: number
      booked_by: 'self' | 'caregiver'
      idempotency_key?: string
    },
    scope: SessionScope = 'live',
  ) =>
    apiFetch<{
      session_id: string
      booking: Booking
      manage_key: string | null
      visitor_token: string
      replayed: boolean
      write_meta: { version: number; retries: number; conflicts: number; elapsed_ms: number }
      state: VenueStateView
    }>('/api/reservations', { method: 'POST', body: JSON.stringify(body) }, scope),
  lookupReservation: (
    venueId: string,
    body: { ref: string; manage_key?: string; visitor_token?: string; date_ist?: string },
  ) =>
    apiFetch<{
      booking: Booking
      date_ist: string
      available_slots?: string[]
      wait_position_in_category: number | null
      venue: VenueStateView['venue']
      arrival_instructions: string
      winter_mode: VenueMode
      visitor_token: string
    }>(`/api/reservations/lookup?venue_id=${encodeURIComponent(venueId)}`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  cancelReservation: (
    body: {
      venue_id: string
      ref: string
      manage_key?: string
      visitor_token?: string
      date_ist?: string
    },
    scope: SessionScope = 'live',
  ) =>
    apiFetch<{ booking: Booking; date_ist: string; promoted: Booking[]; state: VenueStateView }>(
      '/api/reservations/cancel',
      {
        method: 'POST',
        body: JSON.stringify(body),
      },
      scope,
    ),
  rescheduleReservation: (body: {
    venue_id: string
    ref: string
    new_earliest_arrival: string
    manage_key?: string
    visitor_token?: string
    date_ist?: string
  }) =>
    apiFetch<{
      booking: Booking
      date_ist: string
      available_slots?: string[]
      promoted: Booking[]
      state: VenueStateView
    }>(
      '/api/reservations/reschedule',
      {
        method: 'POST',
        body: JSON.stringify(body),
      },
    ),
  checkInReservation: (body: {
    venue_id: string
    ref: string
    manage_key?: string
    visitor_token?: string
    date_ist?: string
  }) =>
    apiFetch<{ booking: Booking; date_ist: string; state: VenueStateView }>(
      '/api/reservations/check-in',
      {
        method: 'POST',
        body: JSON.stringify(body),
      },
    ),
  coordinatorLogin: (mode: 'demo_session' | 'passcode', passcode?: string) =>
    apiFetch<{ token: string; scope: string; session_id: string; note?: string }>('/api/coordinator/login', {
      method: 'POST',
      body: JSON.stringify({ mode, passcode }),
    }),
  coordinatorAction: (body: {
    venue_id: string
    ref: string
    action: 'check_in' | 'complete' | 'cancel' | 'no_show' | 'expire'
  }) =>
    apiFetch<{ booking: Booking; promoted: Booking[]; state: VenueStateView }>('/api/coordinator/action', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  coordinatorVenue: (body: {
    venue_id: string
    winter_mode?: VenueMode
    arrival_instructions?: string
    grace_period_minutes?: number
    travel_buffer_default?: number
    is_open?: boolean
    closed_reason?: string
  }) =>
    apiFetch<{ state: VenueStateView }>('/api/coordinator/venue', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  coordinatorSlot: (body: {
    venue_id: string
    slot_time: string
    standard_total?: number
    accessible_total?: number
    companion_total?: number
    unavailable_standard?: number
    unavailable_accessible?: number
    unavailable_companion?: number
  }) =>
    apiFetch<{ state: VenueStateView }>('/api/coordinator/slot', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  coordinatorHours: (venue_id: string, start_hour: number, end_hour: number) =>
    apiFetch<{ state: VenueStateView }>('/api/coordinator/hours', {
      method: 'POST',
      body: JSON.stringify({ venue_id, start_hour, end_hour }),
    }),
  coordinatorAudit: (venueId: string) =>
    apiFetch<{ audit_items: AuditItem[]; storage_mode: string }>(
      `/api/coordinator/audit?venue_id=${encodeURIComponent(venueId)}`,
    ),
  resetDemo: (
    venueId: string,
    scenario: 'default' | 'last_accessible' | 'waitlist_promotion' = 'waitlist_promotion',
  ) =>
    apiFetch<{ session_id: string; version: number; state: VenueStateView }>(
      '/api/demo/reset',
      {
        method: 'POST',
        body: JSON.stringify({ venue_id: venueId, scenario }),
      },
      'sandbox',
    ),
  runConcurrencyLab: (body: {
    venue_id: string
    slot_time: string
    seat_type: 'accessible' | 'standard'
    request_count: number
    prepare_single_seat: boolean
  }) =>
    apiFetch<ConcurrencyLabResult>(
      '/api/demo/concurrency-test',
      {
        method: 'POST',
        body: JSON.stringify(body),
      },
      'sandbox',
    ),
}

export function formatIstTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  try {
    return new Date(iso).toLocaleTimeString('en-IN', {
      timeZone: 'Asia/Kolkata',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    })
  } catch {
    return iso
  }
}

export function statusLabel(status: Booking['status']): string {
  switch (status) {
    case 'confirmed':
      return 'Confirmed'
    case 'waiting':
      return 'Waitlist'
    case 'checked_in':
      return 'Checked in'
    case 'completed':
      return 'Completed'
    case 'cancelled':
      return 'Cancelled'
    case 'expired':
      return 'Expired'
    case 'no_show':
      return 'No-show'
  }
}
