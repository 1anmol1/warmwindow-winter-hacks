import { useEffect, useRef, useState } from 'react'
import {
  Accessibility,
  ArrowRight,
  CalendarClock,
  CheckCircle2,
  CloudSnow,
  Clock,
  Info,
  MapPin,
  Plus,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Thermometer,
  Users,
  Wind,
  X,
} from 'lucide-react'
import { api, formatIstTime, loadSavedPasses, savePassLocal, scrollToOnMobile } from '../lib/api'
import { COPY } from '../lib/i18n'
import type {
  Booking,
  Language,
  RecommendationResult,
  SeatType,
  TabId,
  VenueMeta,
  VenueStateView,
  WeatherContext,
} from '../types'
import { WinterWindowArtwork } from './Brand'
import { PassTicket } from './PassTicket'

interface ReserveViewProps {
  lang: Language
  venues: VenueMeta[]
  selectedVenueId: string
  onSelectVenue: (id: string) => void
  state: VenueStateView | null
  weather: WeatherContext | null
  lastSyncedAt: string | null
  syncing: boolean
  onStateChange: (s: VenueStateView) => void
  onRefresh: () => void
  onNavigate: (tab: TabId) => void
  announce: (msg: string, kind?: 'ok' | 'err') => void
}

export function ReserveView({
  lang,
  venues,
  selectedVenueId,
  onSelectVenue,
  state,
  weather,
  lastSyncedAt,
  syncing,
  onStateChange,
  onRefresh,
  onNavigate,
  announce,
}: ReserveViewProps) {
  const t = COPY[lang]
  const [earliest, setEarliest] = useState('09:30')
  const [seatType, setSeatType] = useState<SeatType>('accessible')
  const [withCompanion, setWithCompanion] = useState(false)
  const [bookedBy, setBookedBy] = useState<'self' | 'caregiver'>('self')
  const [travelBuffer, setTravelBuffer] = useState(10)
  const [preferredSlot, setPreferredSlot] = useState<string | null>(null)
  const [rec, setRec] = useState<RecommendationResult | null>(null)
  const [loadingRec, setLoadingRec] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [confirmation, setConfirmation] = useState<{
    booking: Booking
    manageKey: string | null
    replayed: boolean
    conflicts: number
    version: number
    slotChangedFrom: string | null
  } | null>(null)
  const [duplicateModal, setDuplicateModal] = useState<{
    ref: string
    venueName: string
    slot: string | null
    status: Booking['status']
  } | null>(null)
  const confirmRef = useRef<HTMLDivElement | null>(null)
  const venueSectionRef = useRef<HTMLElement | null>(null)
  const prevPreferredOpenRef = useRef<boolean>(false)
  // Synchronous ref guard prevents rapid multi-clicks before React disables the button.
  const inFlightRef = useRef(false)
  // Stable idempotency key per booking attempt so retries/parallel submits return the same pass.
  const idemKeyRef = useRef<string>('')

  const newIdemKey = () =>
    `web-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`

  // Reset idempotency key whenever the visitor changes booking parameters.
  useEffect(() => {
    idemKeyRef.current = newIdemKey()
  }, [selectedVenueId, earliest, preferredSlot, seatType, withCompanion, bookedBy])

  // Keep earliest arrival valid when venue/slots change
  useEffect(() => {
    if (!state?.slots.length) return
    const times = state.slots.map((s) => s.time)
    if (!times.includes(earliest)) {
      setEarliest(times[Math.min(2, times.length - 1)])
    }
    if (preferredSlot && !times.includes(preferredSlot)) {
      setPreferredSlot(null)
    }
  }, [state?.venue.id, state?.slots.length])

  useEffect(() => {
    if (confirmation) scrollToOnMobile(confirmRef.current)
  }, [confirmation?.booking.ref])

  // Clear stale confirmation when venue changes
  useEffect(() => {
    setConfirmation(null)
    setDuplicateModal(null)
    setError(null)
    setRec(null)
    setPreferredSlot(null)
  }, [selectedVenueId])

  // Close modal with Escape key
  useEffect(() => {
    if (!duplicateModal) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setDuplicateModal(null)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [duplicateModal])

  const slotSignature = state
    ? state.slots
        .map((s) => `${s.time}:${s.remaining.standard},${s.remaining.accessible},${s.remaining.companion}`)
        .join('|')
    : ''

  // Auto-calculate recommendation whenever visitor adjusts parameters or live DB counts change
  useEffect(() => {
    if (!state || !state.slots.some((s) => s.time === earliest)) return
    let active = true
    setLoadingRec(true)
    api
      .recommend(selectedVenueId, {
        earliest_arrival: earliest,
        preferred_slot: preferredSlot,
        seat_type: seatType,
        with_companion: seatType === 'accessible' ? withCompanion : false,
        travel_buffer_minutes: travelBuffer,
      })
      .then((res) => {
        if (active) setRec(res.recommendation)
      })
      .catch(() => {
        if (active) setRec(null)
      })
      .finally(() => {
        if (active) setLoadingRec(false)
      })
    return () => {
      active = false
    }
  }, [selectedVenueId, earliest, seatType, withCompanion, travelBuffer, preferredSlot, slotSignature])

  // Notify immediately when another device fills the slot this visitor currently has selected
  useEffect(() => {
    if (!preferredSlot || !state) {
      prevPreferredOpenRef.current = false
      return
    }
    const sl = state.slots.find((s) => s.time === preferredSlot)
    const isOpen = sl
      ? seatType === 'accessible'
        ? sl.remaining.accessible > 0 && (!withCompanion || sl.remaining.companion > 0)
        : sl.remaining[seatType] > 0
      : false
    if (prevPreferredOpenRef.current && !isOpen) {
      announce(`${preferredSlot} IST just filled on another device — updating options.`, 'err')
    }
    prevPreferredOpenRef.current = isOpen
  }, [preferredSlot, seatType, withCompanion, slotSignature])

  function findActiveExistingBooking() {
    const activeStatuses = new Set(['confirmed', 'waiting', 'checked_in'])
    if (confirmation && activeStatuses.has(confirmation.booking.status) && state) {
      return {
        ref: confirmation.booking.ref,
        venueName: state.venue.short_name,
        slot: confirmation.booking.slot,
        status: confirmation.booking.status,
      }
    }
    const saved = loadSavedPasses().find(
      (p) => p.venue_id === selectedVenueId && activeStatuses.has(p.status),
    )
    if (saved) {
      return {
        ref: saved.ref,
        venueName: state?.venue.short_name || saved.venue_name,
        slot: saved.slot,
        status: saved.status,
      }
    }
    return null
  }

  async function submitReservation() {
    if (inFlightRef.current || !state) return
    inFlightRef.current = true
    setError(null)
    setSubmitting(true)
    try {
      const targetSlot = preferredSlot || rec?.recommended_slot || earliest
      const targetLookedOpen = Boolean(
        state.slots.find((s) => s.time === targetSlot && (
          seatType === 'accessible'
            ? s.remaining.accessible > 0 && (!withCompanion || s.remaining.companion > 0)
            : s.remaining[seatType] > 0
        )),
      )
      const idempotencyKey = idemKeyRef.current || newIdemKey()
      idemKeyRef.current = idempotencyKey
      const res = await api.createReservation({
        venue_id: selectedVenueId,
        earliest_arrival: earliest,
        preferred_slot: targetSlot,
        seat_type: seatType,
        with_companion: seatType === 'accessible' ? withCompanion : false,
        travel_buffer_minutes: travelBuffer,
        booked_by: bookedBy,
        idempotency_key: idempotencyKey,
      })
      onStateChange(res.state)
      savePassLocal({
        ref: res.booking.ref,
        venue_id: selectedVenueId,
        venue_name: state.venue.name,
        date_ist: res.state.date_ist,
        manage_key: res.manage_key,
        visitor_token: res.visitor_token,
        slot: res.booking.slot,
        seat_type: res.booking.seat_type,
        with_companion: res.booking.with_companion,
        status: res.booking.status,
        earliest_arrival: res.booking.earliest_arrival,
        created_at: res.booking.created_at,
      })
      const slotChangedFrom =
        targetSlot && res.booking.slot !== targetSlot && (res.booking.status === 'confirmed' || targetLookedOpen)
          ? targetSlot
          : null
      setConfirmation({
        booking: res.booking,
        manageKey: res.manage_key,
        replayed: res.replayed,
        conflicts: res.write_meta.conflicts,
        version: res.write_meta.version,
        slotChangedFrom,
      })
      if (slotChangedFrom) setPreferredSlot(null)
      const msg =
        res.booking.status === 'confirmed'
          ? slotChangedFrom
            ? `${slotChangedFrom} IST was just taken — confirmed ${res.booking.ref} at ${res.booking.slot} IST.`
            : `Confirmed ${res.booking.ref} for ${res.booking.slot} IST.`
          : slotChangedFrom
            ? `${slotChangedFrom} IST was just taken — added ${res.booking.ref} to waitlist.`
            : `Added ${res.booking.ref} to waitlist.`
      // Rotate the key after a confirmed response so an intentional second booking works normally.
      idemKeyRef.current = newIdemKey()
      announce(msg, slotChangedFrom ? 'err' : 'ok')
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Could not complete reservation.'
      setError(msg)
      announce(msg, 'err')
    } finally {
      inFlightRef.current = false
      setSubmitting(false)
    }
  }

  async function handleReserve(e: React.FormEvent) {
    e.preventDefault()
    if (inFlightRef.current) return
    if (!state || !earliest) {
      const msg = 'Choose a venue and arrival time first.'
      setError(msg)
      announce(msg, 'err')
      return
    }
    if (!state.slots.some((s) => s.time === earliest)) {
      const msg = 'Selected arrival time is outside current hours. Pick another window.'
      setError(msg)
      announce(msg, 'err')
      return
    }
    const existing = findActiveExistingBooking()
    if (existing) {
      setDuplicateModal(existing)
      announce(`Active pass ${existing.ref} found — choose an option.`)
      return
    }
    await submitReservation()
  }

  const winterModeBadge =
    state?.winter_mode === 'cold_wave' ? (
      <span className="badge badge-warn">
        <CloudSnow size={13} /> Cold Wave mode active (+5 min buffer)
      </span>
    ) : state?.winter_mode === 'winter_watch' ? (
      <span className="badge badge-info">
        <Thermometer size={13} /> Winter Watch active
      </span>
    ) : (
      <span className="badge badge-ok">
        <CheckCircle2 size={13} /> Normal winter mode
      </span>
    )

  const preferredIsOpen = Boolean(
    preferredSlot &&
      rec?.candidates.some((c) => c.time === preferredSlot && c.compatible),
  )
  const buttonTargetSlot = preferredIsOpen
    ? preferredSlot
    : rec?.recommended_slot || null

  return (
    <div className="stack-lg">
      {/* Editorial Hero */}
      <section className="hero">
        <div>
          <p className="eyebrow">
            <Sparkles size={14} /> {t.tagline}
          </p>
          <h1>
            {t.heroHeadline1}
            <br />
            {t.heroHeadline2}
          </h1>
          <p className="hero-body">{t.heroBody}</p>
          <div className="hero-actions">
            <a href="#booking-flow" className="btn btn-primary">
              {t.ctaReserve} <ArrowRight size={17} />
            </a>
            <button type="button" className="btn btn-secondary" onClick={() => onNavigate('demo')}>
              {t.ctaDemo}
            </button>
          </div>
          <div className="hero-foot-note">
            <span>
              <ShieldCheck size={15} /> Zero personal or medical data
            </span>
            <span>
              <Accessibility size={15} /> Protected accessible seating
            </span>
            <span>
              <Clock size={15} /> 15-minute windows (IST)
            </span>
          </div>
        </div>
        <div className="hero-art">
          <WinterWindowArtwork />
          <p className="hero-art-caption">
            Nobody should have to stand in the cold just to get their turn.
          </p>
        </div>
      </section>

      {/* Honest weather strip */}
      {weather && (
        <section className="weather-strip" aria-label="Local weather context">
          <div className="weather-main">
            <Thermometer size={26} color="#164E52" />
            <div>
              <div className="inline-row">
                {weather.available && weather.temperature_c !== null ? (
                  <>
                    <span className="weather-temp">{weather.temperature_c}°C</span>
                    <strong>
                      {weather.city} · {weather.condition}
                    </strong>
                    {weather.apparent_temperature_c !== null && (
                      <span className="badge badge-info">
                        Feels like {weather.apparent_temperature_c}°C
                      </span>
                    )}
                    {weather.wind_kmh !== null && (
                      <span className="small muted inline-row" style={{ gap: 4 }}>
                        <Wind size={13} /> {weather.wind_kmh} km/h
                      </span>
                    )}
                  </>
                ) : (
                  <strong>{weather.city} · Weather context unavailable</strong>
                )}
              </div>
              <p className="small muted">{weather.guidance}</p>
            </div>
          </div>
          <div className="small muted" style={{ textAlign: 'right' }}>
            <div>
              <strong>{weather.is_live ? 'Live data' : 'Fallback'}</strong> · {weather.source}
            </div>
            <div>
              {weather.updated_at ? `Updated ${formatIstTime(weather.updated_at)} IST · ` : ''}
              Not medical advice
            </div>
          </div>
        </section>
      )}

      {/* Real-time capacity metrics */}
      {state && (
        <section className="metrics-grid" aria-label="Live indoor waiting room summary">
          <div className="metric-card">
            <span className="metric-label">
              <CheckCircle2 size={14} /> {t.indoorFree}
            </span>
            <strong className="metric-value">{state.analytics.capacity.available}</strong>
            <span className="metric-sub">
              of {state.analytics.capacity.total} total ({state.analytics.capacity.utilization_pct}% full)
            </span>
          </div>
          <div className="metric-card">
            <span className="metric-label">
              <Accessibility size={14} /> {t.accessibleFree}
            </span>
            <strong className="metric-value">{state.analytics.capacity.accessible_free}</strong>
            <span className="metric-sub">
              of {state.analytics.capacity.accessible_total} protected seats
            </span>
          </div>
          <div className="metric-card">
            <span className="metric-label">
              <Users size={14} /> Companion spaces
            </span>
            <strong className="metric-value">{state.analytics.capacity.companion_free}</strong>
            <span className="metric-sub">
              of {state.analytics.capacity.companion_total} caregiver spaces
            </span>
          </div>
          <div className="metric-card">
            <span className="metric-label">
              <Clock size={14} /> {t.onWaitlist}
            </span>
            <strong className="metric-value">{state.analytics.queue.waiting}</strong>
            <span className="metric-sub">
              {state.analytics.queue.confirmed + state.analytics.queue.checked_in} active ·{' '}
              {state.analytics.lifecycle.total_promoted} promoted
            </span>
          </div>
        </section>
      )}

      {/* Step 1: Choose Venue */}
      <section id="booking-flow" ref={venueSectionRef} className="panel" style={{ scrollMarginTop: 84 }}>
        <div className="panel-header">
          <div>
            <h2>{t.step1Title}</h2>
            <p className="muted">
              Select a fictional Indian winter demonstration centre to view its indoor capacity.
            </p>
          </div>
          <div className="inline-row">
            {winterModeBadge}
            <span className="small muted" aria-live="off">
              {syncing
                ? 'Syncing live DB…'
                : lastSyncedAt
                  ? `Live DB sync · ${formatIstTime(lastSyncedAt)}`
                  : 'Connecting…'}
            </span>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              disabled={syncing}
              onClick={() => {
                onRefresh()
                announce('Live capacity synced from DynamoDB.')
              }}
            >
              <RefreshCw size={14} /> Refresh
            </button>
          </div>
        </div>

        <div className="venue-grid" role="radiogroup" aria-label="Choose demonstration venue">
          {venues.map((v) => {
            const active = v.id === selectedVenueId
            return (
              <button
                key={v.id}
                type="button"
                className={`venue-card ${active ? 'selected' : ''}`}
                role="radio"
                aria-checked={active}
                onClick={() => onSelectVenue(v.id)}
              >
                <div className="space-between" style={{ width: '100%' }}>
                  <span className="venue-card-title">{v.name}</span>
                  <span className="badge badge-neutral">Demo</span>
                </div>
                <span className="venue-card-meta">
                  <MapPin size={12} style={{ verticalAlign: -1 }} /> {v.city}, {v.state} · {v.category}
                </span>
                <span className="small muted">{v.indoor_seating_note}</span>
              </button>
            )
          })}
        </div>
      </section>

      {/* Step 2 & 3: Find window + Confirm | Live timeline */}
      {state && (
        <div className="grid-booking">
          <section className="panel stack-md">
            <div>
              <h2>{t.step2Title}</h2>
              <p className="muted">{t.step3Title}</p>
            </div>

            {!state.is_open && (
              <div className="alert alert-warn" role="alert">
                <Info size={18} />
                <div>
                  <strong>Reservations paused.</strong>{' '}
                  {state.closed_reason || 'The coordinator temporarily paused new indoor reservations.'}
                </div>
              </div>
            )}

            <form className="stack-md" onSubmit={handleReserve}>
              <div className="grid-2">
                <div className="field">
                  <label htmlFor="earliest-select">{t.earliestLabel}</label>
                  <select
                    id="earliest-select"
                    className="select"
                    value={earliest}
                    onChange={(e) => {
                      setEarliest(e.target.value)
                      setPreferredSlot(null)
                    }}
                  >
                    {state.slots.map((s) => (
                      <option key={s.time} value={s.time}>
                        {s.time} IST
                      </option>
                    ))}
                  </select>
                </div>

                <div className="field">
                  <label htmlFor="travel-buffer">{t.travelBuffer}</label>
                  <select
                    id="travel-buffer"
                    className="select"
                    value={travelBuffer}
                    onChange={(e) => setTravelBuffer(Number(e.target.value))}
                  >
                    <option value={5}>5 minutes</option>
                    <option value={10}>10 minutes</option>
                    <option value={15}>15 minutes</option>
                    <option value={20}>20 minutes</option>
                    <option value={30}>30 minutes</option>
                  </select>
                </div>
              </div>

              <fieldset className="clean">
                <legend>{t.seatTypeLabel}</legend>
                <div className="choice-list">
                  {(
                    [
                      ['accessible', t.accessibleSeat, t.accessibleDesc],
                      ['standard', t.standardSeat, t.standardDesc],
                      ['companion', t.companionSeat, t.companionDesc],
                    ] as const
                  ).map(([val, title, desc]) => (
                    <label
                      key={val}
                      className={`choice-card ${seatType === val ? 'selected' : ''}`}
                    >
                      <input
                        type="radio"
                        name="seatType"
                        value={val}
                        checked={seatType === val}
                        onChange={() => {
                          setSeatType(val)
                          if (val !== 'accessible') setWithCompanion(false)
                        }}
                      />
                      <span>
                        <span className="choice-title">{title}</span>
                        <span className="choice-desc">{desc}</span>
                      </span>
                    </label>
                  ))}
                </div>
              </fieldset>

              {seatType === 'accessible' && (
                <label className="checkbox-row">
                  <input
                    type="checkbox"
                    checked={withCompanion}
                    onChange={(e) => setWithCompanion(e.target.checked)}
                  />
                  <span>{t.addCompanion}</span>
                </label>
              )}

              <label className="checkbox-row">
                <input
                  type="checkbox"
                  checked={bookedBy === 'caregiver'}
                  onChange={(e) => setBookedBy(e.target.checked ? 'caregiver' : 'self')}
                />
                <span>{t.caregiverToggle}</span>
              </label>

              {/* Explainable Recommendation Callout */}
              <div
                className={`rec-box ${rec && !rec.recommended_slot ? 'empty' : ''}`}
                role="status"
                aria-live="polite"
              >
                <div className="rec-title">
                  <Sparkles size={16} color="#8E5710" />
                  {loadingRec
                    ? 'Calculating best indoor window…'
                    : rec?.recommended_slot
                      ? `Recommended window: ${rec.recommended_slot} IST`
                      : 'All compatible windows currently full'}
                </div>
                <p className="rec-explanation">
                  {rec?.explanation || 'Choose an arrival time to see our transparent window recommendation.'}
                </p>
                {preferredSlot && (
                  <p className="small muted mt-1">
                    Custom slot selected: <strong>{preferredSlot} IST</strong>.{' '}
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      style={{ minHeight: 28, padding: '0 8px' }}
                      onClick={() => setPreferredSlot(null)}
                    >
                      Use recommendation
                    </button>
                  </p>
                )}
              </div>

              {error && (
                <div className="alert alert-err" role="alert">
                  <Info size={16} />
                  <span>{error}</span>
                </div>
              )}

              <button
                type="submit"
                className="btn btn-primary btn-block"
                disabled={submitting || !state.is_open}
              >
                {submitting
                  ? 'Checking live DB & saving…'
                  : buttonTargetSlot
                    ? `${t.confirmSeat} (${buttonTargetSlot} IST)`
                    : t.joinWaitlist}
                <ArrowRight size={17} />
              </button>

              <p className="small muted">
                <ShieldCheck size={13} style={{ verticalAlign: -2 }} /> {t.noPersonalData}
              </p>
            </form>

            {confirmation && (
              <div ref={confirmRef} className="stack-sm mt-1" style={{ scrollMarginTop: 88 }}>
                <div
                  className={`alert ${
                    confirmation.slotChangedFrom || confirmation.booking.status !== 'confirmed'
                      ? 'alert-warn'
                      : 'alert-ok'
                  }`}
                >
                  <CheckCircle2 size={18} />
                  <div>
                    <strong>
                      {confirmation.booking.status === 'confirmed'
                        ? confirmation.slotChangedFrom
                          ? `${confirmation.slotChangedFrom} IST was just taken — confirmed at ${confirmation.booking.slot} IST instead`
                          : `Indoor seat confirmed at ${confirmation.booking.slot} IST`
                        : confirmation.slotChangedFrom
                          ? `${confirmation.slotChangedFrom} IST was just taken — added to waiting list`
                          : 'Added to automatic waiting list'}
                    </strong>
                    <div className="small">
                      Synced with live DynamoDB at v{confirmation.version}
                      {confirmation.conflicts > 0
                        ? ` (resolved ${confirmation.conflicts} concurrent write conflict${confirmation.conflicts > 1 ? 's' : ''})`
                        : ''}
                      . Saved automatically to <strong>My Pass</strong> on this device.
                    </div>
                  </div>
                </div>
                <PassTicket
                  booking={confirmation.booking}
                  venueName={state.venue.name}
                  manageKey={confirmation.manageKey}
                  instructions={state.arrival_instructions}
                  downloadLabel={t.downloadTicket}
                  onNotify={(m) => announce(m, 'ok')}
                />
              </div>
            )}
          </section>

          {/* Morning Capacity Timeline */}
          <section className="panel stack-md">
            <div className="panel-header" style={{ marginBottom: 0 }}>
              <div>
                <h2>Morning indoor capacity</h2>
                <p className="muted">
                  Click any open window to prefer it. Protected accessible seats are tracked separately.
                </p>
              </div>
            </div>

            <div className="slot-list">
              {state.slots.map((sl) => {
                const isRec = rec?.recommended_slot === sl.time
                const isSel = preferredSlot === sl.time
                const stdEff = Math.max(0, sl.standard_total - sl.unavailable_standard)
                const accEff = Math.max(0, sl.accessible_total - sl.unavailable_accessible)
                const compEff = Math.max(0, sl.companion_total - sl.unavailable_companion)

                return (
                  <button
                    key={sl.time}
                    type="button"
                    className={`slot-row ${isRec && !isSel ? 'recommended' : ''} ${isSel ? 'selected-slot' : ''}`}
                    style={{ textAlign: 'left', cursor: 'pointer', width: '100%' }}
                    onClick={() => {
                      if (sl.time >= earliest) {
                        setPreferredSlot(sl.time)
                      } else {
                        setEarliest(sl.time)
                        setPreferredSlot(sl.time)
                      }
                      announce(`Selected ${sl.time} IST window.`)
                    }}
                  >
                    <div>
                      <div className="slot-time">{sl.time}</div>
                      {isRec && <span className="badge badge-warn">Best</span>}
                      {isSel && !isRec && <span className="badge badge-ok">Selected</span>}
                    </div>
                    <div>
                      <div className="bar-row">
                        <span>Standard</span>
                        <div className="bar-track">
                          <div
                            className="bar-fill"
                            style={{ width: `${stdEff ? Math.min(100, (100 * sl.used.standard) / stdEff) : 100}%` }}
                          />
                        </div>
                        <span style={{ textAlign: 'right' }}>
                          {sl.remaining.standard}/{stdEff} free
                        </span>
                      </div>
                      <div className="bar-row">
                        <span>Accessible</span>
                        <div className="bar-track">
                          <div
                            className="bar-fill accessible"
                            style={{ width: `${accEff ? Math.min(100, (100 * sl.used.accessible) / accEff) : 100}%` }}
                          />
                        </div>
                        <span style={{ textAlign: 'right' }}>
                          {sl.remaining.accessible}/{accEff} free
                        </span>
                      </div>
                      <div className="bar-row" style={{ marginBottom: 0 }}>
                        <span>Companion</span>
                        <div className="bar-track">
                          <div
                            className="bar-fill companion"
                            style={{ width: `${compEff ? Math.min(100, (100 * sl.used.companion) / compEff) : 100}%` }}
                          />
                        </div>
                        <span style={{ textAlign: 'right' }}>
                          {sl.remaining.companion}/{compEff} free
                        </span>
                      </div>
                    </div>
                  </button>
                )
              })}
            </div>

            <div className="panel-muted small">
              <strong>Arrival guidance ({state.venue.short_name}):</strong> {state.arrival_instructions}
            </div>
          </section>
        </div>
      )}

      {duplicateModal && (
        <div
          className="modal-backdrop no-print"
          role="presentation"
          onClick={() => setDuplicateModal(null)}
        >
          <div
            className="modal-card"
            role="dialog"
            aria-modal="true"
            aria-labelledby="dup-modal-title"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="space-between">
              <h3 id="dup-modal-title">You already have an active pass</h3>
              <button
                type="button"
                className="modal-close"
                aria-label="Close dialog"
                onClick={() => setDuplicateModal(null)}
              >
                <X size={18} />
              </button>
            </div>
            <p className="muted">
              Active reservation <strong className="mono">{duplicateModal.ref}</strong> at{' '}
              <strong>{duplicateModal.venueName}</strong> (
              {duplicateModal.slot ? `${duplicateModal.slot} IST` : 'Waiting list'}). We didn&apos;t
              create a duplicate booking. What would you like to do?
            </p>
            <div className="modal-actions">
              <button
                type="button"
                className="btn btn-primary btn-block"
                onClick={() => {
                  setDuplicateModal(null)
                  announce('Opened My Pass to change time or manage.')
                  onNavigate('pass')
                }}
              >
                <CalendarClock size={16} /> Change time / manage pass
              </button>
              <button
                type="button"
                className="btn btn-secondary btn-block"
                onClick={() => {
                  setDuplicateModal(null)
                  venueSectionRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
                  announce('Choose a different service centre.')
                }}
              >
                <MapPin size={16} /> Change location
              </button>
              <button
                type="button"
                className="btn btn-amber btn-block"
                onClick={() => {
                  setDuplicateModal(null)
                  void submitReservation()
                }}
              >
                <Plus size={16} /> Book another seat anyway
              </button>
              <button
                type="button"
                className="btn btn-secondary btn-block"
                onClick={() => {
                  setDuplicateModal(null)
                  announce('Kept your existing reservation.')
                }}
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
