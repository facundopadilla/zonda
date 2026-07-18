# Product

## Register

product

## Users

Citizens of Salta province, Argentina — all ages, wide range of tech fluency, mostly on
mid/low-end Android phones over slow mobile connections (3G common outside the capital).
They use Zonda outdoors, often under stress, during weather emergencies: Zonda wind events,
wildfires, fallen power lines, blocked roads. Secondary users: firefighters and civil-defense
staff scanning the live map, and a small admin team (desktop) triaging reports.

## Product Purpose

Let anyone report a fire or hazard in under 10 seconds and let everyone see every emergency —
citizen reports plus NASA FIRMS satellite hotspots — on one live map. Success looks like:
a scared person completes a report in 3 taps; a firefighter trusts what the map shows;
a neighborhood learns about a danger before it reaches them.

## Brand Personality

Calm urgency, civic trust, warm resilience. The tool of a capable neighbor, not a bureaucracy.
Voice: Argentine Spanish (voseo), short warm imperatives — "Reportá. Alertá. Ayudá." Never
alarmist, never cute. The interface stays composed precisely because the situation is not.

## Anti-references

- Government-portal bureaucracy: dense forms, legalese, mandatory fields walls.
- Generic SaaS dashboard aesthetics: hero metrics, identical card grids, purple gradients.
- Alarmist news-app panic UI: everything red, blinking, shouting.
- Waze's gamified clutter: mascots, points, social noise. Zonda is serious and quiet.

## Design Principles

1. **Ten seconds to reported.** Every extra tap or mandatory field costs real safety. The
   report flow is the product; everything else serves it.
2. **The map IS the app.** Chrome must earn its pixels or disappear. Floating layers stay
   minimal and thumb-reachable.
3. **Readable in sunlight, calm at night.** Light mode must survive outdoor glare; dark mode
   must not blind someone at 3 AM during an evacuation.
4. **Works on the worst phone in the province.** Low-end Android, slow network, old browser.
   Performance is an accessibility feature here.
5. **Trust through explicitness.** Status, timestamps, and source (citizen report vs satellite
   detection) are always visible. Never let the two be confused.

## Accessibility & Inclusion

WCAG 2.1 AA floor: text contrast ≥ 4.5:1 in both themes, touch targets ≥ 44×44 px,
`prefers-reduced-motion` alternatives for all animation, primary actions reachable one-handed
(bottom half of the screen), plain es-AR language (no jargon), and a report flow that requires
neither typing nor a photo — category + location is enough.
