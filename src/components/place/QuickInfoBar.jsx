import { FaClock, FaMoneyBillWave, FaHiking, FaSun } from "react-icons/fa";
import { placeDetail as copy } from "../../lib/copy";
import { getPriceLabel } from "../../lib/placeIdentity";

export default function QuickInfoBar({ place }) {
  const items = [
    { icon: FaClock, label: place.travel_time_from_nairobi || copy.quickInfo.travelTime },
    {
      icon: FaMoneyBillWave,
      label: getPriceLabel(place, { priceFree: copy.quickInfo.free }, { range: true }),
    },
    { icon: FaHiking, label: place.difficulty || copy.quickInfo.difficulty },
    { icon: FaSun, label: place.best_time || copy.quickInfo.bestTime },
  ].filter((item) => item.label);

  return (
    <div className="flex flex-wrap gap-4 py-4 border-y border-white/10">
      {items.map(({ icon: Icon, label }) => (
        <div key={label} className="flex items-center gap-2 text-sm">
          <Icon className="text-kijiji-accent shrink-0" />
          <span className="text-kijiji-text">{label}</span>
        </div>
      ))}
    </div>
  );
}
