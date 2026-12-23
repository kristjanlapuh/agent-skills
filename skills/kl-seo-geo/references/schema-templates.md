# Schema.org JSON-LD Templates (`kl-seo-geo`)

Insert validated JSON-LD blocks inside `<head>` or at the end of `<body>` as:
`<script type="application/ld+json">{ ... }</script>`.

## Anti-Hallucination & Google Search Rules

1. Place `datePublished` and `dateModified` **only** on `CreativeWork` types (`Article`, `BlogPosting`), never on `LocalBusiness`, `Organization`, or `Person`.
2. In `ItemList` or `FAQPage`, include **only** content that is visibly rendered on the page to human users.
3. Always specify explicit **ISO 4217** currency codes (`USD`, `EUR`, `GBP`, `AUD`, `CAD`, `JPY`, etc.) matching the displayed price.
4. Keep structured data proportional: JSON-LD is **not** required for Google AI Overviews or AI Mode, and never replaces clear visible text. Use it for rich result eligibility and unambiguous entity definition.

---

## 1. Root `@graph` (`WebSite` + `Organization`)

Provides Google's Site Name signal (`WebSite`) alongside the legal entity and cross-source `sameAs` anchors (`Organization`).

```json
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "WebSite",
      "@id": "https://example.com/#website",
      "url": "https://example.com/",
      "name": "Example Corp",
      "alternateName": "example.com",
      "publisher": {
        "@id": "https://example.com/#organization"
      }
    },
    {
      "@type": "Organization",
      "@id": "https://example.com/#organization",
      "name": "Example Corp",
      "url": "https://example.com/",
      "logo": {
        "@type": "ImageObject",
        "url": "https://example.com/assets/logo.png"
      },
      "sameAs": [
        "https://www.linkedin.com/company/example-corp/",
        "https://github.com/example-corp",
        "https://www.g2.com/products/example-corp/reviews",
        "https://www.trustpilot.com/review/example.com",
        "https://clutch.co/profile/example-corp"
      ]
    }
  ]
}
```

---

## 2. Lodging / Hospitality (`LodgingBusiness`)

For apartments, hotels, guesthouses, and vacation rentals.

```json
{
  "@context": "https://schema.org",
  "@type": "LodgingBusiness",
  "@id": "https://example.com/#lodging",
  "name": "Example Suites",
  "description": "Modern serviced suites near downtown with private parking and fast Wi-Fi.",
  "url": "https://example.com/",
  "telephone": "+1-555-0100",
  "email": "hello@example.com",
  "image": "https://example.com/assets/suite.jpg",
  "priceRange": "$$",
  "currenciesAccepted": "USD",
  "address": {
    "@type": "PostalAddress",
    "streetAddress": "123 Harbor Street",
    "addressLocality": "Portland",
    "addressRegion": "OR",
    "postalCode": "97201",
    "addressCountry": "US"
  },
  "geo": {
    "@type": "GeoCoordinates",
    "latitude": 45.5152,
    "longitude": -122.6784
  },
  "checkinTime": "15:00",
  "checkoutTime": "11:00",
  "amenityFeature": [
    { "@type": "LocationFeatureSpecification", "name": "Free Wi-Fi", "value": true },
    { "@type": "LocationFeatureSpecification", "name": "Private parking", "value": true },
    { "@type": "LocationFeatureSpecification", "name": "Air conditioning", "value": true }
  ],
  "sameAs": [
    "https://maps.google.com/?cid=YOUR_GOOGLE_MAPS_CID",
    "https://www.yelp.com/biz/example-suites"
  ]
}
```

---

## 3. Local Business / Services (`LocalBusiness` / `ProfessionalService`)

For studios, clinics, trades, law firms, consultancies, and regional service providers.

```json
{
  "@context": "https://schema.org",
  "@type": "ProfessionalService",
  "@id": "https://example.com/#business",
  "name": "Example Advisory LLC",
  "url": "https://example.com/",
  "telephone": "+44-20-7946-0192",
  "email": "contact@example.com",
  "address": {
    "@type": "PostalAddress",
    "streetAddress": "10 Market Road",
    "addressLocality": "London",
    "postalCode": "EC1A 1BB",
    "addressCountry": "GB"
  },
  "geo": {
    "@type": "GeoCoordinates",
    "latitude": 51.5074,
    "longitude": -0.1278
  },
  "openingHours": "Mo-Fr 09:00-17:30",
  "priceRange": "$$",
  "sameAs": [
    "https://maps.google.com/?cid=YOUR_GOOGLE_MAPS_CID",
    "https://www.bbb.org/us/example",
    "https://www.capterra.com/p/000000/Example/",
    "https://www.sortlist.com/agency/example"
  ]
}
```

---

## 4. Product & Offer (`Product`)

For e-commerce catalogs and direct-to-consumer product pages (replace `USD` with the actual ISO 4217 currency such as `EUR`, `GBP`, `CAD`, `AUD`, or `JPY`).

```json
{
  "@context": "https://schema.org",
  "@type": "Product",
  "name": "Example Wireless Headphones",
  "image": ["https://example.com/assets/product.jpg"],
  "description": "Closed-back wireless studio headphones with 40-hour battery life.",
  "sku": "SKU-12345",
  "offers": {
    "@type": "Offer",
    "url": "https://example.com/products/wireless-headphones",
    "priceCurrency": "USD",
    "price": "199.00",
    "availability": "https://schema.org/InStock"
  }
}
```

---

## 5. Article / Blog Post (`Article` / `BlogPosting`)

Include `image`, `datePublished`, `dateModified`, `mainEntityOfPage`, `author`, and `publisher` (with `logo`) to satisfy rich result checks.

```json
{
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": "Practical Guide to Technical Search Audits",
  "image": ["https://example.com/assets/article-cover.jpg"],
  "datePublished": "2026-05-10T08:00:00Z",
  "dateModified": "2026-05-12T10:30:00Z",
  "mainEntityOfPage": {
    "@type": "WebPage",
    "@id": "https://example.com/blog/technical-search-audits"
  },
  "author": {
    "@type": "Person",
    "name": "Alex Rivera",
    "sameAs": ["https://www.linkedin.com/in/alex-rivera-example/"]
  },
  "publisher": {
    "@type": "Organization",
    "name": "Example Corp",
    "logo": {
      "@type": "ImageObject",
      "url": "https://example.com/assets/logo.png"
    }
  }
}
```

---

## 6. Breadcrumbs (`BreadcrumbList`)

Communicates page hierarchy for search result trails.

```json
{
  "@context": "https://schema.org",
  "@type": "BreadcrumbList",
  "itemListElement": [
    {
      "@type": "ListItem",
      "position": 1,
      "name": "Home",
      "item": "https://example.com/"
    },
    {
      "@type": "ListItem",
      "position": 2,
      "name": "Services",
      "item": "https://example.com/services"
    }
  ]
}
```

---

## 7. FAQ (`FAQPage`, Optional)

> Note: Google restricts `FAQPage` rich results to select authoritative sites, and schema is not required for AI Overviews. Use it only to cleanly describe real Q&A content visibly displayed on the page.

```json
{
  "@context": "https://schema.org",
  "@type": "FAQPage",
  "mainEntity": [
    {
      "@type": "Question",
      "name": "What is your cancellation policy?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Free cancellation is available up to 7 days before arrival. Bookings require a 30% deposit."
      }
    },
    {
      "@type": "Question",
      "name": "Which currencies do you accept?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Payments are supported in USD, EUR, and GBP depending on the selected storefront region."
      }
    }
  ]
}
```
