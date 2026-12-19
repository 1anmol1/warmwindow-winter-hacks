import { useEffect, useRef, useState } from 'react'
import {
  CheckCircle2,
  FlaskConical,
  Play,
  RotateCcw,
  ShieldAlert,
  Sparkles,
  Zap,
} from 'lucide-react'
import { api, formatIstTime, scrollToOnMobile } from '../lib/api'
import type { ConcurrencyLabResult, VenueStateView } from '../types'
import { StatusBadge } from './PassTicket'

interface DemoLabViewProps {
  venueId: string
  storageLabel: string
  announce: (msg: string, kind?: 'ok' | 'err') => void
}

export function DemoLabView({
  venueId,
  storageLabel,
  announce,
}: DemoLabViewProps) {
  const [state, setState] = useState<VenueStateView | null>(null)
  const [step, setStep] = useState(0)
  const [firstRef, setFirstRef] = useState<{ ref: string; manageKey: string | null; token: string } | null>(null)
  const [secondRef, setSecondRef] = useState<string | null>(null)
  const [promotedNote, setPromotedNote] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Concurrency race lab state
  const [raceCount, setRaceCount] = useState(6)
  const [raceSeat, setRaceSeat] = useState<'accessible' | 'standard'>('accessible')
  const [raceSlot, setRaceSlot] = useState('10:15')
  const [labResult, setLabResult] = useState<ConcurrencyLabResult | null>(null)
  const [labRunning, setLabRunning] = useState(false)
  const [showTech, setShowTech] = useState(false)
  const [lastOutcome, setLastOutcome] = useState<string | null>(null)
  const [showHint, setShowHint] = useState(() => localStorage.getItem('ww_demo_hint_dismissed') !== '1')
  const outcomeRef = useRef<HTMLDivElement | null>(null)
  const raceResultRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    if (lastOutcome) scrollToOnMobile(outcomeRef.current)
  }, [lastOutcome])

  useEffect(() => {
    if (labResult) scrollToOnMobile(raceResultRef.current)
  }, [labResult?.summary.final_db_version])

  // Load this browser's isolated s-* sandbox state so Try Demo never touches live bookings.
  useEffect(() => {
    let active = true
    setStep(0)
    setFirstRef(null)
    setSecondRef(null)
    setPromotedNote(null)
    setLabResult(null)
    api
      .getVenueState(venueId, false, 'sandbox')
      .then((res) => {
        if (active) setState(res.state)
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to load demo sandbox.')
      })
    return () => {
      active = false
    }
  }, [venueId])

  async function resetScenario() {
    setBusy(true)
    setError(null)
    setPromotedNote(null)
    setFirstRef(null)
    setSecondRef(null)
    setStep(0)
    setLabResult(null)
    try {
      const res = await api.resetDemo(venueId, 'waitlist_promotion')
      setState(res.state)
      const note = 'Demo reset: 10:15 IST holds the final accessible seat for the morning.'
      setLastOutcome(note)
      announce('Demo reset (10:15 IST is the final seat).')
    } catch (err) {
      const text = err instanceof Error ? err.message : 'Reset failed.'
      setError(text)
      announce(text, 'err')
    } finally {
      setBusy(false)
    }
  }

  async function step1ReserveLastSeat() {
    setBusy(true)
    setError(null)
    try {
      // Load the dedicated promotion scenario so Step 2 genuinely hits the waitlist
      // and Step 3 triggers automatic FIFO promotion using normal allocation rules.
      await api.resetDemo(venueId, 'waitlist_promotion')
      const res = await api.createReservation(
        {
          venue_id: venueId,
          earliest_arrival: '10:15',
          preferred_slot: '10:15',
          seat_type: 'accessible',
          with_companion: false,
          travel_buffer_minutes: 10,
          booked_by: 'self',
        },
        'sandbox',
      )
      setState(res.state)
      setFirstRef({ ref: res.booking.ref, manageKey: res.manage_key, token: res.visitor_token })
      setStep(1)
      const note =
        res.booking.status === 'confirmed'
          ? `What just happened: ${res.booking.ref} took the last accessible seat at 10:15 IST. Zero accessible seats remain in that window.`
          : `What just happened: ${res.booking.ref} was placed on the waitlist because 10:15 IST was already full.`
      setLastOutcome(note)
      announce(
        res.booking.status === 'confirmed'
          ? `Step 1: Reserved ${res.booking.ref} at 10:15 IST.`
          : `Step 1: ${res.booking.ref} waitlisted.`,
      )
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Step 1 failed.')
    } finally {
      setBusy(false)
    }
  }

  async function step2SecondVisitorWaitlist() {
    setBusy(true)
    setError(null)
    try {
      const res = await api.createReservation(
        {
          venue_id: venueId,
          earliest_arrival: '10:15',
          preferred_slot: '10:15',
          seat_type: 'accessible',
          with_companion: false,
          travel_buffer_minutes: 10,
          booked_by: 'caregiver',
        },
        'sandbox',
      )
      setState(res.state)
      setSecondRef(res.booking.ref)
      setStep(2)
      const note =
        res.booking.status === 'waiting'
          ? `What just happened: 10:15 IST stayed protected — ${res.booking.ref} joined the waiting list instead of double-booking the seat.`
          : `What just happened: ${res.booking.ref} was moved safely to ${res.booking.slot} IST instead of double-booking 10:15.`
      setLastOutcome(note)
      announce(
        res.booking.status === 'waiting'
          ? `Step 2: ${res.booking.ref} added to waitlist.`
          : `Step 2: ${res.booking.ref} moved to ${res.booking.slot} IST.`,
      )
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Step 2 failed.')
    } finally {
      setBusy(false)
    }
  }

  async function step3ReleaseAndPromote() {
    if (!firstRef) return
    setBusy(true)
    setError(null)
    try {
      const res = await api.cancelReservation(
        {
          venue_id: venueId,
          ref: firstRef.ref,
          visitor_token: firstRef.token,
          manage_key: firstRef.manageKey || undefined,
        },
        'sandbox',
      )
      setState(res.state)
      const msg =
        res.promoted.length > 0
          ? `${res.promoted.map((p) => `${p.ref} → ${p.slot} IST`).join(', ')} promoted automatically!`
          : 'First reservation released.'
      setPromotedNote(msg)
      setStep(3)
      setLastOutcome(`What just happened: Releasing ${firstRef.ref} immediately opened the seat, and ${msg}`)
      announce(
        res.promoted.length > 0
          ? `Released ${firstRef.ref}; promoted ${res.promoted[0].ref}.`
          : `Released ${firstRef.ref}.`,
      )
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Step 3 failed.')
    } finally {
      setBusy(false)
    }
  }

  async function runRace() {
    const validTimes = state?.slots.map((s) => s.time) || []
    const targetSlot = validTimes.includes(raceSlot) ? raceSlot : validTimes[0]
    if (!targetSlot) {
      const text = 'No operating windows available for this venue.'
      setError(text)
      announce(text, 'err')
      return
    }
    if (targetSlot !== raceSlot) setRaceSlot(targetSlot)
    setLabRunning(true)
    setError(null)
    try {
      const res = await api.runConcurrencyLab({
        venue_id: venueId,
        slot_time: targetSlot,
        seat_type: raceSeat,
        request_count: raceCount,
        prepare_single_seat: true,
      })
      setLabResult(res)
      setState(res.state)
      announce(
        res.invariant_passed
          ? `Race passed: 1 won ${targetSlot}, ${res.summary.waitlisted} waitlisted.`
          : 'Unexpected race result — check table.',
        res.invariant_passed ? 'ok' : 'err',
      )
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Concurrency test failed.')
    } finally {
      setLabRunning(false)
    }
  }

  return (
    <div className="stack-lg mt-2">
      {/* Intro */}
      <section className="panel">
        <div className="panel-header">
          <div>
            <p className="eyebrow">
              <Sparkles size={14} /> Try Demo (Your Own Sandbox)
            </p>
            <h2>See how one warm seat stays fair — in 30 seconds</h2>
            <p className="muted">
              Every click runs against real backend storage ({storageLabel}) in your own private demo space, so other visitors never affect your run.
            </p>
          </div>
          <button type="button" className="btn btn-secondary" disabled={busy || labRunning} onClick={resetScenario}>
            <RotateCcw size={15} /> Reset demo
          </button>
        </div>

        {showHint && (
          <div className="alert alert-info mb-2" role="note">
            <div className="space-between" style={{ width: '100%' }}>
              <span>
                <strong>Quick tip:</strong> Click Steps 1, 2, and 3 in order to watch the last accessible seat get booked, waitlisted, and automatically handed to the next person when released.
              </span>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => {
                  setShowHint(false)
                  localStorage.setItem('ww_demo_hint_dismissed', '1')
                }}
              >
                Got it
              </button>
            </div>
          </div>
        )}

        {lastOutcome && (
          <div ref={outcomeRef} className="alert alert-ok mb-2" role="status" style={{ scrollMarginTop: 88 }}>
            <CheckCircle2 size={17} />
            <span>{lastOutcome}</span>
          </div>
        )}

        {error && (
          <div className="alert alert-err mb-2" role="alert">
            <ShieldAlert size={17} />
            <span>{error}</span>
          </div>
        )}

        <div className="panel-muted small mb-2">
          <strong>About this demo:</strong> Normal browsing keeps later windows open so visitors can spill forward. In Step 1 below, this isolated sandbox fills later accessible seats so <strong>10:15 IST</strong> holds the final accessible seat — letting you watch real waitlisting and automatic FIFO promotion.
        </div>

        <div className="demo-steps">
          <div className={`demo-step ${step >= 1 ? 'done' : ''}`}>
            <div>
              <div className="demo-step-num">Step 1</div>
              <h3>Reserve last accessible seat</h3>
              <p className="small muted mt-1">
                Book the single open accessible seat at 10:15 IST.
              </p>
              {firstRef && (
                <p className="small mt-1">
                  Created: <strong className="mono">{firstRef.ref}</strong>
                </p>
              )}
            </div>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              disabled={busy || step >= 1}
              onClick={step1ReserveLastSeat}
            >
              <Play size={14} /> {step >= 1 ? 'Reserved' : 'Reserve 10:15'}
            </button>
          </div>

          <div className={`demo-step ${step >= 2 ? 'done' : ''}`}>
            <div>
              <div className="demo-step-num">Step 2</div>
              <h3>Second visitor requests same slot</h3>
              <p className="small muted mt-1">
                Instead of overbooking, the request enters the FIFO waitlist (or next free window).
              </p>
              {secondRef && (
                <p className="small mt-1">
                  Second: <strong className="mono">{secondRef}</strong>
                </p>
              )}
            </div>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              disabled={busy || step !== 1}
              onClick={step2SecondVisitorWaitlist}
            >
              <Play size={14} /> {step >= 2 ? 'Sent' : 'Send 2nd request'}
            </button>
          </div>

          <div className={`demo-step ${step >= 3 ? 'done' : ''}`}>
            <div>
              <div className="demo-step-num">Step 3</div>
              <h3>Release first reservation</h3>
              <p className="small muted mt-1">
                Cancel the confirmed seat and watch automatic waitlist promotion trigger atomically.
              </p>
              {promotedNote && (
                <p className="small mt-1" style={{ color: '#145338', fontWeight: 600 }}>
                  {promotedNote}
                </p>
              )}
            </div>
            <button
              type="button"
              className="btn btn-amber btn-sm"
              disabled={busy || step !== 2}
              onClick={step3ReleaseAndPromote}
            >
              <CheckCircle2 size={14} /> {step >= 3 ? 'Promoted!' : 'Release & promote'}
            </button>
          </div>

          <div className={`demo-step ${labResult?.invariant_passed ? 'done' : ''}`}>
            <div>
              <div className="demo-step-num">Step 4</div>
              <h3>Prove concurrency safety</h3>
              <p className="small muted mt-1">
                Fire {raceCount} real simultaneous threads at the exact same final seat below.
              </p>
            </div>
            <a href="#concurrency-lab" className="btn btn-secondary btn-sm">
              <Zap size={14} /> Open Race Lab
            </a>
          </div>
        </div>
      </section>

      {/* REAL Concurrency Race Lab */}
      <section id="concurrency-lab" className="panel stack-md">
        <div className="panel-header" style={{ marginBottom: 0 }}>
          <div>
            <p className="eyebrow">
              <FlaskConical size={14} /> Why you can trust the seat count
            </p>
            <h2>What if {raceCount} people ask for the last seat at the exact same moment?</h2>
            <p className="muted">
              This test sends {raceCount} real simultaneous requests for one remaining seat. Only one person should win the seat; everyone else should be placed safely in line or moved to a later window.
            </p>
          </div>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            aria-expanded={showTech}
            onClick={() => {
              const next = !showTech
              setShowTech(next)
              announce(next ? 'Showing technical details.' : 'Technical details hidden.')
            }}
          >
            {showTech ? 'Hide technical details' : 'Show technical details'}
          </button>
        </div>

        {showTech && (
          <div className="panel-muted small">
            Runs {raceCount} real Python threads synchronized on a <code>threading.Barrier</code> against Boto3 conditional{' '}
            <code>PutItem</code> (<code>#v = :v</code>). Conflicting writes raise <code>ConditionalCheckFailedException</code> and retry with bounded exponential backoff and full jitter. Results are never hardcoded.
          </div>
        )}

        <div className="race-controls">
          <div className="field">
            <label htmlFor="race-slot">Target window</label>
            <select
              id="race-slot"
              className="select"
              value={raceSlot}
              onChange={(e) => setRaceSlot(e.target.value)}
            >
              {(state?.slots || []).map((s) => (
                <option key={s.time} value={s.time}>
                  {s.time} IST
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="race-seat">Seat category</label>
            <select
              id="race-seat"
              className="select"
              value={raceSeat}
              onChange={(e) => setRaceSeat(e.target.value as 'accessible' | 'standard')}
            >
              <option value="accessible">Accessible (protected)</option>
              <option value="standard">Standard</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="race-count">Simultaneous requests</label>
            <select
              id="race-count"
              className="select"
              value={raceCount}
              onChange={(e) => setRaceCount(Number(e.target.value))}
            >
              {[2, 4, 6, 8, 10].map((n) => (
                <option key={n} value={n}>
                  {n} concurrent threads
                </option>
              ))}
            </select>
          </div>
          <button
            type="button"
            className="btn btn-primary race-submit-btn"
            disabled={labRunning}
            onClick={runRace}
          >
            <Zap size={16} /> {labRunning ? 'Racing threads…' : `Fire ${raceCount} simultaneous requests`}
          </button>
        </div>

        {labResult && (
          <div ref={raceResultRef} className="stack-md mt-1" style={{ scrollMarginTop: 88 }}>
            <div className={`alert ${labResult.invariant_passed ? 'alert-ok' : 'alert-err'}`} role="status">
              <CheckCircle2 size={18} />
              <div>
                <strong>
                  {labResult.invariant_passed
                    ? `Seat count held: exactly 1 of ${labResult.request_count} visitors got the ${labResult.slot_time} IST ${labResult.seat_type} seat.`
                    : 'Unexpected result — inspect details below.'}
                </strong>
                <div className="small">
                  Won {labResult.slot_time} IST: <strong>{labResult.summary.confirmed_in_target_slot}</strong> ·
                  Moved to later window: <strong>{labResult.summary.confirmed_in_later_slot}</strong> ·
                  Waitlisted: <strong>{labResult.summary.waitlisted}</strong>
                  {showTech && (
                    <>
                      {' '}· Conditional conflicts retried:{' '}
                      <strong>{labResult.summary.total_conditional_conflicts}</strong> · Total time:{' '}
                      <strong>{labResult.summary.total_elapsed_ms} ms</strong>
                    </>
                  )}
                </div>
              </div>
            </div>

            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Request</th>
                    <th>Reference</th>
                    <th>Status</th>
                    <th>Assigned Window</th>
                    {showTech && <th>DB Version</th>}
                    {showTech && <th>Conflicts / Retries</th>}
                    {showTech && <th>Elapsed</th>}
                  </tr>
                </thead>
                <tbody>
                  {[...labResult.outcomes]
                    .sort((a, b) => a.worker - b.worker)
                    .map((o) => (
                    <tr key={o.ref}>
                      <td>Visitor #{o.worker}</td>
                      <td className="mono">{o.ref}</td>
                      <td>
                        <StatusBadge status={o.status} />
                      </td>
                      <td>{o.slot ? `${o.slot} IST` : 'Waitlist'}</td>
                      {showTech && <td className="mono">v{o.db_version}</td>}
                      {showTech && (
                        <td>
                          {o.conflicts} conflict{o.conflicts === 1 ? '' : 's'} / {o.retries} retr
                          {o.retries === 1 ? 'y' : 'ies'}
                        </td>
                      )}
                      {showTech && <td>{o.elapsed_ms} ms</td>}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>

      {/* Live Stored Event Trace */}
      {state && (
        <section className="panel stack-sm">
          <h2>Stored event trace ({state.events.length} recent events)</h2>
          <p className="muted">
            Read straight back from persisted state — never a simulated animation.
          </p>
          <ol className="event-list">
            {state.events.map((ev, i) => (
              <li key={`${ev.at}-${i}`} className="event-item">
                <span>
                  <span className="badge badge-neutral" style={{ marginRight: 8 }}>
                    {ev.actor}
                  </span>
                  {ev.message}
                </span>
                <time className="event-time">{formatIstTime(ev.at)} IST</time>
              </li>
            ))}
          </ol>
        </section>
      )}
    </div>
  )
}
