import { Link } from "react-router-dom";
import GuideAvatar from "../GuideAvatar";
import { STORIES } from "../../lib/intentDefaults";
import { placeDetail as copy } from "../../lib/copy";
import StoryCard from "../discovery/StoryCard";

export default function PlaceSidebar({ guides, placeId }) {
  return (
    <aside className="space-y-8">
      {guides?.length > 0 && (
        <section>
          <h2 className="font-serif text-lg text-kijiji-text mb-4">{copy.sidebar.guides}</h2>
          <div className="space-y-3">
            {guides.slice(0, 3).map((guide) => (
              <Link
                key={guide.id}
                to={`/guides/book?guide_id=${guide.id}&place_id=${placeId}`}
                className="flex gap-3 p-3 rounded-xl glass-card hover:border-kijiji-accent/30 transition-all hover:-translate-y-0.5"
              >
                <GuideAvatar guide={guide} size="w-12 h-12" className="text-sm" />
                <div>
                  <p className="text-sm font-medium text-kijiji-text">{guide.name}</p>
                  <p className="text-xs text-kijiji-accent">{guide.specialties?.[0]}</p>
                  <p className="text-xs text-muted mt-0.5">
                    ★ {guide.rating} · KSh {guide.price_per_hour}/hr
                  </p>
                </div>
              </Link>
            ))}
          </div>
        </section>
      )}

      <section>
        <h2 className="font-serif text-lg text-kijiji-text mb-4">{copy.sidebar.stories}</h2>
        <div className="space-y-3">
          {STORIES.slice(0, 2).map((story) => (
            <StoryCard key={story.title} story={story} compact />
          ))}
        </div>
      </section>
    </aside>
  );
}
