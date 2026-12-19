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
  onNotify?: (msg: string) => void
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
  onNotify,
}: PassTicketProps) {
  const [qrUrl, setQrUrl] = useState<string>('')
  const [qrSvg, setQrSvg] = useState<string>('')
  const [isPrintTarget, setIsPrintTarget] = useState(false)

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
    QRCode.toString(payload, {
      type: 'svg',
      margin: 1,
      color: { dark: '#123B40', light: '#FFFFFF' },
    })
      .then((svgStr) => {
        if (active) setQrSvg(svgStr)
      })
      .catch(() => {
        if (active) setQrSvg('')
      })
    return () => {
      active = false
    }
  }, [booking.ref, venueName, booking.slot, booking.seat_type])

  function escapeXml(value: string): string {
    return value
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&apos;')
  }

  function downloadSvgTicket() {
    const safeVenue = escapeXml(venueName)
    const slotText = escapeXml(
      booking.slot ? `${booking.slot} IST` : `Waitlist (from ${booking.earliest_arrival} IST)`,
    )
    const seatText = escapeXml(`${booking.seat_type}${booking.with_companion ? ' + companion' : ''}`)
    const statusText = escapeXml(statusLabel(booking.status))
    const safeRef = escapeXml(booking.ref)

    // Embed the QR code directly as a nested vector <svg> so it stays razor-sharp offline.
    let qrEmbedded = ''
    if (qrSvg) {
      const innerMatch = qrSvg.match(/viewBox="([^"]+)"[^>]*>([\s\S]*?)<\/svg>/i)
      if (innerMatch) {
        const [, viewBox, inner] = innerMatch
        qrEmbedded = `<rect x="412" y="76" width="136" height="136" rx="10" fill="#FFFFFF" stroke="#CBD8D5" stroke-width="2"/>
  <svg x="420" y="84" width="120" height="120" viewBox="${viewBox}">${inner}</svg>
  <text x="480" y="228" text-anchor="middle" fill="#466066" font-family="sans-serif" font-size="11" font-weight="600">Scan demo pass QR</text>`
      }
    } else if (qrUrl) {
      qrEmbedded = `<rect x="412" y="76" width="136" height="136" rx="10" fill="#FFFFFF" stroke="#CBD8D5" stroke-width="2"/>
  <image x="420" y="84" width="120" height="120" href="${qrUrl}" />
  <text x="480" y="228" text-anchor="middle" fill="#466066" font-family="sans-serif" font-size="11" font-weight="600">Scan demo pass QR</text>`
    }

    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="580" height="256" viewBox="0 0 580 256">
  <rect width="580" height="256" rx="16" fill="#F7F8F3" stroke="#164E52" stroke-width="4"/>
  <rect x="0" y="0" width="580" height="58" rx="14" fill="#164E52"/>
  <rect x="0" y="40" width="580" height="18" fill="#164E52"/>
  <text x="26" y="36" fill="#F7F8F3" font-family="Georgia, serif" font-size="21" font-weight="700">WarmWindow — Indoor Waiting Pass</text>
  <text x="26" y="92" fill="#466066" font-family="sans-serif" font-size="12" font-weight="700">ANONYMOUS REFERENCE (DEMO)</text>
  <text x="26" y="128" fill="#123B40" font-family="monospace" font-size="30" font-weight="700">${safeRef}</text>
  <text x="26" y="160" fill="#183238" font-family="sans-serif" font-size="14" font-weight="700">${safeVenue}</text>
  <text x="26" y="186" fill="#183238" font-family="sans-serif" font-size="13">Window: ${slotText}</text>
  <text x="26" y="206" fill="#183238" font-family="sans-serif" font-size="13">Seat: ${seatText}</text>
  <text x="26" y="232" fill="#7A4B0B" font-family="sans-serif" font-size="11.5" font-weight="600">Status: ${statusText} · Fictional demo venue (no personal data)</text>
  ${qrEmbedded}
</svg>`
    const blob = new Blob([svg], { type: 'image/svg+xml;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `warmwindow-${booking.ref}.svg`
    a.click()
    URL.revokeObjectURL(url)
    onNotify?.(`Downloaded ${booking.ref} ticket with QR.`)
  }

  function printOnlyPass() {
    onNotify?.(`Printing pass ${booking.ref}.`)
    setIsPrintTarget(true)
    document.body.classList.add('printing-pass')
    const cleanup = () => {
      document.body.classList.remove('printing-pass')
      setIsPrintTarget(false)
      window.removeEventListener('afterprint', cleanup)
    }
    window.addEventListener('afterprint', cleanup)
    // Wait one tick so the print-target class is painted before opening print dialog.
    window.setTimeout(() => {
      window.print()
      window.setTimeout(cleanup, 1000)
    }, 50)
  }

  return (
    <div
      className={`ticket ${isPrintTarget ? 'print-target' : ''}`}
      aria-label={`Anonymous reservation pass ${booking.ref}`}
    >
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
          <button type="button" className="btn btn-secondary btn-sm" onClick={printOnlyPass}>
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
