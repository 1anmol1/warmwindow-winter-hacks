import { useCallback, useEffect, useRef, useState } from 'react'
import {
  Accessibility,
  CalendarCheck,
  CheckCircle2,
  Database,
  FlaskConical,
  Sliders,
  Ticket,
  Type,
  X,
} from 'lucide-react'
import { api } from './lib/api'
import { COPY } from './lib/i18n'
import type { AppMeta, Language, TabId, VenueStateView, WeatherContext } from './types'
import { BrandMark } from './components/Brand'
import { ReserveView } from './components/ReserveView'
import { MyPassView } from './components/MyPassView'
import { DemoLabView } from './components/DemoLabView'
import { CoordinatorView } from './components/CoordinatorView'
import { ArchitectureView } from './components/ArchitectureView'

export function App() {
  const [tab, setTab] = useState<TabId>('reserve')
  const [lang, setLang] = useState<Language>(() => {
    const saved = localStorage.getItem('ww_lang')
    return saved === 'hi' || saved === 'mr' ? saved : 'en'
  })
  const [seniorMode, setSeniorMode] = useState<boolean>(() => localStorage.getItem('ww_senior') === '1')
  const [meta, setMeta] = useState<AppMeta | null>(null)
  const [venueId, setVenueId] = useState<string>('pune-pension')
  const [venueState, setVenueState] = useState<VenueStateView | null>(null)
  const [weather, setWeather] = useState<WeatherContext | null>(null)
  const [lastSyncedAt, setLastSyncedAt] = useState<string | null>(null)
  const [syncing, setSyncing] = useState(false)
  const [loading, setLoading] = useState(true)
  const [slowStart, setSlowStart] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [announcement, setAnnouncement] = useState('')
  const [toast, setToast] = useState<{ msg: string; kind: 'ok' | 'err' } | null>(null)
  const toastTimerRef = useRef<number | null>(null)
  const weatherFetchRef = useRef<number>(0)
  const syncInFlightRef = useRef(false)

  const t = COPY[lang]

  useEffect(() => {
    document.documentElement.classList.toggle('senior-mode', seniorMode)
    document.body.classList.toggle('senior-mode', seniorMode)
    localStorage.setItem('ww_senior', seniorMode ? '1' : '0')
  }, [seniorMode])

  useEffect(() => {
    localStorage.setItem('ww_lang', lang)
    document.documentElement.lang = lang
  }, [lang])

  const loadVenue = useCallback(async (id: string, includeWeather?: boolean) => {
    if (syncInFlightRef.current) return
    syncInFlightRef.current = true
    setSyncing(true)
    const shouldFetchWeather =
      includeWeather === true || Date.now() - weatherFetchRef.current > 60_000
    try {
      const res = await api.getVenueState(id, shouldFetchWeather, 'live')
      setVenueState(res.state)
      setLastSyncedAt(new Date().toISOString())
      if (res.weather) {
        setWeather(res.weather)
        weatherFetchRef.current = Date.now()
      }
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to reach WarmWindow backend.')
    } finally {
      syncInFlightRef.current = false
      setSyncing(false)
      setLoading(false)
    }
  }, [])

  const applyLiveState = useCallback((next: VenueStateView) => {
    setVenueState(next)
    setLastSyncedAt(new Date().toISOString())
  }, [])

  const bootstrap = useCallback(() => {
    setLoading(true)
    setError(null)
    setSlowStart(false)
    const slowTimer = window.setTimeout(() => setSlowStart(true), 4000)
    api
      .getMeta()
      .then((m) => {
        setMeta(m)
        const initial = m.venues[0]?.id || 'pune-pension'
        setVenueId(initial)
        return loadVenue(initial, true)
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : 'Could not load WarmWindow metadata.')
        setLoading(false)
      })
      .finally(() => {
        window.clearTimeout(slowTimer)
      })
  }, [loadVenue])

  useEffect(() => {
    bootstrap()
  }, [bootstrap])

  // Real-time cross-device sync: poll shared live DynamoDB state every 4s while tab is visible,
  // and immediately refresh on focus / visibility change so phone & Mac stay in lockstep.
  useEffect(() => {
    if (!meta) return
    const syncIfVisible = () => {
      if (document.visibilityState === 'visible') {
        void loadVenue(venueId, false)
      }
    }
    const timer = window.setInterval(syncIfVisible, 4_000)
    window.addEventListener('focus', syncIfVisible)
    document.addEventListener('visibilitychange', syncIfVisible)
    return () => {
      window.clearInterval(timer)
      window.removeEventListener('focus', syncIfVisible)
      document.removeEventListener('visibilitychange', syncIfVisible)
    }
  }, [meta, venueId, loadVenue])

  function handleSelectVenue(id: string) {
    setVenueId(id)
    setLoading(true)
    const found = meta?.venues.find((v) => v.id === id)
    if (found) announce(`Switched to ${found.short_name} (${found.city}).`)
    void loadVenue(id, true)
  }

  function announce(msg: string, kind: 'ok' | 'err' = 'ok') {
    const oneLine = msg.replace(/\s+/g, ' ').trim()
    setAnnouncement('')
    window.setTimeout(() => setAnnouncement(oneLine), 20)
    setToast({ msg: oneLine, kind })
    if (toastTimerRef.current !== null) {
      window.clearTimeout(toastTimerRef.current)
    }
    toastTimerRef.current = window.setTimeout(() => {
      setToast(null)
      toastTimerRef.current = null
    }, 3600)
  }

  useEffect(() => {
    return () => {
      if (toastTimerRef.current !== null) {
        window.clearTimeout(toastTimerRef.current)
      }
    }
  }, [])

  const navItems: Array<{ id: TabId; label: string; icon: React.ReactNode }> = [
    { id: 'reserve', label: t.navReserve, icon: <CalendarCheck size={15} /> },
    { id: 'pass', label: t.navPass, icon: <Ticket size={15} /> },
    { id: 'demo', label: t.navDemo, icon: <FlaskConical size={15} /> },
    { id: 'coordinator', label: t.navCoordinator, icon: <Sliders size={15} /> },
    { id: 'architecture', label: t.navArch, icon: <Database size={15} /> },
  ]

  return (
    <>
      <a className="skip-link" href="#main-content">
        Skip to main content
      </a>

      {/* Visually hidden screen reader live announcements */}
      <div
        role="status"
        aria-live="polite"
        aria-atomic="true"
        style={{
          position: 'absolute',
          width: 1,
          height: 1,
          overflow: 'hidden',
          clip: 'rect(0, 0, 0, 0)',
          whiteSpace: 'nowrap',
        }}
      >
        {announcement}
      </div>

      {/* Honest prototype & AWS mode banner */}
      <div className="prototype-bar">
        <div className="prototype-bar-inner">
          <span>
            <strong>Prototype · AWS Winter Hacks 2026:</strong> {t.demoNotice}
          </span>
          <span
            className={`storage-chip ${meta?.storage.is_real_aws_cloud || meta?.storage.is_official_dynamodb_local ? 'live' : ''}`}
          >
            <Database size={12} />
            {meta ? meta.storage.mode_label : 'Connecting storage…'}
          </span>
        </div>
      </div>

      <header className="site-header">
        <div className="header-inner">
          <button type="button" className="brand-btn" onClick={() => setTab('reserve')} aria-label="WarmWindow home">
            <BrandMark size={36} />
            <span className="brand-wordmark">
              <span className="brand-name">WarmWindow</span>
              <span className="brand-sub">{t.tagline}</span>
            </span>
          </button>

          <nav className="nav-tabs" aria-label="Primary navigation">
            {navItems.map((item) => (
              <button
                key={item.id}
                type="button"
                className={`nav-tab ${tab === item.id ? 'active' : ''}`}
                aria-current={tab === item.id ? 'page' : undefined}
                onClick={() => {
                  setTab(item.id)
                  announce(`Opened ${item.label}.`)
                  if (window.innerWidth <= 960) {
                    window.scrollTo({ top: 0, behavior: 'smooth' })
                  }
                }}
              >
                {item.icon}
                <span>{item.label}</span>
              </button>
            ))}
          </nav>

          <div className="header-controls">
            <select
              aria-label="Language (visitor booking flow is translated; coordinator and demo tabs are English)"
              title="Visitor booking flow is translated; coordinator and demo tabs are English"
              className="lang-select"
              value={lang}
              onChange={(e) => {
                const next = e.target.value as Language
                setLang(next)
                announce(
                  next === 'hi'
                    ? 'Booking flow switched to Hindi.'
                    : next === 'mr'
                      ? 'Booking flow switched to Marathi.'
                      : 'Language switched to English.',
                )
              }}
            >
              <option value="en">English</option>
              <option value="hi">हिन्दी (Booking)</option>
              <option value="mr">मराठी (Booking)</option>
            </select>
            <button
              type="button"
              className={`a11y-toggle ${seniorMode ? 'active' : ''}`}
              aria-pressed={seniorMode}
              onClick={() => {
                const next = !seniorMode
                setSeniorMode(next)
                announce(next ? 'Large text mode turned ON.' : 'Large text mode turned OFF.')
              }}
              title="Increase text size, contrast and button hit targets"
            >
              {seniorMode ? <Accessibility size={15} /> : <Type size={15} />}
              <span>{seniorMode ? t.seniorModeOn : t.seniorMode}</span>
            </button>
          </div>
        </div>
      </header>

      <main id="main-content" className="container">
        {meta?.storage.ephemeral_warning && (
          <div className="alert alert-warn mt-2" role="alert">
            <strong>Staging SQLite mode:</strong> This deployment is temporarily running on the local SQLite adapter
            (not AWS DynamoDB). Data resets when the container restarts.
          </div>
        )}

        {error && (
          <div className="alert alert-err mt-2" role="alert">
            <div className="space-between" style={{ width: '100%' }}>
              <span>
                <strong>Connection issue:</strong> {error}. If the free server was sleeping, give it a moment and retry.
              </span>
              <button type="button" className="btn btn-secondary btn-sm" onClick={bootstrap}>
                Retry
              </button>
            </div>
          </div>
        )}

        {loading && !venueState ? (
          <div className="panel mt-3" style={{ textAlign: 'center', padding: '3rem 1rem' }}>
            <BrandMark size={48} />
            <h2 className="mt-2">
              {slowStart
                ? 'Waking up the server, this can take up to a minute on the free plan…'
                : 'Preparing your warm window…'}
            </h2>
            <p className="muted mt-1">
              {slowStart
                ? 'Thanks for waiting — once awake, reservations respond in under a second.'
                : 'Connecting to the storage layer.'}
            </p>
            {slowStart && (
              <button type="button" className="btn btn-secondary btn-sm mt-2" onClick={bootstrap}>
                Retry connection
              </button>
            )}
          </div>
        ) : (
          <>
            {tab === 'reserve' && (
              <ReserveView
                lang={lang}
                venues={meta?.venues || []}
                selectedVenueId={venueId}
                onSelectVenue={handleSelectVenue}
                state={venueState}
                weather={weather}
                lastSyncedAt={lastSyncedAt}
                syncing={syncing}
                onStateChange={applyLiveState}
                onRefresh={() => loadVenue(venueId, false)}
                onNavigate={setTab}
                announce={announce}
              />
            )}

            {tab === 'pass' && (
              <MyPassView
                lang={lang}
                venues={meta?.venues || []}
                selectedVenueId={venueId}
                state={venueState}
                onStateChange={applyLiveState}
                announce={announce}
              />
            )}

            {tab === 'demo' && (
              <DemoLabView
                venueId={venueId}
                storageLabel={meta?.storage.mode_label || 'Boto3 SDK'}
                announce={announce}
              />
            )}

            {tab === 'coordinator' && (
              <CoordinatorView
                venueId={venueId}
                state={venueState}
                passcodeConfigured={Boolean(meta?.coordinator_passcode_configured)}
                onStateChange={applyLiveState}
                onRefresh={() => loadVenue(venueId, false)}
                announce={announce}
              />
            )}

            {tab === 'architecture' && <ArchitectureView meta={meta} />}
          </>
        )}
      </main>

      <footer className="site-footer">
        <div className="footer-inner">
          <div>
            <strong>WarmWindow 2.0</strong> — A warmer way to wait. Solo entry for{' '}
            <a href="https://www.wemakedevs.org/aws/winter" target="_blank" rel="noreferrer">
              AWS Winter Hacks 2026
            </a>{' '}
            (WeMakeDevs × AWS Builder Center).
          </div>
          <div>
            Fictional venues · Anonymous references · Weather via{' '}
            <a href="https://open-meteo.com/" target="_blank" rel="noreferrer">
              Open-Meteo
            </a>{' '}
            (CC BY 4.0)
          </div>
        </div>
      </footer>

      {toast && (
        <div
          className={`floating-toast ${toast.kind === 'err' ? 'is-err' : ''} no-print`}
          role="status"
          aria-live="polite"
        >
          <CheckCircle2 size={16} className="floating-toast-icon" aria-hidden="true" />
          <span className="floating-toast-text">{toast.msg}</span>
          <button
            type="button"
            className="floating-toast-close"
            aria-label="Dismiss update"
            onClick={() => {
              if (toastTimerRef.current !== null) {
                window.clearTimeout(toastTimerRef.current)
                toastTimerRef.current = null
              }
              setToast(null)
            }}
          >
            <X size={15} />
          </button>
        </div>
      )}
    </>
  )
}
export default App
