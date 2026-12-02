/** The mark of the WildINTEL project — a ring — without its name (#294), in two drawings: the brush ring of the footer, in the colour of the text, and the ring with
 * circuit nodes, green on the dark of the icon of the app, that goes to the left of it. Drawn here, not taken from the logo files of the project. */

/** A ring made of a few strokes that do not quite meet, as brushed. In the colour of the text around it. */
export function RingMark({ size = 20, className = '' }: { size?: number; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" fill="none" stroke="currentColor" strokeLinecap="round" aria-hidden="true" className={className}>
      <ellipse cx="32" cy="32" rx="27" ry="25.5" strokeWidth="2.4" transform="rotate(-24 32 32)" strokeDasharray="150 20" />
      <ellipse cx="31" cy="33" rx="24.5" ry="25.5" strokeWidth="3.2" transform="rotate(38 31 33)" strokeDasharray="140 16" />
      <ellipse cx="33" cy="31.5" rx="22" ry="21" strokeWidth="1.8" transform="rotate(-70 33 31.5)" strokeDasharray="120 14" />
      <ellipse cx="32" cy="32" rx="18" ry="19" strokeWidth="1.2" transform="rotate(12 32 32)" strokeDasharray="100 10" />
    </svg>
  )
}

/** The ring with circuit nodes: a thin outer ring open at the top and at the bottom, where two dots end it, and a thick brushed ring inside. */
export function CircuitRingMark({ size = 48, color = '#35d884', className = '' }: { size?: number; color?: string; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" fill="none" stroke={color} strokeLinecap="round" aria-hidden="true" className={className}>
      <path d="M35.8 5.3 A27 27 0 0 1 35.8 58.7" strokeWidth="1.6" />
      <path d="M28.2 58.7 A27 27 0 0 1 28.2 5.3" strokeWidth="1.6" />
      <circle cx="38.6" cy="5.1" r="1.5" fill={color} stroke="none" />
      <circle cx="25.4" cy="5.1" r="1.5" fill={color} stroke="none" />
      <circle cx="38.6" cy="58.9" r="1.5" fill={color} stroke="none" />
      <circle cx="25.4" cy="58.9" r="1.5" fill={color} stroke="none" />
      <ellipse cx="32" cy="32" rx="20" ry="19.4" strokeWidth="4.6" transform="rotate(-20 32 32)" strokeDasharray="118 8" />
      <ellipse cx="31.2" cy="32.8" rx="16.4" ry="17.2" strokeWidth="1.8" transform="rotate(48 31.2 32.8)" strokeDasharray="96 10" />
      <ellipse cx="32.6" cy="31.4" rx="23.2" ry="22.4" strokeWidth="1.2" transform="rotate(-62 32.6 31.4)" strokeDasharray="130 12" />
    </svg>
  )
}

/** The ring as an icon like the one of the app — the same dark green square —, to put on the left of it: always the ring of the WildINTEL project, then the lynx. */
export function WildintelIcon({ size = 48, className = '' }: { size?: number; className?: string }) {
  return (
    <span aria-hidden="true" style={{ width: size, height: size }} className={`flex shrink-0 items-center justify-center overflow-hidden rounded-xl bg-[#092822] ${className}`}>
      <CircuitRingMark size={Math.round(size * 0.84)} />
    </span>
  )
}

/** The ring and the name of the project, as its logo: the brush ring and WildINTEL in a light face, in the colour of the text around it — grey on the dark theme. */
export function WildintelWordmark({ size = 22, className = '' }: { size?: number; className?: string }) {
  return (
    <span className={`inline-flex items-center gap-2 font-light tracking-wide leading-none ${className}`} style={{ fontSize: size }}>
      <RingMark size={Math.round(size * 1.35)} />
      <span>WildINTEL</span>
    </span>
  )
}
