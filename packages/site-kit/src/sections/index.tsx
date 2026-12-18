import { ActionLink, Icon, Img, Stars, Txt, textOf } from "../text";
import type {
  AboutProps,
  ContactProps,
  FaqProps,
  FloatProps,
  FooterProps,
  GalleryProps,
  HeroProps,
  HoursMapProps,
  MenuProps,
  Mode,
  OfferingsProps,
  PriceTableProps,
  PricedItem,
  QuoteProps,
  ReviewsProps,
  ServiceAreaProps,
  ServicesProps,
  StickyProps,
} from "../types";

type P<X> = { p: X; variant: string; mode: Mode };

function SectionTitle({ title, intro, mode }: { title: any; intro?: any; mode: Mode }) {
  return (
    <header className="dk-section-head">
      <Txt v={title} mode={mode} as="h2" className="dk-h2" />
      <Txt v={intro} mode={mode} as="p" className="dk-lead" />
    </header>
  );
}

export function Hero({ p, variant, mode }: P<HeroProps>) {
  return (
    <div className={`dk-hero dk-hero--${variant} ${p.image ? "" : "dk-hero--noimg"}`}>
      {p.image && (
        <div className="dk-hero-media">
          <Img img={p.image} eager sizes="(min-width: 768px) 50vw, 100vw" />
        </div>
      )}
      <div className="dk-hero-body">
        <Txt v={p.eyebrow} mode={mode} as="p" className="dk-eyebrow" />
        <Txt v={p.headline} mode={mode} as="h1" className="dk-h1" />
        <Txt v={p.quote_credit} mode={mode} as="p" className="dk-quote-credit" />
        <Txt v={p.subheadline} mode={mode} as="p" className="dk-hero-sub" />
        {p.rating && (
          <p className="dk-hero-rating">
            <Stars value={p.rating.value} /> <span>{p.rating.label}</span>
          </p>
        )}
        <div className="dk-actions">
          <ActionLink a={p.cta} />
          {p.secondary_cta && <ActionLink a={p.secondary_cta} variant="secondary" />}
        </div>
        <Txt v={p.status_line} mode={mode} as="p" className="dk-status" />
      </div>
    </div>
  );
}

export function AboutStory({ p, variant, mode }: P<AboutProps>) {
  return (
    <div className={`dk-container dk-about dk-about--${variant} ${p.image ? "" : "dk-about--noimg"}`}>
      {p.image && (
        <div className="dk-about-media">
          <Img img={p.image} sizes="(min-width: 768px) 40vw, 100vw" />
        </div>
      )}
      <div className="dk-about-body">
        <Txt v={p.title} mode={mode} as="h2" className="dk-h2" />
        <Txt v={p.body} mode={mode} as="p" className="dk-body-lg" />
        {!!p.facts?.length && (
          <dl className="dk-facts">
            {p.facts.map((f) => (
              <div key={f.label}>
                <dt>{f.label}</dt>
                <dd>{f.value}</dd>
              </div>
            ))}
          </dl>
        )}
      </div>
    </div>
  );
}

export function OwnerQuote({ p, variant, mode }: P<QuoteProps>) {
  return (
    <figure className={`dk-container dk-quote dk-quote--${variant}`}>
      <blockquote>
        <p>{p.quote}</p>
      </blockquote>
      <figcaption>
        <Txt v={p.attribution} mode={mode} />
        <Txt v={p.credit_label} mode={mode} className="dk-quote-badge" />
      </figcaption>
    </figure>
  );
}

function ItemCard({ it, mode }: { it: PricedItem; mode: Mode }) {
  return (
    <li className="dk-card dk-item">
      {it.image && (
        <div className="dk-item-media">
          <Img img={it.image} sizes="(min-width: 768px) 33vw, 50vw" />
        </div>
      )}
      <div className="dk-item-body">
        <div className="dk-item-top">
          <h3 className="dk-h3">{it.name}</h3>
          <Txt v={it.badge} mode={mode} className="dk-badge" />
        </div>
        <Txt v={it.description} mode={mode} as="p" className="dk-muted" />
        <Txt v={it.price_text} mode={mode} as="p" className="dk-price" />
      </div>
    </li>
  );
}

export function OfferingsGrid({ p, variant, mode }: P<OfferingsProps>) {
  return (
    <div className="dk-container">
      <SectionTitle title={p.title} intro={p.intro} mode={mode} />
      <ul className={`dk-grid dk-grid--${variant}`}>
        {p.items.map((it) => (
          <ItemCard key={it.name} it={it} mode={mode} />
        ))}
      </ul>
      <Txt v={p.note} mode={mode} as="p" className="dk-note" />
    </div>
  );
}

function PriceRow({ it, mode }: { it: PricedItem; mode: Mode }) {
  return (
    <li className="dk-row">
      <span className="dk-row-name">
        {it.name}
        <Txt v={it.badge} mode={mode} className="dk-badge" />
        <Txt v={it.description} mode={mode} as="small" className="dk-muted dk-row-desc" />
      </span>
      <span className="dk-row-dots" aria-hidden="true" />
      <Txt v={it.price_text} mode={mode} className="dk-row-price" />
    </li>
  );
}

export function MenuList({ p, variant, mode }: P<MenuProps>) {
  return (
    <div className="dk-container">
      <SectionTitle title={p.title} intro={p.intro} mode={mode} />
      <div className={`dk-menu dk-menu--${variant}`}>
        {p.groups.map((g) => (
          <section key={g.name} className="dk-menu-group">
            {g.name && <h3 className="dk-h3 dk-menu-group-title">{g.name}</h3>}
            <ul className="dk-rows">
              {g.items.map((it) => (
                <PriceRow key={it.name} it={it} mode={mode} />
              ))}
            </ul>
          </section>
        ))}
      </div>
      <Txt v={p.note} mode={mode} as="p" className="dk-note" />
    </div>
  );
}

export function PriceTable({ p, variant, mode }: P<PriceTableProps>) {
  if (variant === "cards") return <OfferingsGrid p={{ title: p.title, intro: p.intro, items: p.rows, note: p.note }} variant="compact" mode={mode} />;
  return (
    <div className="dk-container">
      <SectionTitle title={p.title} intro={p.intro} mode={mode} />
      <table className="dk-table">
        {p.headers && (
          <thead>
            <tr>
              <th scope="col">{p.headers.item}</th>
              <th scope="col">{p.headers.price}</th>
            </tr>
          </thead>
        )}
        <tbody>
          {p.rows.map((r) => (
            <tr key={r.name}>
              <th scope="row">
                {r.name}
                <Txt v={r.badge} mode={mode} className="dk-badge" />
                <Txt v={r.description} mode={mode} as="small" className="dk-muted dk-row-desc" />
              </th>
              <td>
                <Txt v={r.price_text} mode={mode} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <Txt v={p.note} mode={mode} as="p" className="dk-note" />
    </div>
  );
}

export function ServicesWithBooking({ p, variant, mode }: P<ServicesProps>) {
  const b = p.booking;
  return (
    <div className="dk-container">
      <SectionTitle title={p.title} intro={p.intro} mode={mode} />
      <ul className={variant === "cards" ? "dk-grid dk-grid--compact" : "dk-rows dk-rows--services"}>
        {p.items.map((it) =>
          variant === "cards" ? (
            <ItemCard key={it.name} it={it} mode={mode} />
          ) : (
            <li key={it.name} className="dk-row">
              <span className="dk-row-name">
                {it.name}
                <Txt v={it.badge} mode={mode} className="dk-badge" />
                <Txt v={it.duration} mode={mode} as="small" className="dk-muted dk-row-desc" />
              </span>
              <span className="dk-row-dots" aria-hidden="true" />
              <Txt v={it.price_text} mode={mode} className="dk-row-price" />
            </li>
          ),
        )}
      </ul>
      <Txt v={p.note} mode={mode} as="p" className="dk-note" />
      {b?.enabled && (
        <div className="dk-booking dk-card" data-dk-booking data-labels={JSON.stringify(b.labels)}>
          <ActionLink a={b.cta} />
          <form className="dk-form dk-booking-form" data-dk-form="booking" hidden>
            <fieldset>
              <legend className="dk-h3">{b.labels.pick_slot}</legend>
              <div className="dk-slots" data-dk-slots role="radiogroup" />
            </fieldset>
            <label>
              <span>{b.labels.name}</span>
              <input name="name" required maxLength={80} autoComplete="name" />
            </label>
            <label>
              <span>{b.labels.phone}</span>
              <input name="phone" required inputMode="tel" maxLength={20} autoComplete="tel" />
            </label>
            <input name="website" className="dk-hp" tabIndex={-1} autoComplete="off" aria-hidden="true" />
            <button type="submit" className="dk-btn dk-btn-primary">
              {b.labels.submit}
            </button>
            <p className="dk-form-status" role="status" />
          </form>
        </div>
      )}
    </div>
  );
}

export function Gallery({ p, variant, mode }: P<GalleryProps>) {
  return (
    <div className="dk-container">
      <SectionTitle title={p.title} mode={mode} />
      <ul className={`dk-gallery dk-gallery--${variant}`}>
        {p.images.map((img) => (
          <li key={img.src}>
            <Img img={img} sizes="(min-width: 768px) 33vw, 50vw" />
            {img.attribution && <small className="dk-credit">{img.attribution}</small>}
          </li>
        ))}
      </ul>
      <Txt v={p.stock_note} mode={mode} as="p" className="dk-note" />
    </div>
  );
}

export function Reviews({ p, variant, mode }: P<ReviewsProps>) {
  return (
    <div className="dk-container">
      <header className="dk-section-head">
        <Txt v={p.title} mode={mode} as="h2" className="dk-h2" />
        {p.rating && (
          <p className="dk-lead">
            <Stars value={p.rating.value} /> <span>{p.rating.label}</span>
          </p>
        )}
      </header>
      <ul className={`dk-reviews dk-reviews--${variant}`}>
        {p.items.map((r) => (
          <li key={r.id} className="dk-card dk-review" data-review-id={r.id}>
            {r.rating ? <Stars value={r.rating} /> : null}
            <blockquote>
              <p>{r.text}</p>
            </blockquote>
            <p className="dk-review-meta">
              <strong>{r.author}</strong>
              <span>
                {r.source_label}
                {r.date ? ` · ${r.date}` : ""}
              </span>
            </p>
          </li>
        ))}
      </ul>
      <Txt v={p.source_note} mode={mode} as="p" className="dk-note" />
    </div>
  );
}

export function HoursLocationMap({ p, variant, mode }: P<HoursMapProps>) {
  return (
    <div className={`dk-container dk-visit dk-visit--${variant}`}>
      <div className="dk-visit-info">
        <Txt v={p.title} mode={mode} as="h2" className="dk-h2" />
        <Txt v={p.today_status} mode={mode} as="p" className="dk-status dk-status--today" />
        <address className="dk-address">
          <Icon name="directions" />
          <Txt v={p.address} mode={mode} />
        </address>
        <Txt v={p.landmark} mode={mode} as="p" className="dk-muted" />
        <Txt v={p.parking} mode={mode} as="p" className="dk-muted" />
        {p.directions && (
          <div className="dk-actions">
            <ActionLink a={p.directions} variant="secondary" />
          </div>
        )}
      </div>
      <div className="dk-visit-hours dk-card">
        <Txt v={p.hours_title} mode={mode} as="h3" className="dk-h3" />
        {p.hours.length > 0 ? (
          <table className="dk-hours">
            <tbody>
              {p.hours.map((h) => (
                <tr key={h.day} className={h.is_today ? "is-today" : ""}>
                  <th scope="row">{h.day}</th>
                  <td>{h.text}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : null}
        <Txt v={p.hours_note} mode={mode} as="p" className="dk-note" />
      </div>
      {p.map && (
        <div className="dk-map" data-dk-map data-lat={p.map.lat} data-lng={p.map.lng} data-label={p.map.label}>
          <button type="button" className="dk-btn dk-btn-ghost" data-dk-map-show>
            <Icon name="directions" /> {p.map.show_label}
          </button>
        </div>
      )}
    </div>
  );
}

export function ServiceArea({ p, variant, mode }: P<ServiceAreaProps>) {
  return (
    <div className="dk-container">
      <SectionTitle title={p.title} intro={p.intro} mode={mode} />
      <ul className={`dk-areas dk-areas--${variant}`}>
        {p.areas.map((a) => (
          <li key={a}>{a}</li>
        ))}
      </ul>
      <Txt v={p.note} mode={mode} as="p" className="dk-note" />
    </div>
  );
}

export function Faq({ p, variant, mode }: P<FaqProps>) {
  return (
    <div className="dk-container dk-narrow">
      <SectionTitle title={p.title} mode={mode} />
      <div className={`dk-faq dk-faq--${variant}`}>
        {p.items.map((f) =>
          variant === "accordion" ? (
            <details key={f.q} className="dk-faq-item">
              <summary>{f.q}</summary>
              <p>{f.a}</p>
            </details>
          ) : (
            <div key={f.q} className="dk-faq-item">
              <h3 className="dk-h3">{f.q}</h3>
              <p>{f.a}</p>
            </div>
          ),
        )}
      </div>
    </div>
  );
}

export function ContactCta({ p, variant, mode }: P<ContactProps>) {
  const f = p.form;
  return (
    <div className={`dk-contact dk-contact--${variant}`}>
      <div className="dk-container dk-contact-inner">
        <div>
          <Txt v={p.title} mode={mode} as="h2" className="dk-h2" />
          <Txt v={p.body} mode={mode} as="p" className="dk-lead" />
          <div className="dk-actions">
            {p.actions.map((a, i) => (
              <ActionLink key={a.type + i} a={a} variant={i === 0 ? "primary" : "secondary"} />
            ))}
          </div>
        </div>
        {f?.enabled && (
          <form className="dk-form dk-card" data-dk-form={f.kind} data-labels={JSON.stringify(f.labels)}>
            <label>
              <span>{f.labels.name}</span>
              <input name="name" required maxLength={80} autoComplete="name" />
            </label>
            <label>
              <span>{f.labels.phone}</span>
              <input name="phone" required inputMode="tel" maxLength={20} autoComplete="tel" />
            </label>
            {f.kind === "contact" && (
              <label>
                <span>{f.labels.message}</span>
                <textarea name="message" rows={3} maxLength={1000} />
              </label>
            )}
            <input name="website" className="dk-hp" tabIndex={-1} autoComplete="off" aria-hidden="true" />
            <button type="submit" className="dk-btn dk-btn-primary">
              {f.labels.submit}
            </button>
            <p className="dk-form-status" role="status" />
          </form>
        )}
      </div>
    </div>
  );
}

export function WhatsappFloat({ p }: P<FloatProps>) {
  return (
    <a href={p.href} className="dk-wa-float" aria-label={p.label} data-dk-cta="whatsapp" target="_blank" rel="noopener">
      <Icon name="whatsapp" size={28} />
    </a>
  );
}

export function StickyCallBar({ p }: P<StickyProps>) {
  return (
    <nav className="dk-sticky" aria-label={p.actions.map((a) => a.label).join(", ")}>
      {p.actions.map((a, i) => (
        <a key={a.type + i} href={a.href} className={`dk-sticky-btn ${i === 0 ? "is-primary" : ""}`} data-dk-cta={a.type}>
          <Icon name={a.type} />
          <span>{a.label}</span>
        </a>
      ))}
    </nav>
  );
}

export function Footer({ p, mode }: P<FooterProps>) {
  return (
    <footer className="dk-footer">
      <div className="dk-container dk-footer-inner">
        <div>
          <p className="dk-footer-name">{p.name}</p>
          <Txt v={p.tagline} mode={mode} as="p" className="dk-muted" />
        </div>
        <div className="dk-footer-contact">
          <Txt v={p.address} mode={mode} as="p" />
          <Txt v={p.phone} mode={mode} as="p" />
        </div>
        {p.links.length > 0 && (
          <ul className="dk-footer-links">
            {p.links.map((l) => (
              <li key={l.href}>
                <a href={l.href} target="_blank" rel="noopener">
                  {l.label}
                </a>
              </li>
            ))}
          </ul>
        )}
      </div>
      {(p.credits.length > 0 || p.made_with) && (
        <div className="dk-container dk-footer-fine">
          {p.credits.map((c) => (
            <small key={c}>{c}</small>
          ))}
          {p.made_with && <small>{p.made_with}</small>}
        </div>
      )}
    </footer>
  );
}

export const SECTIONS: Record<string, (props: P<any>) => React.ReactElement | null> = {
  hero: Hero,
  about_story: AboutStory,
  owner_quote: OwnerQuote,
  offerings_grid: OfferingsGrid,
  menu_list: MenuList,
  price_table: PriceTable,
  services_with_booking: ServicesWithBooking,
  gallery: Gallery,
  reviews: Reviews,
  hours_location_map: HoursLocationMap,
  service_area: ServiceArea,
  faq: Faq,
  contact_cta: ContactCta,
  whatsapp_float_button: WhatsappFloat,
  sticky_call_bar: StickyCallBar,
  footer: Footer,
};

export { textOf };
