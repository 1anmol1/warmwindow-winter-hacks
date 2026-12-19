import { Database, Lock, ShieldCheck, Layers, AlertTriangle } from 'lucide-react'
import type { AppMeta } from '../types'

export function ArchitectureView({ meta }: { meta: AppMeta | null }) {
  const storage = meta?.storage

  return (
    <div className="stack-lg mt-2">
      <section className="panel stack-md">
        <div>
          <p className="eyebrow">
            <Database size={14} /> Active AWS &amp; Storage Status
          </p>
          <h2>How WarmWindow actually uses AWS</h2>
          <p className="muted">
            We keep our storage labelling completely honest so judges can immediately distinguish live AWS cloud services, official AWS DynamoDB Local, and the zero-setup custom local adapter.
          </p>
        </div>

        <div className={`alert ${storage?.is_real_aws_cloud ? 'alert-ok' : 'alert-info'}`}>
          <Database size={18} />
          <div>
            <strong>Active mode: {storage?.mode_label || 'Loading…'}</strong>
            <div className="small">
              Table: <span className="mono">{storage?.table_name || 'warmwindow-winter-hacks'}</span> · Region:{' '}
              <span className="mono">{storage?.region || 'ap-south-1'}</span>
              {storage?.ephemeral_warning
                ? ' · Warning: this deployment uses ephemeral local SQLite storage until live AWS DynamoDB credentials are attached.'
                : ''}
            </div>
          </div>
        </div>

        <div className="arch-flow" aria-label="WarmWindow architecture diagram">
          <div className="arch-node">
            <strong>React + TypeScript</strong>
            <span>Accessible SPA (EN/HI/MR)</span>
          </div>
          <span className="arch-arrow">→</span>
          <div className="arch-node">
            <strong>FastAPI Backend</strong>
            <span>Auth, Rate Limit, Engine</span>
          </div>
          <span className="arch-arrow">→</span>
          <div className="arch-node">
            <strong>Boto3 / Botocore</strong>
            <span>SigV4 + Optimistic CAS</span>
          </div>
          <span className="arch-arrow">→</span>
          <div className="arch-node">
            <strong>DynamoDB Protocol</strong>
            <span>{storage?.is_real_aws_cloud ? 'Amazon DynamoDB' : storage?.is_official_dynamodb_local ? 'Official DynamoDB Local' : 'Local SQLite Adapter'}</span>
          </div>
          <span className="arch-arrow">⇢</span>
          <div className="arch-node optional">
            <strong>AWS SAM Template</strong>
            <span>API GW + Lambda + CloudWatch</span>
          </div>
        </div>
      </section>

      <div className="grid-2">
        <section className="panel stack-sm">
          <h3>
            <Layers size={16} style={{ verticalAlign: -2 }} /> DynamoDB Key Design &amp; Conditional Writes
          </h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Item</th>
                  <th>Partition Key (`pk`)</th>
                  <th>Sort Key (`sk`)</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>Venue Queue State</td>
                  <td className="mono">SESSION#sid#VENUE#vid</td>
                  <td className="mono">DATE#YYYY-MM-DD</td>
                </tr>
                <tr>
                  <td>Audit Event Item</td>
                  <td className="mono">SESSION#sid#VENUE#vid</td>
                  <td className="mono">EVENT#ISO#seq</td>
                </tr>
              </tbody>
            </table>
          </div>
          <p className="small muted">
            Every booking, release, check-in, and capacity edit executes an atomic conditional{' '}
            <code>PutItem</code>: <code>attribute_not_exists(pk)</code> on version 0, and{' '}
            <code>#v = :v</code> thereafter. If two requests race, DynamoDB rejects the stale writer with{' '}
            <code>ConditionalCheckFailedException</code>. WarmWindow reloads fresh state and retries up to 16 times using exponential backoff with full jitter.
          </p>
        </section>

        <section className="panel stack-sm">
          <h3>
            <ShieldCheck size={16} style={{ verticalAlign: -2 }} /> Reservation State Machine &amp; Fairness
          </h3>
          <ul className="small" style={{ margin: 0, paddingLeft: '1.2rem', display: 'grid', gap: 6 }}>
            <li>
              <strong>confirmed</strong> → checked_in, cancelled, expired, or no_show
            </li>
            <li>
              <strong>waiting</strong> → confirmed (auto-promoted), cancelled, or expired
            </li>
            <li>
              <strong>checked_in</strong> → completed or cancelled
            </li>
            <li>
              <strong>Terminal states:</strong> completed, cancelled, expired, no_show
            </li>
          </ul>
          <p className="small muted mt-1">
            <strong>Fairness policy:</strong> Waitlisted visitors are reconsidered in FIFO order within compatible seat categories. Standard seats never consume protected accessible capacity. A blocked waiting request never holds back a later compatible request. No opaque AI triage decides whose turn matters more.
          </p>
        </section>
      </div>

      <div className="grid-2">
        <section className="panel stack-sm">
          <h3>
            <Lock size={16} style={{ verticalAlign: -2 }} /> Security &amp; Privacy Boundaries
          </h3>
          <ul className="small muted" style={{ margin: 0, paddingLeft: '1.2rem', display: 'grid', gap: 5 }}>
            <li>Zero personal data: no names, phone numbers, Aadhaar, addresses, or medical records collected.</li>
            <li>Unguessable <code>WW-</code> references plus SHA-256 hashed manage keys and HMAC-signed capability tokens.</li>
            <li>Coordinator mutations require server-verified role tokens scoped strictly to the session or passcode.</li>
            <li>Idempotency keys prevent accidental duplicate bookings on double-clicks or network retries.</li>
            <li>Rate limiting, request size caps, CSP headers, and restrictive CORS configured.</li>
          </ul>
        </section>

        <section className="panel stack-sm">
          <h3>
            <AlertTriangle size={16} style={{ verticalAlign: -2 }} /> Honest Prototype Limitations
          </h3>
          <ul className="small muted" style={{ margin: 0, paddingLeft: '1.2rem', display: 'grid', gap: 5 }}>
            <li>All four Indian venues and seat counts are fictional demonstration data.</li>
            <li>A waiting seat reservation is NOT a guaranteed government service counter appointment.</li>
            <li>Single-item versioned queue state is ideal per venue/day demo volume; high-traffic production centres would shard by window or use DynamoDB transactions.</li>
            <li>Weather context from Open-Meteo is coarse city data, not medical advice or a safety guarantee.</li>
            <li>Free-tier Render services experience cold starts and ephemeral local disk if live DynamoDB is not attached.</li>
          </ul>
        </section>
      </div>
    </div>
  )
}
