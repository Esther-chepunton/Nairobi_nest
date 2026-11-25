// Guides are fictional demo people, so they get initials rather than a stranger's photo.
// A real photo (avatar_url) is shown when a guide has one.
export default function GuideAvatar({ guide, size = "w-16 h-16", className = "" }) {
  if (guide.avatar_url) {
    return <img src={guide.avatar_url} alt="" className={`${size} rounded-full object-cover shrink-0 ${className}`} />;
  }
  const initials = (guide.name || "?")
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join("");
  return (
    <span
      aria-hidden="true"
      className={`${size} rounded-full shrink-0 flex items-center justify-center bg-kijiji-accent/20 border border-kijiji-accent/40 font-serif text-kijiji-text ${className}`}
    >
      {initials}
    </span>
  );
}
