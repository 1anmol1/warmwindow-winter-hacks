import { useEffect, useState } from 'react'
import QRCode from 'qrcode'
import { Download, Printer } from 'lucide-react'
import type { Booking } from '../types'
import { statusLabel } from '../lib/api'

interface PassTicketProps {
  booking: Pick<
    Booking,
    'ref' | 'status' | 'slot' | 'seat_type' | 'with_companion' | 'earliest_arrival'
  >
  venueName: string
  manageKey?: string | null
  instructions?: string
  downloadLabel?: string
}

export function StatusBadge({ status }: { status: Booking['status'] }) {
  const cls =
    status === 'confirmed' || status === 'checked_in'
      ? 'badge-ok'
      : status === 'waiting'
        ? 'badge-warn'
        : status === 'completed'
          ? 'badge-info'
          : status === 'cancelled' || status === 'expired' || status === 'no_show'
            ? 'badge-err'
            : 'badge-neutral'
  const icon =
    status === 'confirmed'
      ? '●'
      : status === 'checked_in'
        ? '✓'
        : status === 'waiting'
          ? '◷'
          : status === 'completed'
            ? '■'
            : '×'
  return (
    <span className={`badge ${cls}`}>
      <span aria-hidden="true">{icon}</span>
      {statusLabel(status)}
    </span>
  )
}

export function PassTicket({
  booking,
  venueName,
  manageKey,
  instructions,
  downloadLabel = 'Download ticket (SVG)',
}: PassTicketProps) {
  const [qrUrl, setQrUrl] = useState<string>('')

  useEffect(() => {
    let active = true
    const payload = JSON.stringify({
      app: 'WarmWindow',
      ref: booking.ref,
      venue: venueName,
      slot: booking.slot,
      seat: booking.seat_type,
      demo: true,
    })
    QRCode.toDataURL(payload, {
      width: 132,
      margin: 1,
      color: { dark: '#123B40', light: '#FFFFFF' },
    })
      .then((url) => {
        if (active) setQrUrl(url)
      })
      .catch(() => {
        if (active) setQrUrl('')
      })
    return () => {
      active = false
    }
  }, [booking.ref, venueName, booking.slot, booking.seat_type])

  function downloadSvgTicket() {
    const safeVenue = venueName.replace(/[<>&"]/g, '')
    const slotText = booking.slot ? `${booking.slot} IST` : `Waitlist (from ${booking.earliest_arrival} IST)`
    const seatText = `${booking.seat_type}${booking.with_companion ? ' + companion' : ''}`
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="520" height="250" viewBox="0 0 520 250">
  <rect width="520" height="250" rx="16" fill="#F7F8F3" stroke="#164E52" stroke-width="4"/>
  <rect x="0" y="0" width="520" height="58" rx="14" fill="#164E52"/>
  <text x="26" y="36" fill="#F7F8F3" font-family="Georgia, serif" font-size="22" font-weight="700">WarmWindow — Indoor Waiting Pass</text>
  <text x="26" y="96" fill="#466066" font-family="sans-serif" font-size="13" font-weight="600">ANONYMOUS REFERENCE (DEMO)</text>
  <text x="26" y="130" fill="#123B40" font-family="monospace" font-size="30" font-weight="700">${booking.ref}</text>
  <text x="26" y="162" fill="#183238" font-family="sans-serif" font-size="15" font-weight="600">${safeVenue}</text>
  <text x="26" y="188" fill="#183238" font-family="sans-serif" font-size="14">Window: ${slotText} · Seat: ${seatText}</text>
  <text x="26" y="214" fill="#7A4B0B" font-family="sans-serif" font-size="12">Status: ${statusLabel(booking.status)} · Prototype fictional venue (no personal data)</text>
</svg>`
    const blob = new Blob([svg], { type: 'image/svg+xml;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `warmwindow-${booking.ref}.svg`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="ticket" aria-label={`Anonymous reservation pass ${booking.ref}`}>
      <div className="stack-sm">
        <div className="inline-row">
          <StatusBadge status={booking.status} />
          <span className="small muted">{venueName}</span>
        </div>
        <div className="ticket-ref">{booking.ref}</div>
        <div>
          <strong>
            {booking.slot
              ? `Indoor window: ${booking.slot} IST`
              : `Waiting list (earliest ${booking.earliest_arrival} IST)`}
          </strong>
          <div className="small muted">
            Seat: {booking.seat_type}
            {booking.with_companion ? ' + companion seat' : ''} · Anonymous (no personal data)
          </div>
        </div>
        {manageKey && (
          <div className="small" style={{ background: '#FDF5E7', padding: '0.45rem 0.65rem', borderRadius: 6, border: '1px solid #E7C285' }}>
            <strong>Save manage key</strong> (shown once):{' '}
            <span className="mono">{manageKey}</span>
          </div>
        )}
        {instructions && <p className="small muted">{instructions}</p>}
        <div className="inline-row no-print mt-1">
          <button type="button" className="btn btn-secondary btn-sm" onClick={downloadSvgTicket}>
            <Download size={15} /> {downloadLabel}
          </button>
          <button type="button" className="btn btn-secondary btn-sm" onClick={() => window.print()}>
            <Printer size={15} /> Print pass
          </button>
        </div>
      </div>
      <div className="ticket-qr">
        {qrUrl ? (
          <img src={qrUrl} alt={`QR code for anonymous reservation ${booking.ref}`} width={118} height={118} />
        ) : (
          <div style={{ width: 118, height: 118, display: 'grid', placeItems: 'center', fontSize: 11 }}>
            QR ready
          </div>
        )}
        <div className="small muted" style={{ fontSize: '0.68rem' }}>
          Demo pass QR
        </div>
      </div>
    </div>
  )
}
