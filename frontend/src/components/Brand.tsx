export function BrandMark({ size = 34 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" fill="none" aria-hidden="true">
      <rect width="64" height="64" rx="16" fill="#164E52" />
      <path
        d="M16 46V28C16 19.163 23.163 12 32 12C40.837 12 48 19.163 48 28V46H16Z"
        fill="#E9B872"
      />
      <path
        d="M16 46V28C16 19.163 23.163 12 32 12C40.837 12 48 19.163 48 28V46H16Z"
        stroke="#F7F8F3"
        strokeWidth="2.5"
      />
      <line x1="32" y1="12" x2="32" y2="46" stroke="#164E52" strokeWidth="2.8" />
      <line x1="16" y1="31" x2="48" y2="31" stroke="#164E52" strokeWidth="2.8" />
      <rect x="12" y="46" width="40" height="5" rx="2.5" fill="#F7F8F3" />
      <circle cx="24" cy="23" r="3" fill="#FFF7E6" />
    </svg>
  )
}

/** Original calm winter-morning arched window SVG artwork (no stock images). */
export function WinterWindowArtwork() {
  return (
    <svg
      viewBox="0 0 380 250"
      width="100%"
      role="img"
      aria-label="Illustration of a warm lit indoor waiting room window on a calm winter morning"
      style={{ width: '100%', maxWidth: 370, height: 'auto', display: 'block' }}
    >
      <defs>
        <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#1D4D54" />
          <stop offset="100%" stopColor="#3B6D78" />
        </linearGradient>
        <linearGradient id="glow" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#FBE3B5" />
          <stop offset="100%" stopColor="#E4AE61" />
        </linearGradient>
      </defs>

      {/* Quiet winter morning backdrop */}
      <rect x="0" y="0" width="380" height="250" rx="14" fill="url(#sky)" />

      {/* Subtle distant fog bands */}
      <path d="M0 175 Q95 162 190 174 T380 170 L380 250 L0 250 Z" fill="#2A5861" opacity="0.65" />
      <path d="M0 198 Q110 186 220 198 T380 194 L380 250 L0 250 Z" fill="#163F46" />

      {/* Minimal falling snowflakes (subtle geometric) */}
      <g fill="#E6F0F2" opacity="0.72">
        <circle cx="44" cy="46" r="2.2" />
        <circle cx="78" cy="96" r="1.8" />
        <circle cx="52" cy="140" r="1.5" />
        <circle cx="316" cy="54" r="2.4" />
        <circle cx="342" cy="112" r="1.8" />
        <circle cx="298" cy="138" r="1.4" />
        <circle cx="96" cy="34" r="1.4" />
        <circle cx="272" cy="28" r="1.6" />
      </g>

      {/* Warm indoor arched window */}
      <path
        d="M116 196 V94 C116 53.13 149.13 20 190 20 C230.87 20 264 53.13 264 94 V196 Z"
        fill="url(#glow)"
        stroke="#F7F8F3"
        strokeWidth="6"
      />

      {/* Soft indoor floor glow outside the window */}
      <ellipse cx="190" cy="212" rx="92" ry="11" fill="#E9B872" opacity="0.28" />

      {/* Subtle silhouette of a comfortable indoor bench & warm lamp */}
      <rect x="148" y="152" width="84" height="8" rx="4" fill="#9A6721" opacity="0.55" />
      <rect x="155" y="160" width="6" height="32" rx="2" fill="#9A6721" opacity="0.55" />
      <rect x="219" y="160" width="6" height="32" rx="2" fill="#9A6721" opacity="0.55" />
      {/* Warm tea cup on sill */}
      <rect x="216" y="177" width="16" height="14" rx="3" fill="#164E52" />
      <path d="M232 180 C237 180 237 188 232 188" stroke="#164E52" strokeWidth="2.4" fill="none" />
      <path d="M221 173 Q220 168 223 165" stroke="#164E52" strokeWidth="1.8" strokeLinecap="round" fill="none" opacity="0.55" />
      <path d="M226 173 Q225 167 228 164" stroke="#164E52" strokeWidth="1.8" strokeLinecap="round" fill="none" opacity="0.55" />

      {/* Window mullions */}
      <line x1="190" y1="20" x2="190" y2="196" stroke="#164E52" strokeWidth="5" />
      <line x1="116" y1="114" x2="264" y2="114" stroke="#164E52" strokeWidth="5" />

      {/* Window sill */}
      <rect x="98" y="194" width="184" height="13" rx="5" fill="#F7F8F3" />

      {/* Small pine branch / winter accent */}
      <path d="M62 204 C62 186 72 172 78 162 C84 172 94 186 94 204 Z" fill="#DCE8E4" opacity="0.85" />
      <rect x="76" y="204" width="4" height="10" fill="#94ABA6" />

      {/* Crisp small label inside SVG footer */}
      <text x="190" y="232" textAnchor="middle" fill="#DCE8E4" fontSize="11" fontFamily="Plus Jakarta Sans, sans-serif" fontWeight="600">
        15-MINUTE STAGGERED INDOOR WINDOWS · IST
      </text>
    </svg>
  )
}
