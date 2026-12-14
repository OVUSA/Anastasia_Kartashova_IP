#!/usr/bin/env python3
"""Static site build:  python build.py  ->  dist/  (upload that folder to the host).

Where to edit:
  content.json  all text, contacts, SEO fields, services (one entry = one page)
  style.css     appearance
  form.js       contact-form behaviour
  assets/       images
  build.py      page structure: one function per component, each returns an HTML string

Pages generated: the home page (/) and one page per entry in content.json -> services
(/<slug>/). dist/ is generated and wiped on every build: never edit it by hand.
"""
import datetime
import html
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
STATIC_FILES = ("style.css", "form.js")  # copied to dist/ as-is

SITE = json.loads((ROOT / "content.json").read_text(encoding="utf-8"))
CONTACTS = SITE["contacts"]
UI = SITE["ui"]
BASE_URL = SITE["site_url"].rstrip("/") + "/"
SERVICES = SITE["services"]
PHONE_HREF = "tel:" + re.sub(r"[^\d+]", "", CONTACTS["phone"])
BUSINESS_ID = BASE_URL + "#business"

# Yandex Metrika loader; __ID__ is replaced with the counter id.
METRIKA_SNIPPET = (
    '<script>(function(m,e,t,r,i,k,a){m[i]=m[i]||function(){(m[i].a=m[i].a||[]).push(arguments)};'
    "m[i].l=1*new Date();k=e.createElement(t),a=e.getElementsByTagName(t)[0],k.async=1,k.src=r,"
    'a.parentNode.insertBefore(k,a)})(window,document,"script","https://mc.yandex.ru/metrika/tag.js","ym");'
    'ym(__ID__,"init",{clickmap:true,trackLinks:true,accurateTrackBounce:true});</script>'
)


# Phone menu: the burger toggles .open on the header; the menu closes after a link tap, Escape or an outside tap.
NAV_SCRIPT = (
    "<script>(function(){var h=document.querySelector('.nav'),b=h&&h.querySelector('.burger');if(!b)return;"
    "function set(o){h.classList.toggle('open',o);b.setAttribute('aria-expanded',o);"
    "b.setAttribute('aria-label',o?b.dataset.close:b.dataset.open)}"
    "b.addEventListener('click',function(){set(!h.classList.contains('open'))});"
    "h.addEventListener('click',function(e){if(e.target.closest('nav a'))set(false)});"
    "document.addEventListener('click',function(e){if(!h.contains(e.target))set(false)});"
    "document.addEventListener('keydown',function(e){if(e.key==='Escape')set(false)})})();</script>"
)
# Without JS the burger cannot open, so show the links as a plain wrapped list instead.
NAV_NOSCRIPT = (
    "<noscript><style>.burger{display:none}.nav nav{display:block!important;position:static!important;"
    "box-shadow:none!important;border:0!important;padding:0 0 8px!important;background:none!important}"
    ".nav .wrap{flex-wrap:wrap}.nav ul{flex-direction:row!important;flex-wrap:wrap;gap:4px 18px!important}"
    ".nav ul li+li{border:0!important}.nav ul a{padding:8px 0!important;font-size:15px!important}</style></noscript>"
)


def esc(text: str) -> str:
    """Escape text for HTML content and attribute values."""
    return html.escape(text)


def lines(text: str) -> str:
    """Escape text; a "\\n" in content.json becomes a line break."""
    return esc(text).replace("\n", "<br>")


def headline(text: str) -> str:
    """Escape a heading and keep hyphenated words (e.g. «Бизнес-аналитика») on one line."""
    return re.sub(r"(\S+-\S+)", r'<span class="nb">\1</span>', esc(text))


class Page:
    """One generated HTML page. `slug` is "" for the home page; `prefix` is the relative
    path back to the site root ("" on the home page, "../" on service pages), so the site
    works both on a domain root and under a sub-path such as github.io/<repo>/."""

    def __init__(self, slug: str, title: str, description: str, body: str, json_ld: list):
        self.slug = slug
        self.prefix = "../" if slug else ""
        self.title = title
        self.description = description
        self.body = body
        self.json_ld = json_ld

    @property
    def url(self) -> str:
        return BASE_URL + (self.slug + "/" if self.slug else "")

    @property
    def output_path(self) -> Path:
        return DIST / self.slug / "index.html" if self.slug else DIST / "index.html"


# ---------- helpers ----------
def section(section_id: str, body: str, *, tight: bool = False, extra: str = "") -> str:
    """Standard page section; `tight` drops the top padding (see .tight in style.css)."""
    css = " ".join(c for c in ("tight" if tight else "", extra) if c)
    attr = f' class="{css}"' if css else ""
    ident = f' id="{section_id}"' if section_id else ""
    return f'<section{ident}{attr}><div class="wrap">{body}</div></section>'


def service_url(slug: str, prefix: str) -> str:
    return f"{prefix}{slug}/"


def analytics_services() -> list:
    return [s for s in SERVICES if s["group"] == "analytics"]


def training_service() -> dict:
    return next(s for s in SERVICES if s["group"] == "training")


def faq_block(items: list, title: str) -> str:
    rows = "".join(f'<details><summary>{esc(i["q"])}</summary><p>{esc(i["a"])}</p></details>' for i in items)
    return f"<h2>{esc(title)}</h2>{rows}"


def bullet_list(items: list, css: str = "ticks") -> str:
    return f'<ul class="{css}">' + "".join(f"<li>{esc(i)}</li>" for i in items) + "</ul>"


# ---------- structured data ----------
def faq_ld(items: list) -> dict:
    return {"@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": i["q"], "acceptedAnswer": {"@type": "Answer", "text": i["a"]}}
        for i in items]}


def business_ld() -> dict:
    address = SITE["address"]
    return {"@type": "ProfessionalService", "@id": BUSINESS_ID, "name": SITE["brand"],
            "alternateName": SITE["legal"], "description": SITE["description"], "url": BASE_URL,
            "image": BASE_URL + "assets/logo.png", "email": CONTACTS["email"], "telephone": CONTACTS["phone"],
            "address": {"@type": "PostalAddress", "addressLocality": address["locality"],
                        "addressRegion": address["region"], "addressCountry": "RU"},
            "areaServed": [{"@type": "City", "name": "Москва"}, {"@type": "Country", "name": "Россия"}],
            "founder": {"@type": "Person", "name": SITE["owner"]},
            "hasOfferCatalog": {"@type": "OfferCatalog", "name": SITE["services_title"],
                                "itemListElement": [
                                    {"@type": "Offer", "itemOffered": {
                                        "@type": "Service", "name": s["title"], "url": BASE_URL + s["slug"] + "/"}}
                                    for s in SERVICES]}}


def breadcrumb_ld(service: dict) -> dict:
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": UI["breadcrumb_home"], "item": BASE_URL},
        {"@type": "ListItem", "position": 2, "name": service["title"], "item": BASE_URL + service["slug"] + "/"}]}


def service_ld(service: dict) -> dict:
    return {"@type": "Service", "name": service["h1"], "serviceType": service["title"],
            "description": service["seo_description"], "url": BASE_URL + service["slug"] + "/",
            "provider": {"@id": BUSINESS_ID},
            "areaServed": [{"@type": "City", "name": "Москва"}, {"@type": "Country", "name": "Россия"}]}


def render_json_ld(graph: list) -> str:
    """Serialised safe for embedding in <script>."""
    data = {"@context": "https://schema.org", "@graph": graph}
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


# ---------- components ----------
def head(page: Page) -> str:
    verification = SITE.get("yandex_verification")
    metrika_id = SITE.get("metrika_id")
    verification_tag = f'<meta name="yandex-verification" content="{esc(verification)}">' if verification else ""
    metrika_tag = METRIKA_SNIPPET.replace("__ID__", str(int(metrika_id))) if metrika_id else ""
    return f'''<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(page.title)}</title>
<meta name="description" content="{esc(page.description)}">
<link rel="canonical" href="{page.url}">
<meta name="theme-color" content="#093a26">
<meta property="og:type" content="website"><meta property="og:locale" content="ru_RU"><meta property="og:site_name" content="{esc(SITE["brand"])}">
<meta property="og:title" content="{esc(page.title)}"><meta property="og:description" content="{esc(page.description)}">
<meta property="og:url" content="{page.url}"><meta property="og:image" content="{BASE_URL}assets/logo.png">
<meta name="twitter:card" content="summary">
{verification_tag}
<link rel="icon" type="image/png" href="{page.prefix}assets/favicon-64.png">
<link rel="stylesheet" href="{page.prefix}style.css">
<script type="application/ld+json">{render_json_ld(page.json_ld)}</script>
{metrika_tag}</head>'''


def nav(page: Page) -> str:
    cfg = SITE["nav"]
    home = page.prefix  # "" on the home page: "#services" stays local
    open_label = cfg.get("open_label", "Открыть меню")  # defaults keep the build alive if content.json lacks them
    close_label = cfg.get("close_label", "Закрыть меню")
    links = "".join(f'<li><a href="{home}#{item["target"]}">{esc(item["label"])}</a></li>' for item in cfg["items"])
    return f'''<a class="skip" href="#main">К содержимому</a>
<header class="nav"><div class="wrap"><a class="brand" href="{page.prefix or "./"}"><img src="{page.prefix}assets/mark-sm.png" alt="" width="34" height="34">{esc(SITE["brand"])}</a>
<button class="burger" type="button" aria-expanded="false" aria-controls="menu" aria-label="{esc(open_label)}" data-open="{esc(open_label)}" data-close="{esc(close_label)}"><span></span><span></span><span></span></button>
<nav id="menu" aria-label="{esc(cfg["aria"])}"><ul>{links}</ul></nav></div></header>{NAV_SCRIPT}{NAV_NOSCRIPT}'''


def hero(page: Page) -> str:
    cfg = SITE["hero"]
    chips = "".join(f'<li><a href="{service_url(s["slug"], page.prefix)}">{esc(s["chip"])}</a></li>'
                    for s in SERVICES)
    return f'''<section class="hero" id="top"><div class="wrap hero-grid">
<div class="hero-text"><h1>{headline(cfg["h1"])}</h1><p class="lead">{esc(cfg["lead"])}</p>
<div class="actions"><a class="btn" href="#contact">{esc(cfg["cta"])}</a><a class="btn ghost" href="#services">{esc(cfg["cta2"])}</a></div>
<p class="chips-label">{esc(cfg["chips_label"])}</p><ul class="chips">{chips}</ul></div>
<picture class="hero-logo"><source type="image/webp" srcset="assets/logo.webp"><img src="assets/logo.png" alt="{esc(cfg["logo_alt"])}" width="355" height="421" fetchpriority="high"></picture>
</div></section>'''


def trust() -> str:
    items = "".join(f'<li><strong>{esc(t["title"])}</strong><span>{esc(t["text"])}</span></li>' for t in SITE["trust"])
    return f'<section class="trust" aria-label="Преимущества"><div class="wrap"><ul>{items}</ul></div></section>'


def quote() -> str:
    """Quiet quote band; the author appears as a footnote."""
    cfg = SITE["quote"]
    return f'''<section class="quote-band" aria-label="Цитата"><div class="wrap"><figure class="quote">
<blockquote><p>«{esc(cfg["text"])}»<sup aria-hidden="true">{esc(cfg["mark"])}</sup></p></blockquote>
<figcaption><span aria-hidden="true">{esc(cfg["mark"])} </span>{esc(cfg["author"])}</figcaption></figure></div></section>'''


def service_card(service: dict, prefix: str, dark: bool) -> str:
    href = service_url(service["slug"], prefix)
    css = "card dark" if dark else "card"
    # One link per card: its ::after stretches over the whole card (see .card h3 a::after), so a click anywhere opens the page.
    return (f'<article class="{css}"><h3><a href="{href}">{esc(service["title"])}</a></h3>'
            f'<p>{esc(service["card_text"])}</p><span class="more" aria-hidden="true">{esc(UI["more"])} →</span></article>')


def services_section(page: Page) -> str:
    items = analytics_services()
    cards = "".join(service_card(s, page.prefix, dark=(i == 0)) for i, s in enumerate(items))
    feat = " feat" if len(items) % 2 else ""  # odd count: the first card spans the full row
    return section("services", f'<h2>{esc(SITE["services_title"])}</h2><p class="section-lead muted">{esc(SITE["services_intro"])}</p><div class="grid{feat}">{cards}</div>')


def sources_section() -> str:
    cfg = SITE["sources"]
    chips = "".join(f"<li>{esc(i)}</li>" for i in cfg["items"])
    return section("data", f'<div class="sources"><div><h2>{esc(cfg["title"])}</h2><p class="muted">{esc(cfg["text"])}</p></div><ul class="chips big">{chips}</ul></div>', tight=True)


def process_section(compact: bool = False) -> str:
    cfg = SITE["process"]
    steps = "".join(f'<li><h3>{esc(s["title"])}</h3><p>{esc(s["text"])}</p></li>' for s in cfg["steps"])
    title = UI["process_title"] if compact else cfg["title"]
    return section("process", f'<h2>{esc(title)}</h2><ol class="steps">{steps}</ol>', tight=True)


def audience_section() -> str:
    cfg = SITE["audience"]
    items = "".join(f'<li><h3>{esc(a["title"])}</h3><p class="muted">{esc(a["text"])}</p></li>' for a in cfg["items"])
    return section("audience", f'<h2>{esc(cfg["title"])}</h2><ul class="audience">{items}</ul>', tight=True)


def excel_strip(page: Page) -> str:
    cfg = SITE["excel_strip"]
    href = service_url(training_service()["slug"], page.prefix)
    return section("training", f'''<div class="strip"><div><h2>{esc(cfg["title"])}</h2><p>{esc(cfg["text"])}</p></div>
<a class="btn" href="{href}">{esc(cfg["cta"])}</a></div>''', tight=True)


def about() -> str:
    cfg = SITE["about"]
    paragraphs = "".join(f"<p>{esc(p)}</p>" for p in cfg["paragraphs"])
    photo_alt = f'{SITE["owner"]}, {SITE["brand"]}'
    return section("about", f'''<div class="about"><img src="assets/mark.webp" alt="{esc(photo_alt)}" width="340" height="332" loading="lazy">
<div><h2>{esc(cfg["title"])}</h2>{paragraphs}</div></div>''')


def contact_form() -> str:
    """Either a Yandex Forms iframe, or our own form handled by form.js."""
    cfg = SITE["form"]
    if cfg.get("yandex_forms_url"):
        return (f'<iframe class="yform" src="{esc(cfg["yandex_forms_url"])}" '
                f'title="{esc(cfg["title"])}" loading="lazy" frameborder="0"></iframe>')

    if not cfg.get("endpoint"):
        print("WARNING: content.json -> form has neither endpoint nor yandex_forms_url; "
              "the form will not send anything.", file=sys.stderr)

    if "web3forms" in cfg.get("endpoint", "") and not cfg.get("access_key"):
        print("WARNING: content.json -> form.endpoint is Web3Forms but form.access_key is empty; "
              "Web3Forms will reject every submission.", file=sys.stderr)

    access_key = (f'<input type="hidden" name="access_key" value="{esc(cfg["access_key"])}">'
                  if cfg.get("access_key") else "")
    messages = json.dumps({key: cfg[key] for key in ("sending", "success", "error", "button")},
                          ensure_ascii=False)
    return f'''<form class="cform" id="cform" action="{esc(cfg.get("endpoint", ""))}" method="POST" data-msgs="{esc(messages)}">
{access_key}<input type="hidden" name="subject" value="Заявка с сайта {esc(SITE["brand"])}">
<label>{esc(cfg["name_label"])}<input name="name" type="text" autocomplete="name" required maxlength="120"></label>
<label>{esc(cfg["email_label"])}<input name="email" type="email" autocomplete="email" required maxlength="200"></label>
<label>{esc(cfg["message_label"])}<textarea name="message" rows="3" required maxlength="4000"></textarea></label>
<input class="hp" type="text" name="_gotcha" tabindex="-1" autocomplete="off" aria-hidden="true"><input class="hp" type="checkbox" name="botcheck" tabindex="-1" aria-hidden="true">
<button class="btn" type="submit">{esc(cfg["button"])}</button><p class="fstatus" role="status" aria-live="polite"></p></form>
<script src="{{PREFIX}}form.js" defer></script>'''


def contact(page: Page) -> str:
    title = esc(SITE["form"]["title"])
    form = contact_form().replace("{PREFIX}", page.prefix)
    return section("contact", f'<div class="contact"><h2>{title}</h2>\n{form}\n</div>', tight=True)


def footer(page: Page) -> str:
    year = datetime.date.today().year
    links = "".join(f'<li><a href="{service_url(s["slug"], page.prefix)}">{esc(s["title"])}</a></li>' for s in SERVICES)
    return f'''<footer><div class="wrap"><p class="foot-title">{esc(UI["footer_services"])}</p><ul class="foot-links">{links}</ul>
<p>{esc(SITE["legal"])} · {esc(SITE["legal_extra"])}</p>
<p>{esc(SITE["city"])} · <a href="mailto:{esc(CONTACTS["email"])}">{esc(CONTACTS["email"])}</a></p><p>© {year} {esc(SITE["brand"])}</p></div></footer>'''


def mobile_bar() -> str:
    """Call / write bar; phones only (see .mbar in style.css). It slides in only once the footer
    is on screen, so it doesn't distract while the visitor is still reading. Without JS it stays visible."""
    script = ("<script>(function(){var b=document.querySelector('.mbar'),f=document.querySelector('footer');"
              "if(!b||!f)return;if(!('IntersectionObserver' in window)){b.classList.add('show');return}"
              "new IntersectionObserver(function(e){b.classList.toggle('show',e[0].isIntersecting)}).observe(f)})();</script>")
    return (f'<div class="mbar"><a class="btn" href="{PHONE_HREF}">{esc(UI["call"])}</a>'
            f'<a class="btn ghost" href="#contact">{esc(UI["write"])}</a></div>{script}'
            '<noscript><style>.mbar{transform:none!important;visibility:visible!important}</style></noscript>')


# ---------- service page parts ----------
def breadcrumbs(page: Page, service: dict) -> str:
    return (f'<nav class="crumbs" aria-label="{esc(UI["breadcrumb_aria"])}"><a href="{page.prefix or "./"}">{esc(UI["breadcrumb_home"])}</a>'
            f'<span aria-hidden="true"> › </span><span>{esc(service["title"])}</span></nav>')


def service_hero(page: Page, service: dict) -> str:
    facts = []
    if service.get("price_from"):
        facts.append(f'{esc(UI["price_from"])} {esc(service["price_from"])}')
    if service.get("turnaround_from"):
        facts.append(f'{esc(UI["turnaround_from"])} {esc(service["turnaround_from"])}')
    facts_html = '<p class="facts">' + " · ".join(facts) + "</p>" if facts else ""
    return f'''<section class="page-hero" id="top"><div class="wrap">{breadcrumbs(page, service)}
<h1>{headline(service["h1"])}</h1><p class="lead">{esc(service["intro"])}</p>{facts_html}
<div class="actions"><a class="btn" href="#contact">{esc(SITE["hero"]["cta"])}</a></div></div></section>'''


def service_details(service: dict) -> str:
    left = f'<div><h2>{esc(UI["tasks_title"])}</h2>{bullet_list(service["tasks"])}</div>'
    right = f'<div><h2>{esc(UI["deliverables_title"])}</h2>{bullet_list(service["deliverables"])}</div>'
    return section("details", f'<div class="two">{left}{right}</div>', extra="plain")


def service_topics(service: dict) -> str:
    if not service.get("topics"):
        return ""
    items = "".join(f'<li class="case">{esc(t)}</li>' for t in service["topics"])
    note = f'<p class="note muted">{esc(service["topics_note"])}</p>' if service.get("topics_note") else ""
    return section("topics", f'<h2>{esc(service["topics_title"])}</h2><ul class="cases">{items}</ul>{note}', tight=True)


def service_needs(service: dict) -> str:
    return section("needs", f'<h2>{esc(UI["needs_title"])}</h2>{bullet_list(service["needs"])}', tight=True)


def service_faq(service: dict) -> str:
    return section("faq", faq_block(service["faq"], UI["faq_title"]), tight=True)


def cta_band() -> str:
    return section("", f'<div class="cta-band"><h2>{esc(UI["contact_cta_title"])}</h2><p>{esc(UI["contact_cta_text"])}</p></div>', tight=True)


# ---------- pages ----------
def layout(page: Page) -> str:
    return (head(page) + "<body>" + nav(page) + f'<main id="main">{page.body}</main>'
            + footer(page) + mobile_bar() + "</body></html>")


def home_page() -> Page:
    stub = Page("", SITE["title"], SITE["description"], "", [])
    body = (hero(stub) + trust() + quote() + services_section(stub) + sources_section() + process_section()
            + audience_section() + excel_strip(stub) + about()
            + section("faq", faq_block(SITE["faq"], SITE["faq_title"]), tight=True) + contact(stub))
    graph = [business_ld(), {"@type": "WebSite", "name": SITE["brand"], "url": BASE_URL, "inLanguage": "ru"},
             faq_ld(SITE["faq"])]
    return Page("", SITE["title"], SITE["description"], body, graph)


def service_page(service: dict) -> Page:
    stub = Page(service["slug"], service["seo_title"], service["seo_description"], "", [])
    body = (service_hero(stub, service) + service_details(service) + service_topics(service)
            + process_section(compact=True) + service_needs(service) + service_faq(service)
            + cta_band() + contact(stub))
    graph = [business_ld(), service_ld(service), breadcrumb_ld(service), faq_ld(service["faq"])]
    return Page(service["slug"], service["seo_title"], service["seo_description"], body, graph)


def all_pages() -> list:
    return [home_page()] + [service_page(s) for s in SERVICES]


def not_found_page() -> str:
    """404.html for GitHub Pages; uses absolute links because it can be served from any path."""
    return f'''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Страница не найдена | {esc(SITE["brand"])}</title><meta name="robots" content="noindex">
<link rel="stylesheet" href="{BASE_URL}style.css"></head><body><main><section class="hero"><div class="wrap">
<h1>Страница не найдена</h1><p class="lead">Возможно, адрес изменился. Вернитесь на главную страницу.</p>
<div class="actions"><a class="btn" href="{BASE_URL}">На главную</a></div></div></section></main></body></html>'''


def robots_txt() -> str:
    # Yandex no longer reads the Host directive (since 2018): the canonical link carries that signal.
    return f"User-agent: *\nAllow: /\nSitemap: {BASE_URL}sitemap.xml\n"


def sitemap_xml(pages: list) -> str:
    today = datetime.date.today()
    urls = "".join(f"<url><loc>{page.url}</loc><lastmod>{today}</lastmod></url>" for page in pages)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n')


# ---------- build ----------
def check_services() -> None:
    slugs = [s["slug"] for s in SERVICES]
    if len(set(slugs)) != len(slugs):
        sys.exit("ERROR: content.json -> services has duplicate slugs.")
    if sum(1 for s in SERVICES if s["group"] == "training") != 1:
        sys.exit('ERROR: content.json -> services needs exactly one entry with "group": "training".')


def build() -> None:
    for required in (*STATIC_FILES, "assets"):
        if not (ROOT / required).exists():
            sys.exit(f"ERROR: '{required}' is missing from the project folder. "
                     "Make sure it was uploaded to the repository.")
    check_services()

    # Render first: if a page fails, the previous dist/ is left untouched.
    pages = all_pages()
    rendered = [(page.output_path, layout(page)) for page in pages]

    shutil.rmtree(DIST, ignore_errors=True)
    DIST.mkdir(exist_ok=True)  # may survive rmtree if a local server is running inside it
    for path, content in rendered:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    (DIST / "404.html").write_text(not_found_page(), encoding="utf-8")
    (DIST / "robots.txt").write_text(robots_txt(), encoding="utf-8")
    (DIST / "sitemap.xml").write_text(sitemap_xml(pages), encoding="utf-8")
    for name in STATIC_FILES:
        shutil.copy(ROOT / name, DIST / name)
    shutil.copytree(ROOT / "assets", DIST / "assets", dirs_exist_ok=True)


def warn_about_placeholders() -> None:
    if "example" in SITE["site_url"]:
        print("WARNING: content.json -> site_url is still a placeholder; "
              "canonical link, sitemap and og:url will point to the wrong address.", file=sys.stderr)
    if "github.io" in SITE["site_url"]:
        print("NOTE: site_url is on github.io. For Yandex ranking, move to your own domain (ideally .ru) "
              "and update site_url.", file=sys.stderr)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to a legacy codepage
    sys.stderr.reconfigure(encoding="utf-8")
    warn_about_placeholders()
    build()
    print(f"Done: {len(all_pages())} pages in {DIST}")


if __name__ == "__main__":
    main()
