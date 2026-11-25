import { Link } from "react-router-dom";
import { BRAND, REPO_URL, footer as footerCopy } from "../../lib/copy";
import { useAppMeta } from "../../lib/appMeta";
import { KENYA_IMAGE_CREDITS } from "../../lib/kenyaImages";

export default function Footer() {
  const isDemo = !!useAppMeta()?.demo_mode;
  return (
    <footer className="bg-kijiji-mid border-t border-white/10 py-12 px-4 md:px-8">
      <div className="max-w-7xl mx-auto grid md:grid-cols-4 gap-8">
        <div>
          <h3 className="font-serif text-2xl text-kijiji-text mb-2">{BRAND.name}</h3>
          <p className="text-sm text-muted">{footerCopy.tagline}</p>
        </div>
        <div>
          <h4 className="font-medium text-kijiji-text mb-3">{footerCopy.discover}</h4>
          <ul className="space-y-2 text-sm text-muted">
            <li><Link to="/discover">{footerCopy.links.findExperiences}</Link></li>
            <li><Link to="/results">{footerCopy.links.forYou}</Link></li>
            <li><Link to="/favorites">{footerCopy.links.collection}</Link></li>
            <li><Link to="/itineraries">{footerCopy.links.dayPlans}</Link></li>
          </ul>
        </div>
        <div>
          <h4 className="font-medium text-kijiji-text mb-3">{footerCopy.about}</h4>
          <ul className="space-y-2 text-sm text-muted">
            <li><Link to="/onboarding">{footerCopy.ourStory}</Link></li>
            <li><Link to="/auth">Sign in</Link></li>
          </ul>
        </div>
        <div>
          <h4 className="font-medium text-kijiji-text mb-3">{footerCopy.projectTitle}</h4>
          <ul className="space-y-2 text-sm text-muted">
            <li><a href={REPO_URL} target="_blank" rel="noopener noreferrer">{footerCopy.projectLinks.source}</a></li>
            <li><a href={`${REPO_URL}#demo-mode-default`} target="_blank" rel="noopener noreferrer">{footerCopy.projectLinks.demo}</a></li>
            <li><a href={`${REPO_URL}/blob/main/docs/DATA_SOURCES.md`} target="_blank" rel="noopener noreferrer">{footerCopy.projectLinks.data}</a></li>
          </ul>
        </div>
      </div>
      {isDemo && (
        <p className="max-w-3xl mx-auto text-center text-xs text-kijiji-accent mt-8">{footerCopy.demo}</p>
      )}
      <p className="text-center text-xs text-muted mt-8">{BRAND.copyright(new Date().getFullYear())}</p>
      <p className="max-w-3xl mx-auto text-center text-[11px] text-muted/70 mt-3 leading-relaxed">
        Photos via Wikimedia Commons:{" "}
        {KENYA_IMAGE_CREDITS.map((c, i) => (
          <span key={c.url}>
            {i > 0 && " · "}
            <a href={c.url} target="_blank" rel="noopener noreferrer" className="hover:underline">
              {c.subject} by {c.author} ({c.license})
            </a>
          </span>
        ))}
        . Map data © OpenStreetMap contributors.
      </p>
    </footer>
  );
}
