export default function Logo({ size = 32 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true">
      <rect width="32" height="32" rx="9" fill="#00AEEF" />
      <path d="M9 21.5c1.6 1.7 3.8 2.5 6.3 2.5 3.2 0 5.2-1.5 5.2-3.7 0-2-1.4-3-4.3-3.6l-1.7-.4c-1.4-.3-2-.8-2-1.6 0-1 .9-1.7 2.4-1.7 1.4 0 2.6.5 3.7 1.5l1.9-2.1C18.9 9.2 17 8.5 14.8 8.5c-3 0-5 1.5-5 3.7 0 2 1.4 3.1 4.1 3.7l1.7.4c1.6.4 2.2.8 2.2 1.6 0 1-1 1.7-2.6 1.7-1.7 0-3.2-.7-4.4-1.9L9 21.5z" fill="#052B3D" />
      <circle cx="24.5" cy="8.5" r="2.5" fill="#fff" />
    </svg>
  );
}
