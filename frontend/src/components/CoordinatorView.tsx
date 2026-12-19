import { useEffect, useRef, useState } from 'react'
import {
  CheckCircle2,
  CloudSnow,
  Lock,
  LogOut,
  Printer,
  RefreshCw,
  ShieldCheck,
  Sliders,
} from 'lucide-react'
import { api, formatIstTime, getCoordinatorToken, scrollToOnMobile, setCoordinatorToken } from '../lib/api'
import type { AuditItem, Booking, VenueMode, VenueStateView } from '../types'
import { StatusBadge } from './PassTicket'

interface CoordinatorViewProps {
  venueId: string
  state: VenueStateView | null
  passcodeConfigured: boolean
  onStateChange: (s: VenueStateView) => void
  onRefresh: () => void
  announce: (msg: string, kind?: 'ok' | 'err') => void
}

export function CoordinatorView({
  venueId,
  state,
  passcodeConfigured,
  onStateChange,
  onRefresh,
  announce,
}: CoordinatorViewProps) {
  const [authed, setAuthed] = useState(Boolean(getCoordinatorToken()))
  const [passcode, setPasscode] = useState('')
  const [authNote, setAuthNote] = useState<string | null>(null)
  const [filterStatus, setFilterStatus] = useState<string>('all')
  const [searchTerm, setSearchTerm] = useState('')
  const [auditItems, setAuditItems] = useState<AuditItem[]>([])
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null)
  const msgRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    if (msg) scrollToOnMobile(msgRef.current)
  }, [msg])

  // Editable venue settings
  const [instructions, setInstructions] = useState(state?.arrival_instructions || '')
  const [grace, setGrace] = useState(state?.grace_period_minutes || 15)
  const [startHour, setStartHour] = useState(9)
  const [endHour, setEndHour] = useState(12)

  // Simulated impact estimator inputs (strictly labelled as illustrative simulation)
  const [simVisitors, setSimVisitors] = useState(40)
  const [simAvgSavedMin, setSimAvgSavedMin] = useState(18)

  useEffect(() => {
    if (state) {
      setInstructions(state.arrival_instructions)
      setGrace(state.grace_period_minutes)
    }
  }, [state?.venue.id, state?.arrival_instructions, state?.grace_period_minutes])

  useEffect(() => {
    if (authed) {
      loadAudit()
    }
  }, [authed, venueId])

  async function loadAudit() {
    try {
      const res = await api.coordinatorAudit(venueId)
      setAuditItems(res.audit_items)
    } catch {
      setAuditItems([])
    }
  }

  async function login(mode: 'demo_session' | 'passcode') {
    if (mode === 'passcode' && !passcode.trim()) {
      const text = 'Enter the coordinator passcode first.'
      setMsg({ type: 'err', text })
      announce(text, 'err')
      return
    }
    setBusy(true)
    setMsg(null)
    try {
      const res = await api.coordinatorLogin(mode, mode === 'passcode' ? passcode.trim() : undefined)
      setCoordinatorToken(res.token)
      setAuthed(true)
      setAuthNote(res.note || 'Authenticated as coordinator.')
      announce('Coordinator access granted.')
    } catch (err) {
      setMsg({ type: 'err', text: err instanceof Error ? err.message : 'Login failed.' })
    } finally {
      setBusy(false)
    }
  }

  function logout() {
    setCoordinatorToken(null)
    setAuthed(false)
    setAuthNote(null)
    setAuditItems([])
    announce('Signed out of Coordinator.')
  }

  async function runAction(ref: string, action: 'check_in' | 'complete' | 'cancel' | 'no_show' | 'expire') {
    setBusy(true)
    setMsg(null)
    try {
      const res = await api.coordinatorAction({ venue_id: venueId, ref, action })
      onStateChange(res.state)
      const promo =
        res.promoted.length > 0
          ? ` Auto-promoted: ${res.promoted.map((p) => `${p.ref}→${p.slot}`).join(', ')}.`
          : ''
      setMsg({ type: 'ok', text: `${ref} updated (${action.replace('_', ' ')}).${promo}` })
      announce(
        res.promoted.length > 0
          ? `${ref} ${action.replace('_', ' ')}; promoted ${res.promoted[0].ref}.`
          : `${ref} marked ${action.replace('_', ' ')}.`,
      )
      loadAudit()
    } catch (err) {
      const text = err instanceof Error ? err.message : 'Action failed.'
      if (text.toLowerCase().includes('authorization')) setAuthed(false)
      setMsg({ type: 'err', text })
      announce(text, 'err')
    } finally {
      setBusy(false)
    }
  }

  async function setWinterMode(mode: VenueMode) {
    setBusy(true)
    setMsg(null)
    try {
      const res = await api.coordinatorVenue({ venue_id: venueId, winter_mode: mode })
      onStateChange(res.state)
      setMsg({ type: 'ok', text: `Winter mode updated to ${mode.replace('_', ' ')}.` })
      announce(`Winter mode: ${mode.replace('_', ' ')}.`)
      loadAudit()
    } catch (err) {
      const text = err instanceof Error ? err.message : 'Update failed.'
      setMsg({ type: 'err', text })
      announce(text, 'err')
    } finally {
      setBusy(false)
    }
  }

  async function toggleOpen(isOpen: boolean) {
    setBusy(true)
    setMsg(null)
    try {
      const res = await api.coordinatorVenue({
        venue_id: venueId,
        is_open: isOpen,
        closed_reason: isOpen ? '' : 'Temporary indoor room reset (demo coordinator hold)',
      })
      onStateChange(res.state)
      setMsg({ type: 'ok', text: isOpen ? 'Venue reopened.' : 'Venue paused for new bookings.' })
      announce(isOpen ? 'Venue reopened.' : 'Venue paused.')
    } catch (err) {
      const text = err instanceof Error ? err.message : 'Update failed.'
      setMsg({ type: 'err', text })
      announce(text, 'err')
    } finally {
      setBusy(false)
    }
  }

  async function saveInstructions() {
    if (instructions.trim().length < 4) {
      const text = 'Enter at least 4 characters for arrival instructions.'
      setMsg({ type: 'err', text })
      announce(text, 'err')
      return
    }
    if (!Number.isFinite(grace) || grace < 5 || grace > 60) {
      const text = 'Grace period must be between 5 and 60 minutes.'
      setMsg({ type: 'err', text })
      announce(text, 'err')
      return
    }
    setBusy(true)
    setMsg(null)
    try {
      const res = await api.coordinatorVenue({
        venue_id: venueId,
        arrival_instructions: instructions.trim(),
        grace_period_minutes: grace,
      })
      onStateChange(res.state)
      setMsg({ type: 'ok', text: 'Arrival instructions and grace period saved.' })
      announce('Arrival instructions saved.')
    } catch (err) {
      const text = err instanceof Error ? err.message : 'Could not save settings.'
      setMsg({ type: 'err', text })
      announce(text, 'err')
    } finally {
      setBusy(false)
    }
  }

  async function applyHours() {
    if (endHour <= startHour) {
      const text = 'Closing hour must be after opening hour.'
      setMsg({ type: 'err', text })
      announce(text, 'err')
      return
    }
    setBusy(true)
    setMsg(null)
    try {
      const res = await api.coordinatorHours(venueId, startHour, endHour)
      onStateChange(res.state)
      setMsg({ type: 'ok', text: `Operating hours updated to ${startHour}:00–${endHour}:00 IST.` })
      announce(`Hours set to ${startHour}:00–${endHour}:00 IST.`)
    } catch (err) {
      const text = err instanceof Error ? err.message : 'Could not update hours.'
      setMsg({ type: 'err', text })
      announce(text, 'err')
    } finally {
      setBusy(false)
    }
  }

  async function adjustSeatHold(slotTime: string, delta: number, category: 'standard' | 'accessible') {
    if (!state) return
    const slot = state.slots.find((s) => s.time === slotTime)
    if (!slot) return
    setBusy(true)
    setMsg(null)
    try {
      const payload =
        category === 'standard'
          ? {
              venue_id: venueId,
              slot_time: slotTime,
              unavailable_standard: Math.max(0, Math.min(slot.standard_total, slot.unavailable_standard + delta)),
            }
          : {
              venue_id: venueId,
              slot_time: slotTime,
              unavailable_accessible: Math.max(
                0,
                Math.min(slot.accessible_total, slot.unavailable_accessible + delta),
              ),
            }
      const res = await api.coordinatorSlot(payload)
      onStateChange(res.state)
      setMsg({ type: 'ok', text: `Updated maintenance hold for ${slotTime} IST (${category}).` })
      announce(`Seat hold updated (${slotTime} IST).`)
    } catch (err) {
      const text = err instanceof Error ? err.message : 'Hold update blocked.'
      setMsg({ type: 'err', text })
      announce(text, 'err')
    } finally {
      setBusy(false)
    }
  }

  if (!authed) {
    return (
      <section className="panel stack-md mt-2" style={{ maxWidth: 640, marginInline: 'auto' }}>
        <div className="eyebrow">
          <Lock size={14} /> Protected Coordinator Console
        </div>
        <h2>Sign in to manage this venue</h2>
        <p className="muted">
          Coordinator endpoints verify a signed HMAC role token server-side so public visitors cannot alter capacity or release other people&apos;s seats by calling an API URL.
        </p>

        {msg && (
          <div className={`alert ${msg.type === 'err' ? 'alert-err' : 'alert-ok'}`} role="alert">
            {msg.text}
          </div>
        )}

        <div className="panel-muted stack-sm">
          <strong>For judges &amp; demo exploration (isolated sandbox):</strong>
          <p className="small muted">
            Issues a signed coordinator token restricted <em>strictly</em> to your own isolated browser session partition.
          </p>
          <button
            type="button"
            className="btn btn-primary"
            disabled={busy}
            onClick={() => login('demo_session')}
          >
            <ShieldCheck size={16} /> Enter Demo Coordinator Mode
          </button>
        </div>

        {passcodeConfigured && (
          <div className="stack-sm">
            <label htmlFor="coord-pass" className="small" style={{ fontWeight: 600 }}>
              Global coordinator passcode
            </label>
            <div className="inline-row">
              <input
                id="coord-pass"
                type="password"
                className="input"
                style={{ maxWidth: 260 }}
                value={passcode}
                onChange={(e) => setPasscode(e.target.value)}
                placeholder="Enter passcode"
              />
              <button
                type="button"
                className="btn btn-secondary"
                disabled={busy || !passcode}
                onClick={() => login('passcode')}
              >
                Unlock
              </button>
            </div>
          </div>
        )}
      </section>
    )
  }

  const filteredBookings: Booking[] = (state?.bookings || []).filter((b) => {
    if (filterStatus !== 'all' && b.status !== filterStatus) return false
    if (searchTerm.trim() && !b.ref.toLowerCase().includes(searchTerm.trim().toLowerCase())) return false
    return true
  })

  return (
    <div className="stack-lg mt-2">
      {/* Header bar */}
      <section className="panel">
        <div className="space-between">
          <div>
            <p className="eyebrow">
              <Sliders size={14} /> Coordinator Console · {state?.venue.name}
            </p>
            <h2>Indoor waiting operations</h2>
            {authNote && <p className="small muted">{authNote}</p>}
          </div>
          <div className="inline-row no-print">
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => {
                announce('Opening coordinator print sheet.')
                window.print()
              }}
            >
              <Printer size={14} /> Print sheet
            </button>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => {
                onRefresh()
                announce('Queue refreshed.')
              }}
            >
              <RefreshCw size={14} /> Refresh
            </button>
            <button type="button" className="btn btn-secondary btn-sm" onClick={logout}>
              <LogOut size={14} /> Sign out
            </button>
          </div>
        </div>

        {msg && (
          <div
            ref={msgRef}
            style={{ scrollMarginTop: 88 }}
            className={`alert mt-2 ${msg.type === 'ok' ? 'alert-ok' : 'alert-err'}`}
            role="status"
          >
            <CheckCircle2 size={16} />
            <span>{msg.text}</span>
          </div>
        )}
      </section>

      {/* Recorded analytics */}
      {state && (
        <section className="metrics-grid" aria-label="Session lifecycle analytics">
          <div className="metric-card">
            <span className="metric-label">Confirmed / Checked in</span>
            <strong className="metric-value">
              {state.analytics.queue.confirmed + state.analytics.queue.checked_in}
            </strong>
            <span className="metric-sub">
              {state.analytics.queue.checked_in} checked in indoors now
            </span>
          </div>
          <div className="metric-card">
            <span className="metric-label">Waitlist promotions</span>
            <strong className="metric-value">{state.analytics.lifecycle.total_promoted}</strong>
            <span className="metric-sub">
              {state.analytics.queue.waiting} currently waiting
            </span>
          </div>
          <div className="metric-card">
            <span className="metric-label">Completed / Released</span>
            <strong className="metric-value">
              {state.analytics.lifecycle.total_completed + state.analytics.lifecycle.total_cancelled}
            </strong>
            <span className="metric-sub">
              {state.analytics.lifecycle.total_completed} completed · {state.analytics.lifecycle.total_cancelled} cancelled
            </span>
          </div>
          <div className="metric-card">
            <span className="metric-label">Conflicts resolved</span>
            <strong className="metric-value">{state.analytics.lifecycle.conflicts_handled}</strong>
            <span className="metric-sub">
              ConditionalCheckFailed retries recovered
            </span>
          </div>
        </section>
      )}

      {/* Controls: Winter Mode + Venue Settings */}
      {state && (
        <div className="grid-2">
          <section className="panel stack-md">
            <div>
              <h3>
                <CloudSnow size={16} style={{ verticalAlign: -2 }} /> Winter Mode &amp; Availability
              </h3>
              <p className="small muted">
                Adjust arrival guidance when cold mornings or fog increase outdoor waiting discomfort.
              </p>
            </div>
            <div className="inline-row">
              {(['normal', 'winter_watch', 'cold_wave'] as const).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  disabled={busy}
                  className={`btn btn-sm ${state.winter_mode === mode ? 'btn-primary' : 'btn-secondary'}`}
                  onClick={() => setWinterMode(mode)}
                >
                  {mode === 'normal'
                    ? 'Normal'
                    : mode === 'winter_watch'
                      ? 'Winter Watch'
                      : 'Cold Wave (+5m buffer)'}
                </button>
              ))}
            </div>
            <div className="inline-row">
              <button
                type="button"
                className={`btn btn-sm ${state.is_open ? 'btn-danger' : 'btn-primary'}`}
                disabled={busy}
                onClick={() => toggleOpen(!state.is_open)}
              >
                {state.is_open ? 'Pause new reservations' : 'Reopen venue reservations'}
              </button>
            </div>
            <div className="field">
              <label htmlFor="coord-instr">Arrival instructions</label>
              <textarea
                id="coord-instr"
                className="textarea"
                value={instructions}
                onChange={(e) => setInstructions(e.target.value)}
              />
            </div>
            <div className="coord-inline-form">
              <div className="field coord-grace-field">
                <label htmlFor="coord-grace">Grace period (min)</label>
                <input
                  id="coord-grace"
                  type="number"
                  min={5}
                  max={60}
                  className="input"
                  value={grace}
                  onChange={(e) => setGrace(Number(e.target.value))}
                />
              </div>
              <button
                type="button"
                className="btn btn-secondary btn-sm coord-save-btn"
                disabled={busy}
                onClick={saveInstructions}
              >
                Save instructions
              </button>
            </div>
          </section>

          <section className="panel stack-md">
            <div>
              <h3>Operating Hours &amp; Seat Maintenance Holds</h3>
              <p className="small muted">
                Cannot shrink hours or reduce capacity below already confirmed reservations.
              </p>
            </div>
            <div className="coord-hours-row">
              <select
                aria-label="Opening hour"
                className="select"
                value={startHour}
                onChange={(e) => setStartHour(Number(e.target.value))}
              >
                {[6, 7, 8, 9, 10].map((h) => (
                  <option key={h} value={h}>
                    {String(h).padStart(2, '0')}:00
                  </option>
                ))}
              </select>
              <span>to</span>
              <select
                aria-label="Closing hour"
                className="select"
                value={endHour}
                onChange={(e) => setEndHour(Number(e.target.value))}
              >
                {[11, 12, 13, 14, 15, 16].map((h) => (
                  <option key={h} value={h}>
                    {String(h).padStart(2, '0')}:00
                  </option>
                ))}
              </select>
              <button type="button" className="btn btn-secondary btn-sm" disabled={busy} onClick={applyHours}>
                Update hours
              </button>
            </div>

            <div className="table-wrap" style={{ maxHeight: 220, overflowY: 'auto' }}>
              <table>
                <thead>
                  <tr>
                    <th>Slot</th>
                    <th>Std free / hold</th>
                    <th>Acc free / hold</th>
                  </tr>
                </thead>
                <tbody>
                  {state.slots.slice(0, 8).map((sl) => (
                    <tr key={sl.time}>
                      <td className="mono">{sl.time}</td>
                      <td>
                        <div className="inline-row" style={{ gap: 6 }}>
                          <span>{sl.remaining.standard} free</span>
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            style={{ minHeight: 26, padding: '0 6px' }}
                            disabled={busy}
                            onClick={() => adjustSeatHold(sl.time, 1, 'standard')}
                            title="Hold 1 standard seat"
                          >
                            +Hold
                          </button>
                          {sl.unavailable_standard > 0 && (
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              style={{ minHeight: 26, padding: '0 6px' }}
                              disabled={busy}
                              onClick={() => adjustSeatHold(sl.time, -1, 'standard')}
                            >
                              -Hold
                            </button>
                          )}
                        </div>
                      </td>
                      <td>
                        <div className="inline-row" style={{ gap: 6 }}>
                          <span>{sl.remaining.accessible} free</span>
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            style={{ minHeight: 26, padding: '0 6px' }}
                            disabled={busy}
                            onClick={() => adjustSeatHold(sl.time, 1, 'accessible')}
                            title="Hold 1 accessible seat"
                          >
                            +Hold
                          </button>
                          {sl.unavailable_accessible > 0 && (
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              style={{ minHeight: 26, padding: '0 6px' }}
                              disabled={busy}
                              onClick={() => adjustSeatHold(sl.time, -1, 'accessible')}
                            >
                              -Hold
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}

      {/* Reservations Queue Table */}
      <section className="panel stack-md">
        <div className="space-between">
          <div>
            <h3>Reservations &amp; waitlist queue ({filteredBookings.length})</h3>
            <p className="small muted">
              Releasing, expiring, or completing a visit frees the seat and triggers automatic FIFO waitlist reconsideration.
            </p>
          </div>
          <div className="coord-filter-row no-print">
            <input
              type="search"
              className="input"
              placeholder="Filter WW- ref..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />
            <select
              aria-label="Filter by status"
              className="select"
              value={filterStatus}
              onChange={(e) => setFilterStatus(e.target.value)}
            >
              <option value="all">All statuses</option>
              <option value="confirmed">Confirmed</option>
              <option value="waiting">Waitlist</option>
              <option value="checked_in">Checked in</option>
              <option value="completed">Completed</option>
              <option value="cancelled">Cancelled</option>
              <option value="expired">Expired</option>
              <option value="no_show">No-show</option>
            </select>
          </div>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Reference</th>
                <th>Seat</th>
                <th>Earliest</th>
                <th>Window</th>
                <th>Status</th>
                <th className="no-print">Actions</th>
              </tr>
            </thead>
            <tbody>
              {filteredBookings.length === 0 ? (
                <tr>
                  <td colSpan={6} className="muted">
                    No matching reservations in this view.
                  </td>
                </tr>
              ) : (
                filteredBookings.map((b) => (
                  <tr key={b.ref}>
                    <td>
                      <span className="mono">{b.ref}</span>
                      {b.booked_by === 'caregiver' && (
                        <span className="badge badge-info" style={{ marginLeft: 6 }}>
                          Caregiver
                        </span>
                      )}
                    </td>
                    <td>
                      {b.seat_type}
                      {b.with_companion ? ' + companion' : ''}
                    </td>
                    <td>{b.earliest_arrival}</td>
                    <td>{b.slot ? `${b.slot} IST` : '—'}</td>
                    <td>
                      <StatusBadge status={b.status} />
                    </td>
                    <td className="no-print">
                      <div className="inline-row" style={{ gap: 4 }}>
                        {b.status === 'confirmed' && (
                          <>
                            <button
                              type="button"
                              className="btn btn-primary btn-sm"
                              disabled={busy}
                              onClick={() => runAction(b.ref, 'check_in')}
                            >
                              Check in
                            </button>
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              disabled={busy}
                              onClick={() => runAction(b.ref, 'no_show')}
                            >
                              No-show
                            </button>
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              disabled={busy}
                              onClick={() => runAction(b.ref, 'expire')}
                            >
                              Expire
                            </button>
                            <button
                              type="button"
                              className="btn btn-danger btn-sm"
                              disabled={busy}
                              onClick={() => runAction(b.ref, 'cancel')}
                            >
                              Release
                            </button>
                          </>
                        )}
                        {b.status === 'checked_in' && (
                          <button
                            type="button"
                            className="btn btn-primary btn-sm"
                            disabled={busy}
                            onClick={() => runAction(b.ref, 'complete')}
                          >
                            Complete visit
                          </button>
                        )}
                        {b.status === 'waiting' && (
                          <button
                            type="button"
                            className="btn btn-danger btn-sm"
                            disabled={busy}
                            onClick={() => runAction(b.ref, 'cancel')}
                          >
                            Remove
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>

      {/* Transparent Simulated Impact Estimator + Audit Query */}
      <div className="grid-2">
        <section className="panel stack-sm">
          <h3>Simulated outdoor-wait estimator (illustrative only)</h3>
          <p className="small muted">
            Hypothetical calculator — <strong>NOT</strong> measured real-world usage or resident adoption.
          </p>
          <div className="grid-2">
            <div className="field">
              <label htmlFor="sim-vis">Visitors / morning</label>
              <input
                id="sim-vis"
                type="number"
                min={5}
                max={300}
                className="input"
                value={simVisitors}
                onChange={(e) => setSimVisitors(Number(e.target.value))}
              />
            </div>
            <div className="field">
              <label htmlFor="sim-min">Assumed min shifted indoors</label>
              <input
                id="sim-min"
                type="number"
                min={5}
                max={60}
                className="input"
                value={simAvgSavedMin}
                onChange={(e) => setSimAvgSavedMin(Number(e.target.value))}
              />
            </div>
          </div>
          <div className="panel-muted">
            <strong>{((simVisitors * simAvgSavedMin) / 60).toFixed(1)} person-hours / morning</strong>{' '}
            <span className="small muted">
              (assumption: {simVisitors} visitors × {simAvgSavedMin} min shifted from unscheduled outdoor queue into scheduled indoor waiting windows).
            </span>
          </div>
        </section>

        <section className="panel stack-sm">
          <h3>DynamoDB Partition Audit Log (`Query` on `EVENT#`)</h3>
          <p className="small muted">
            Append-only audit items queried from the same partition key as this venue session.
          </p>
          <ol className="event-list" style={{ maxHeight: 200 }}>
            {auditItems.length === 0 ? (
              <li className="muted small">Perform an action to inspect persisted audit rows.</li>
            ) : (
              auditItems.map((it) => (
                <li key={it.sk} className="event-item">
                  <span>
                    <span className="mono small" style={{ marginRight: 6 }}>
                      v{it.version}
                    </span>
                    {it.summary}
                  </span>
                  <time className="event-time">{formatIstTime(it.created_at)}</time>
                </li>
              ))
            )}
          </ol>
        </section>
      </div>
    </div>
  )
}
