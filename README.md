# Excel Growth — business analytics consulting site

Static multi-page site (Russian) for a business-analytics consultant, with Excel training as a secondary service.
Built for Yandex search and for both desktop and phone. No dependencies: only Python 3.8+ is needed to build it.

## Pages

One home page plus one page per service. Each page has its own title, description, H1, canonical link,
structured data (schema.org) and an entry in `sitemap.xml`.

| URL | Page |
|---|---|
| `/` | Home: overview, services, process, about, FAQ, contact form |
| `/finansovaya-model/` | Financial model |
| `/yunit-ekonomika/` | Unit economics and margins |
| `/dashbordy/` | Dashboards and KPIs |
| `/otchet-dlya-rukovoditelya/` | Reports for managers and the sales department |
| `/upravlencheskiy-uchet/` | Management accounting |
| `/optimizaciya-biznes-processov/` | Process audit and cost optimization |
| `/avtomatizaciya-otchetnosti/` | Reporting automation (Power Query, Power Pivot) |
| `/obuchenie-excel/` | Corporate Excel training (the secondary service) |

To add or remove a page, add or remove an entry in `content.json` → `services`; the slug becomes the URL.

## Project layout

| Path | What it is |
|---|---|
| `content.json` | **All text, contacts and SEO fields.** Edit this for content changes. |
| `style.css` | Appearance (responsive; the sticky call bar appears on phones only). |
| `form.js` | Contact-form behaviour. |
| `build.py` | Page structure; generates `dist/`. |
| `assets/` | Images (`*.webp` for hero/about, small `mark-sm.png` and `favicon-64.png` for speed). |
| `originals/` | Untouched source images (not published). |
| `dist/` | **Generated** by `build.py`, git-ignored. Never edit by hand: it is wiped on every build. |

## Build and preview locally

```bash
python build.py
cd dist && python -m http.server 8000   # open http://localhost:8000
```

## Before publishing: fill in `content.json`

| Key | Value |
|---|---|
| `site_url` | The real public address. **Use your own domain (ideally `.ru`)**: `github.io` ranks poorly in Yandex. Used for canonical links, sitemap, `robots.txt`, social preview. |
| `yandex_verification` | Code from Yandex Webmaster (only the `content` value). Empty = tag not output. |
| `metrika_id` | Yandex Metrika counter number. Empty = counter not output. |
| `form.endpoint` + `form.access_key` | Contact-form delivery (see below). |
| `contacts`, `legal_extra` | Already filled in; check they are correct. |
| `services[].price_from`, `services[].turnaround_from` | Optional, e.g. `"50 000 ₽"`, `"5 дней"`. Shown on the service page only when filled in. |
| `trust` | The three badges under the hero. Add only facts that are true (e.g. «Договор и NDA»). |

### Yandex checklist

1. Move the site to your own domain and update `site_url`.
2. Add the site in [Yandex Webmaster](https://webmaster.yandex.ru), confirm ownership with `yandex_verification`, submit `sitemap.xml`.
3. Add a Metrika counter and put its number in `metrika_id`.
4. Create listings in Яндекс Бизнес and Яндекс Услуги and collect reviews: ratings from these services appear in Yandex results.
5. Check that `robots.txt` and the canonical links show the final domain.

Note: Yandex stopped reading the `Host` directive in `robots.txt`; the canonical link and Webmaster settings carry that signal.

### Contact form

The page has no server, so the form posts to a third-party service that emails the submissions.
Set **one** of these in `content.json` → `form`:

1. **Web3Forms** (simplest): get a free access key for your email at <https://web3forms.com>, then
   `"endpoint": "https://api.web3forms.com/submit"` and `"access_key": "<your key>"`.
2. **Formspree**: create a form at <https://formspree.io>, then
   `"endpoint": "https://formspree.io/f/<id>"` (leave `access_key` empty).
3. **Yandex Forms**: build a form at <https://forms.yandex.ru>, copy its embed link into
   `"yandex_forms_url"`. This replaces the built-in form (and ignores `endpoint`).

These keys/endpoints are designed to be public, so it is safe to commit them.
If none is set, the form shows an error on submit, and `build.py` prints a warning.

## Deploy to GitHub Pages

1. Push the whole project to the `main` branch. **Include the `assets/` folder and `.github/`.**
   Do not push `dist/`: the workflow generates it.
2. In the repository: **Settings → Pages → Build and deployment → Source: GitHub Actions**
   (without this the deploy step fails).
3. Every push to `main` runs `.github/workflows/deploy.yml`: it runs `python3 build.py` and publishes `dist/`.
   Progress is visible in the **Actions** tab.
4. `site_url` in `content.json` must match the published address
   (`https://<user>.github.io/<repo>/`, or your custom domain).

## Making changes

Edit `content.json` / `style.css` / `form.js` / `build.py`, run `python build.py` to check locally,
then commit and push; the site republishes automatically.
