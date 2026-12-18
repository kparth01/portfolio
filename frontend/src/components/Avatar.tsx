export const PHOTO_URL = "/parth.webp";

/** Parth's headshot in a circle with the site's pink → violet → blue gradient ring. */
export default function Avatar({ size = 32, ring = 2, className = "" }: { size?: number; ring?: number; className?: string }) {
  return (
    <span
      className={`inline-block shrink-0 rounded-full bg-gradient-to-br from-g-pink via-g-violet to-g-blue ${className}`}
      style={{ width: size, height: size, padding: ring }}
      aria-hidden
    >
      <img
        src={PHOTO_URL}
        alt=""
        width={size}
        height={size}
        decoding="async"
        className="h-full w-full rounded-full object-cover"
      />
    </span>
  );
}
