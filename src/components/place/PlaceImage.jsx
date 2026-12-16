import { useState } from "react";
import { FaCamera } from "react-icons/fa";
import { results as resultsCopy } from "../../lib/copy";
import { getPlacePhoto } from "../../lib/placeIdentity";

/**
 * A place's own photo, or an honest "No photo yet" panel when it has none or the link fails.
 * The photo's credit (author, licence, source) comes from the API as place.image_credit and
 * is the image's tooltip here; PlaceHero also shows it as a link. (Cards are links
 * themselves, so they can't hold the credit link.)
 */
export default function PlaceImage({ place, className = "", label = true }) {
  const photo = getPlacePhoto(place);
  const [failed, setFailed] = useState(false);
  const credit = place?.image_credit;

  if (!photo || failed) {
    return (
      <div
        className={`${className} flex flex-col items-center justify-center gap-2 bg-gradient-to-br from-kijiji-elevated to-kijiji-deep text-muted`}
        role="img"
        aria-label={`${place?.name || "Place"}: ${resultsCopy.noPhoto}`}
      >
        <FaCamera className="text-2xl opacity-50" aria-hidden="true" />
        {label && (
          <span className="text-xs uppercase tracking-wide">
            {place?.category ? `${place.category} · ` : ""}
            {resultsCopy.noPhoto}
          </span>
        )}
      </div>
    );
  }

  // A chain's logo, shown whole on a light panel rather than cropped like a photo.
  const isLogo = credit?.kind === "brand";

  return (
    <div className={`${className} ${isLogo ? "bg-white/90 flex items-center justify-center" : ""}`}>
      <img
        src={photo}
        alt={isLogo ? `${place?.name || "Brand"} logo` : place?.name || ""}
        title={credit?.text || undefined}
        onError={() => setFailed(true)}
        className={isLogo ? "max-w-[60%] max-h-[55%] object-contain" : "w-full h-full object-cover"}
        loading="lazy"
      />
    </div>
  );
}
