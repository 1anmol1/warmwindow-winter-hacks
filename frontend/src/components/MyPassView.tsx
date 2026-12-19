import { useEffect, useRef, useState } from 'react'
import { CalendarClock, CheckCircle2, Info, Search, Trash2, XCircle } from 'lucide-react'
import {
  api,
  loadSavedPasses,
  removeSavedPassLocal,
  savePassLocal,
  scrollToOnMobile,
  updatePassStatusLocal,
} from '../lib/api'
import { COPY } from '../lib/i18n'
import type { Booking, Language, SavedPass, VenueMeta, VenueStateView } from '../types'
import { PassTicket, StatusBadge } from './PassTicket'

interface MyPassViewProps {
  lang: Language
  venues: VenueMeta[]
  selectedVenueId: string
  state: VenueStateView | null
  onStateChange: (s: VenueStateView) => void
  announce: (msg: string, kind?: 'ok' | 'err') => void
}

export function MyPassView({
  lang,
  venues,
  selectedVenueId,
  state,
  onStateChange,
  announce,
}: MyPassViewProps) {
  const t = COPY[lang]
  const [savedPasses, setSavedPasses] = useState<SavedPass[]>(loadSavedPasses())
  const [lookupRef, setLookupRef] = useState('')
  const [lookupKey, setLookupKey] = useState('')
  const [lookupVenue, setLookupVenue] = useState(selectedVenueId)
  const [activePass, setActivePass] = useState<{
    booking: Booking
    venueName: string
    venueId: string
    dateIst: string
    availableSlots: string[]
    instructions: string
    waitPosition: number | null
    visitorToken: string
    manageKey?: string | null
  } | null>(null)
  const [newEarliest, setNewEarliest] = useState('10:00')
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState<{ type: 'ok' | 'err' | 'warn'; text: string } | null>(null)
  const activePassRef = useRef<HTMLElement | null>(null)
  const msgRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    if (activePass) scrollToOnMobile(activePassRef.current)
  }, [activePass?.booking.ref])

  useEffect(() => {
    if (msg && msg.type === 'err') scrollToOnMobile(msgRef.current)
  }, [msg])

  const slotOptions = activePass?.availableSlots?.length
    ? activePass.availableSlots
    : state?.slots.map((s) => s.time) || ['09:00', '09:15', '09:30', '09:45', '10:00', '10:15', '10:30', '10:45', '11:00', '11:15']

  useEffect(() => {
    setSavedPasses(loadSavedPasses())
  }, [state])

  // Always keep newEarliest synced to a valid slot inside the booking's actual DB partition.
  useEffect(() => {
    if (!slotOptions.length) return
    if (!slotOptions.includes(newEarliest)) {
      const preferred =
        (activePass?.booking.slot && slotOptions.includes(activePass.booking.slot)
          ? activePass.booking.slot
          : null) || slotOptions[0]
      setNewEarliest(preferred)
    }
  }, [activePass?.booking.ref, slotOptions.join(',')])

  async function doLookup(
    venueId: string,
    ref: string,
    manageKey?: string | null,
    visitorToken?: string,
    dateIst?: string,
  ) {
    setMsg(null)
    setBusy(true)
    const refNorm = ref.trim().toUpperCase()
    try {
      const res = await api.lookupReservation(venueId, {
        ref: refNorm,
        manage_key: manageKey || undefined,
        visitor_token: visitorToken,
        date_ist: dateIst,
      })
      const returnedSlots = res.available_slots?.length
        ? res.available_slots
        : state?.slots.map((s) => s.time) || []
      setActivePass({
        booking: res.booking,
        venueName: res.venue.name,
        venueId: res.venue.id,
        dateIst: res.date_ist,
        availableSlots: returnedSlots,
        instructions: res.arrival_instructions,
        waitPosition: res.wait_position_in_category,
        visitorToken: res.visitor_token,
        manageKey,
      })
      if (returnedSlots.length) {
        setNewEarliest(
          (res.booking.slot && returnedSlots.includes(res.booking.slot) ? res.booking.slot : null) ||
            returnedSlots[0],
        )
      }
      savePassLocal({
        ref: res.booking.ref,
        venue_id: res.venue.id,
        venue_name: res.venue.name,
        date_ist: res.date_ist,
        manage_key: manageKey,
        visitor_token: res.visitor_token,
        slot: res.booking.slot,
        seat_type: res.booking.seat_type,
        with_companion: res.booking.with_companion,
        status: res.booking.status,
        earliest_arrival: res.booking.earliest_arrival,
        created_at: res.booking.created_at,
      })
      setSavedPasses(loadSavedPasses())
      setMsg({ type: 'ok', text: `Loaded live status for ${res.booking.ref}.` })
      announce(`Loaded pass ${res.booking.ref}.`)
    } catch (err) {
      const text = err instanceof Error ? err.message : 'Lookup failed.'
      setMsg({ type: 'err', text })
      announce(text, 'err')
    } finally {
      setBusy(false)
    }
  }

  async function handleFormLookup(e: React.FormEvent) {
    e.preventDefault()
    const refNorm = lookupRef.trim().toUpperCase()
    if (!refNorm) {
      const text = 'Enter your WW- reservation reference first.'
      setMsg({ type: 'err', text })
      announce(text, 'err')
      return
    }
    const saved = savedPasses.find((p) => p.ref === refNorm)
    const targetVenue = saved?.venue_id || lookupVenue
    const keyToUse = lookupKey.trim() || saved?.manage_key || undefined
    const tokenToUse = saved?.visitor_token
    if (!keyToUse && !tokenToUse) {
      const text = 'Paste the manage key from your confirmation to open this pass.'
      setMsg({ type: 'err', text })
      announce(text, 'err')
      return
    }
    await doLookup(targetVenue, refNorm, keyToUse, tokenToUse, saved?.date_ist)
  }

  async function handleCancel() {
    if (!activePass) return
    setBusy(true)
    setMsg(null)
    try {
      const res = await api.cancelReservation({
        venue_id: activePass.venueId,
        ref: activePass.booking.ref,
        visitor_token: activePass.visitorToken,
        manage_key: activePass.manageKey || undefined,
        date_ist: activePass.dateIst,
      })
      if (activePass.venueId === selectedVenueId) onStateChange(res.state)
      setActivePass({ ...activePass, booking: res.booking, waitPosition: null })
      updatePassStatusLocal(res.booking.ref, res.booking.status, res.booking.slot)
      setSavedPasses(loadSavedPasses())
      const promotedText =
        res.promoted.length > 0
          ? ` Automatically promoted ${res.promoted.map((p) => `${p.ref} → ${p.slot} IST`).join(', ')}.`
          : ''
      setMsg({ type: 'ok', text: `Reservation released.${promotedText}` })
      announce(`Cancelled ${res.booking.ref}.${promotedText}`)
    } catch (err) {
      setMsg({ type: 'err', text: err instanceof Error ? err.message : 'Cancel failed.' })
    } finally {
      setBusy(false)
    }
  }

  async function handleCheckIn() {
    if (!activePass) return
    setBusy(true)
    setMsg(null)
    try {
      const res = await api.checkInReservation({
        venue_id: activePass.venueId,
        ref: activePass.booking.ref,
        visitor_token: activePass.visitorToken,
        manage_key: activePass.manageKey || undefined,
        date_ist: activePass.dateIst,
      })
      if (activePass.venueId === selectedVenueId) onStateChange(res.state)
      setActivePass({ ...activePass, booking: res.booking })
      updatePassStatusLocal(res.booking.ref, res.booking.status, res.booking.slot)
      setSavedPasses(loadSavedPasses())
      setMsg({ type: 'ok', text: `Checked in! Please wait inside the warm lobby.` })
      announce(`Checked in ${res.booking.ref}.`)
    } catch (err) {
      setMsg({ type: 'err', text: err instanceof Error ? err.message : 'Check-in failed.' })
    } finally {
      setBusy(false)
    }
  }

  async function handleReschedule() {
    if (!activePass) return
    const target = slotOptions.includes(newEarliest) ? newEarliest : slotOptions[0]
    if (!target) {
      const text = 'No valid arrival windows available for this pass.'
      setMsg({ type: 'err', text })
      announce(text, 'err')
      return
    }
    setBusy(true)
    setMsg(null)
    try {
      const res = await api.rescheduleReservation({
        venue_id: activePass.venueId,
        ref: activePass.booking.ref,
        new_earliest_arrival: target,
        visitor_token: activePass.visitorToken,
        manage_key: activePass.manageKey || undefined,
        date_ist: activePass.dateIst,
      })
      if (activePass.venueId === selectedVenueId) onStateChange(res.state)
      const nextSlots = res.available_slots?.length ? res.available_slots : activePass.availableSlots
      setActivePass({ ...activePass, booking: res.booking, availableSlots: nextSlots })
      updatePassStatusLocal(res.booking.ref, res.booking.status, res.booking.slot)
      savePassLocal({
        ref: res.booking.ref,
        venue_id: activePass.venueId,
        venue_name: activePass.venueName,
        date_ist: res.date_ist || activePass.dateIst,
        manage_key: activePass.manageKey,
        visitor_token: activePass.visitorToken,
        slot: res.booking.slot,
        seat_type: res.booking.seat_type,
        with_companion: res.booking.with_companion,
        status: res.booking.status,
        earliest_arrival: res.booking.earliest_arrival,
        created_at: res.booking.created_at,
      })
      setSavedPasses(loadSavedPasses())
      setMsg({
        type: 'ok',
        text:
          res.booking.status === 'confirmed'
            ? `Rescheduled to ${res.booking.slot} IST.`
            : `No seat free at ${target} IST — moved to waitlist.`,
      })
      announce(
        res.booking.status === 'confirmed'
          ? `Moved ${res.booking.ref} to ${res.booking.slot} IST.`
          : `Moved ${res.booking.ref} to waitlist.`,
      )
    } catch (err) {
      const text = err instanceof Error ? err.message : 'Reschedule failed.'
      setMsg({ type: 'err', text })
      announce(text, 'err')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="stack-lg mt-2">
      <div className="grid-2">
        <section className="panel stack-md">
          <div>
            <h2>{t.lookupTitle}</h2>
            <p className="muted">
              Only the reference holder with the signed device token or manage key can view and modify a pass.
            </p>
          </div>
          <form className="stack-sm" onSubmit={handleFormLookup} noValidate>
            <div className="field">
              <label htmlFor="lookup-venue">Venue</label>
              <select
                id="lookup-venue"
                className="select"
                value={lookupVenue}
                onChange={(e) => setLookupVenue(e.target.value)}
              >
                {venues.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.name} ({v.city})
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="lookup-ref">Reservation reference</label>
              <input
                id="lookup-ref"
                className="input mono"
                placeholder="WW-XXXXXXXX"
                value={lookupRef}
                onChange={(e) => setLookupRef(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="lookup-key">Manage key (optional if saved on this device)</label>
              <input
                id="lookup-key"
                className="input mono"
                placeholder="Paste manage key"
                value={lookupKey}
                onChange={(e) => setLookupKey(e.target.value)}
              />
            </div>
            <button type="submit" className="btn btn-primary" disabled={busy}>
              <Search size={16} /> Find my pass
            </button>
          </form>
        </section>

        <section className="panel stack-md">
          <div>
            <h2>Saved on this device</h2>
            <p className="muted">
              Quick offline-friendly references stored only in your browser&apos;s local storage.
            </p>
          </div>
          {savedPasses.length === 0 ? (
            <div className="panel-muted muted">
              No passes saved yet. Reserve an indoor waiting seat on the <strong>Reserve</strong> tab to get your anonymous QR pass.
            </div>
          ) : (
            <div className="stack-sm">
              {savedPasses.map((p) => (
                <div
                  key={p.ref}
                  className="panel-muted space-between"
                  style={{ padding: '0.75rem 0.9rem' }}
                >
                  <div>
                    <div className="inline-row">
                      <span className="mono">{p.ref}</span>
                      <StatusBadge status={p.status} />
                    </div>
                    <div className="small muted">
                      {p.venue_name} · {p.slot ? `${p.slot} IST` : `Waitlist (${p.earliest_arrival}+)`} · {p.seat_type}
                    </div>
                  </div>
                  <div className="inline-row" style={{ gap: 6 }}>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => doLookup(p.venue_id, p.ref, p.manage_key, p.visitor_token, p.date_ist)}
                      disabled={busy}
                    >
                      Manage
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      aria-label={`Remove saved pass ${p.ref} from this device`}
                      title="Remove from device list"
                      onClick={() => {
                        removeSavedPassLocal(p.ref)
                        setSavedPasses(loadSavedPasses())
                        if (activePass?.booking.ref === p.ref) setActivePass(null)
                        announce(`Removed ${p.ref} from device list.`)
                      }}
                      disabled={busy}
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      {msg && (
        <div
          ref={msgRef}
          style={{ scrollMarginTop: 88 }}
          className={`alert ${msg.type === 'ok' ? 'alert-ok' : msg.type === 'err' ? 'alert-err' : 'alert-warn'}`}
          role="status"
        >
          <Info size={17} />
          <span>{msg.text}</span>
        </div>
      )}

      {activePass && (
        <section ref={activePassRef} className="panel stack-md" style={{ scrollMarginTop: 88 }}>
          <PassTicket
            booking={activePass.booking}
            venueName={activePass.venueName}
            instructions={activePass.instructions}
            downloadLabel={t.downloadTicket}
            onNotify={(m) => announce(m, 'ok')}
          />

          {activePass.booking.status === 'waiting' && (
            <div className="alert alert-warn">
              <Info size={17} />
              <span>
                You are currently on the waiting list
                {activePass.waitPosition ? ` (position #${activePass.waitPosition} in ${activePass.booking.seat_type})` : ''}.
                If a compatible seat is released or expires, WarmWindow automatically promotes eligible waiting visitors in FIFO order.
              </span>
            </div>
          )}

          <div className="pass-actions">
            {activePass.booking.status === 'confirmed' && (
              <button type="button" className="btn btn-primary" disabled={busy} onClick={handleCheckIn}>
                <CheckCircle2 size={16} /> {t.checkInBtn}
              </button>
            )}

            {(activePass.booking.status === 'confirmed' || activePass.booking.status === 'waiting') && (
              <>
                <div className="reschedule-row">
                  <select
                    aria-label="New earliest arrival window"
                    className="select"
                    value={newEarliest}
                    onChange={(e) => setNewEarliest(e.target.value)}
                  >
                    {slotOptions.map((tm) => (
                      <option key={tm} value={tm}>
                        {tm} IST
                      </option>
                    ))}
                  </select>
                  <button type="button" className="btn btn-secondary" disabled={busy} onClick={handleReschedule}>
                    <CalendarClock size={16} /> {t.rescheduleBtn}
                  </button>
                </div>

                <button type="button" className="btn btn-danger" disabled={busy} onClick={handleCancel}>
                  <XCircle size={16} /> {t.cancelBtn}
                </button>
              </>
            )}
          </div>
        </section>
      )}
    </div>
  )
}
