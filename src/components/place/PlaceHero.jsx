import { useNavigate } from "react-router-dom";
import { FaArrowLeft, FaHeart, FaRegHeart } from "react-icons/fa";

import PlaceImage from "./PlaceImage";

export default function PlaceHero({ place, saved, onSave }) {
  const navigate = useNavigate();

  return (
    <div className="relative h-[50vh] md:h-[60vh]">
      <PlaceImage place={place} className="w-full h-full" />
      <div className="absolute inset-0 bg-gradient-to-t from-kijiji-deep via-transparent to-kijiji-deep/30 pointer-events-none" />
      {place?.image_credit?.text && (
        <a
          href={place.image_credit.url || undefined}
          target="_blank"
          rel="noopener noreferrer"
          className="absolute bottom-3 right-3 max-w-[80%] truncate rounded px-2 py-0.5 text-[11px] bg-black/55 text-white/85 hover:text-white"
        >
          {place.image_credit.text}
        </a>
      )}
      <button
        type="button"
        onClick={() => navigate(-1)}
        className="absolute top-4 left-4 p-3 rounded-full glass text-kijiji-text"
      >
        <FaArrowLeft />
      </button>
      {onSave && (
        <button
          type="button"
          onClick={onSave}
          className="absolute top-4 right-4 p-3 rounded-full glass text-kijiji-accent"
        >
          {saved ? <FaHeart /> : <FaRegHeart />}
        </button>
      )}
    </div>
  );
}
