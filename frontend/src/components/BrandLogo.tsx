export function BrandLogo({ size = 34 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 40 40"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="forgeGrad" x1="4" y1="4" x2="36" y2="36" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="var(--accent-primary)" />
          <stop offset="100%" stopColor="var(--accent-secondary)" />
        </linearGradient>
      </defs>
      <rect x="2" y="2" width="36" height="36" rx="10" fill="url(#forgeGrad)" fillOpacity="0.14" stroke="url(#forgeGrad)" strokeWidth="1.6" />
      {/* Connected agent nodes */}
      <circle cx="12" cy="13" r="3" fill="var(--accent-primary)" />
      <circle cx="28" cy="13" r="3" fill="var(--accent-secondary)" />
      <circle cx="20" cy="29" r="3.2" fill="var(--accent-primary)" />
      <path d="M14.5 14.5L18.5 26.2M25.5 14.5L21.5 26.2M15 13H25" stroke="url(#forgeGrad)" strokeWidth="1.7" strokeLinecap="round" />
      {/* Central forge spark */}
      <path d="M20 7.5L21.5 11.5L25 13L21.5 14.5L20 18.5L18.5 14.5L15 13L18.5 11.5L20 7.5Z" fill="var(--accent-secondary)" />
    </svg>
  )
}
