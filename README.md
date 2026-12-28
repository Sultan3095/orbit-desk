# Orbit Desk

A modern, animated desk theme for ERPNext / Frappe **15 and 16** (one codebase), matching the Orbit POS look.

- 5 themes (Orbit, Galaxy, Galaxy Black, Light, Dark), one-click switch in the navbar, saved per user.
- AR / EN switch in the navbar and on the login page, full RTL.
- Hover popups: every doctype link shows total, open, closed, draft, created today; other items get a quick tooltip.
- Icon set for all modules, drawn for this theme (no icon font, no CDN).
- Employee Overview card (photo and key facts) on top of the Employee form.
- Animations: page rise, card lift, sidebar slide, count-up numbers, shimmer loaders, login starfield. Respects reduced-motion.

Design rules (learned from other themes): CSS variables only, no `!important` wars, no MutationObserver or polling, no CDN fonts,
no guest endpoints, no custom-JS field, no core overrides, every endpoint checks permissions.

Install: `bench get-app <repo> && bench --site SITE install-app orbit_desk && bench build --app orbit_desk`. License: GPL-3.0.

**Asset version.** `orbit_desk/hooks.py` appends `ASSET_VERSION` to every CSS and JS URL it registers, so a rebuild always asks the browser for a URL it has never cached. Bump that constant whenever a file under `orbit_desk/public/` changes; otherwise a desk can keep an old stylesheet next to new scripts and the top bar renders as unstyled text.
