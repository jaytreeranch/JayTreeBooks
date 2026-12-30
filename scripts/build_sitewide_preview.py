#!/usr/bin/env python3
"""Build the JayTree Books cinematic multi-page review site from approved source.
Does not publish, merge, or edit original audiobook sample files.
Run: python scripts/build_sitewide_preview.py --write | --check
"""
import argparse
import html
import json
import re
from pathlib import Path

from build_storefront_catalog import words

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "data/storefront-catalog.json"
SHORT_MYSTERIES = ROOT / "data/short-mysteries.json"
YOUTUBE_SYNC = ROOT / "data/youtube-sync.json"
NAV = [
 ("Home", "home-v2.html", "home"),
 ("Books", "books.html", "books"),
 ("Audiobooks", "audiobooks.html", "audio"),
 ("Short Mysteries", "short-mysteries.html", "watch"),
 ("Merch", "merch.html", "merch"),
 ("The Series", "series-v2.html", "series"),
 ("Samples", "samples.html", "samples"),
 ("About", "about.html", "about"),
 ("News", "news-v2.html", "news")
]
LEGACY = [
 "about.html", "upcoming-books.html", "mystery-books.html",
 "psychological-mystery-books.html", "kindle-unlimited-mystery-books.html",
 "reading-guides.html", "case-files.html", "animated-series.html",
 "privacy.html", "terms.html"
]

def e(x):
    return html.escape(str(x),quote=True)

def header(page="",root=""):
    links = "".join(f'<a href="{root}{href}"'+(' aria-current="page"' if tag==page else "")+f'>{name}</a>' for name,href,tag in NAV)
    return f'''<header class="jt-header"><div class="jt-head-inner">
<a class="jt-brand" href="{root}home-v2.html" aria-label="JayTree Books home">
<img src="{root}icons/icon-192.png" width="61" height="60" alt=""><span>JAYTREE BOOKS</span></a>
<nav class="jt-nav" aria-label="Primary navigation">{links}</nav>
<details class="jt-search"><summary aria-label="Search books and pages" title="Search">⌕</summary>
<div class="jt-search-box"><label for="jt-search-input">Search JayTree Books</label>
<input id="jt-search-input" type="search" placeholder="Book title or page" autocomplete="off">
<div class="jt-search-results" aria-live="polite"></div></div></details>
<details class="jt-mobile"><summary aria-label="Open navigation">MENU ☰</summary>
<nav aria-label="Mobile navigation">{links}</nav></details>
</div></header>'''

def footer(root="", hidden_path=False):
    links=[
        ("Books","books.html"),("Audiobooks","audiobooks.html"),("Short Mysteries","short-mysteries.html"),("Merch","merch.html"),("Free samples","samples.html"),
        ("Series","series-v2.html"),("Reading guides","reading-guides.html"),
        ("Videos & challenge","experiences-v2.html"),("Case Files","case-files.html"),
        ("About","about.html"),("Privacy","privacy.html"),("Terms","terms.html")
    ]
    footer_line = "Some roots run deeper than the page." if hidden_path else "Stories that stay with you."
    glyph = (' <a class="hidden-root" href="interactive.html" data-secret-path '
             'aria-label="Discover a hidden JayTree path" title="A path for those who look closer.">'
             '<img src="images/interactive/JayTree_Interactive_Hidden_Glyph.webp" alt="" width="24" height="24"></a>') if hidden_path else ""
    transition = ('<div class="secret-dissolve" aria-hidden="true"><div class="secret-dissolve-core"></div></div>'
                  '<script src="hidden-path.js" defer></script>') if hidden_path else ""
    return f'''<footer class="jt-footer"><div class="jt-wrap"><div class="jt-footer-inner">
<div><div class="jt-footer-brand">JAYTREE BOOKS</div><p>{footer_line}{glyph}</p><small>© 2026 JayTree Books · Independent mystery fiction</small></div>
<nav aria-label="Footer navigation">{''.join(f'<a href="{root}{href}">{label}</a>' for label,href in links)}</nav>
</div></div></footer>{transition}'''

ANALYTICS = '<script>\n// Analytics is only loaded on production host, never local preview.\nwindow.dataLayer=window.dataLayer||[];\nfunction gtag(){dataLayer.push(arguments)}\nif (location.hostname==="jaytreebooks.com" || location.hostname==="www.jaytreebooks.com"){\n const jtTag=document.createElement("script");jtTag.async=true;\n jtTag.src="https://www.googletagmanager.com/gtag/js?id=G-PHE2JVV5P6";\n document.head.appendChild(jtTag);\n gtag("js",new Date());gtag("config","G-PHE2JVV5P6");\n}\n</script>'

def production_meta(page, title, description):
    origin = "https://jaytreebooks.com/"
    routes = {"home": "", "series": "series-v2.html", "news": "news-v2.html",
              "experiences": "experiences-v2.html", "watch": "short-mysteries.html",
              "books": "books.html", "audio": "audiobooks.html", "samples": "samples.html"}
    url = origin + routes[page]
    return (f'<link rel="canonical" href="{url}">\n'
            f'<meta property="og:url" content="{url}"><meta property="og:type" content="website">\n'
            f'<meta property="og:title" content="{e(title)} | JayTree Books">\n'
            f'<meta property="og:description" content="{e(description)}">\n'
            f'<meta property="og:image" content="{origin}images/jaytree-books-challenge.png">\n'
            '<meta name="twitter:card" content="summary_large_image">')

def legacy_block(name):
    source = (ROOT / "index.html").read_text(encoding="utf-8")
    start = "<!-- JAYTREE_" + name + "_START -->"
    end = "<!-- JAYTREE_" + name + "_END -->"
    return start + source.split(start, 1)[1].split(end, 1)[0] + end

def head(page,title,desc,extra_head=""):
    extra = production_meta(page,title,desc) + "\n" + legacy_block("PWA_HEAD")
    if page == "home":
        extra += "\n" + legacy_block("ORG_SCHEMA") + "\n" + legacy_block("WEBSITE_SCHEMA")
        extra += '<script src="home-links.js" defer></script>'
    if extra_head:
        extra += "\n" + extra_head

    # Give the above-the-fold featured book cover an early request without
    # preloading the rest of the lazy book shelf.
    hero_preload = ('<link rel="preload" as="image" href="images/optimized/second-draft.webp" fetchpriority="high">\n'
                    if page == "home" else "")
    watch_script = '<script src="short-mysteries.js" defer></script>' if page in ("home", "watch") else ""
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="index,follow"><meta name="theme-color" content="#061116">
<meta name="description" content="{e(desc)}"><title>{e(title)} | JayTree Books</title>
{hero_preload}<link rel="icon" href="favicon.png"><link rel="stylesheet" href="storefront-v2.css">
<link rel="stylesheet" href="cinematic-site-v2.css">{extra}
{ANALYTICS}
<script src="tracking.js" defer></script>
<script src="cinematic-site-v2.js" defer></script><script src="storefront-v2.js" defer></script>{watch_script}
</head>'''

def body(page,title,desc,main,extra_head=""):
    return head(page,title,desc,extra_head=extra_head)+f'<body class="jt-cinematic jt-page-{page}" data-jt-root=""><a class="sf-skip" href="#main">Skip to content</a>'+header(page)+f'<main id="main">{main}</main>'+footer(hidden_path=page == "home")+legacy_block('PWA_SCRIPT')+'</body></html>'

def newsletter():
    return '''<section class="jt-newsletter" id="case-files"><div class="jt-wrap"><span class="jt-overline">Behind the next clue</span>
<h2>Join the JayTree Case Files.</h2><p>Receive new releases, first looks and mystery challenge reveals by email.</p>
<a class="jt-btn primary" href="case-files.html" data-track="case_files" data-placement="cinematic_site">Join the Case Files</a>
</div></section>'''

def media_card(url,img,label,title,desc):
    return f'<a class="jt-media-tile" href="{e(url)}"><img src="{e(img)}" alt="{e(title)} artwork" loading="lazy" decoding="async"><div><small>{e(label)}</small><h3>{e(title)}</h3><p>{e(desc)}</p><span>Explore →</span></div></a>'

def load_short_mysteries():
    data = json.loads(SHORT_MYSTERIES.read_text(encoding="utf-8"))
    sync = json.loads(YOUTUBE_SYNC.read_text(encoding="utf-8")) if YOUTUBE_SYNC.exists() else {}
    synced_shows = (sync.get("short_mysteries") or {}) if isinstance(sync, dict) else {}
    for show in data.get("shows", []):
        slug = show["slug"]
        by_num = {int(ep["number"]): dict(ep) for ep in show.get("episodes", [])}
        synced_s1 = ((synced_shows.get(slug) or {}).get("seasons") or {}).get("1") or {}
        for item in synced_s1.get("episodes") or []:
            num = int(item.get("episode") or item.get("number") or 0)
            if num <= 0 or not item.get("video_id"):
                continue
            if num not in by_num:
                raw_title = str(item.get("title") or "").split("|")[0].strip() or f"Episode {num}"
                by_num[num] = {
                    "number": num,
                    "video_id": item["video_id"],
                    "url": item.get("url") or f"https://youtube.com/shorts/{item['video_id']}",
                    "title": raw_title,
                    "hook": f"Watch Season 1, Episode {num} on @JayTreeBooks and subscribe for the next episode.",
                    "published": item.get("published") or "",
                }
        show["episodes"] = [by_num[k] for k in sorted(by_num)]
    return data


def home_short_mysteries_section(short_data):
    channel_sub = e(short_data["subscribe_url"])
    shows = short_data["shows"]
    live_show = next(s for s in shows if s["status"] == "streaming")
    upcoming = [s for s in shows if s["status"] != "streaming"]
    live_eps = live_show.get("episodes", [])
    planned = int(live_show.get("planned_episodes", 20))
    cover_strip = "".join(
        f'''<a class="jt-watch-cover-link" href="{e(ep['url'])}" target="_blank" rel="noopener noreferrer" data-track="short_mysteries_episode_click" data-book="{e(live_show['slug'])}" data-placement="home_ep_{ep['number']:02d}">
<img src="{e(ep['cover'])}" alt="{e(live_show['title'])} Season 1 Episode {ep['number']} cover" width="540" height="960" loading="lazy" decoding="async">
<span>Watch Ep {ep['number']} →</span></a>'''
        for ep in live_eps[:3] if ep.get("cover")
    )
    upcoming_cards = "".join(
        f'''<article class="jt-season-preview-card" data-sm-upcoming="{e(s['slug'])}">
<img src="{e(s['image'])}" alt="{e(s['image_alt'])}" width="424" height="424" loading="lazy" decoding="async">
<header><span class="jt-watch-badge realistic">{e(s['visual_badge'])}</span>
<h4><a class="jt-card-link" href="short-mysteries.html#{e(s['slug'])}">{e(s['title'])}</a></h4></header>
<p>{e(s['hook'])}</p>
<div class="jt-card-footer">Season 1 · {int(s['planned_episodes'])} episodes · See season details →</div></article>'''
        for s in upcoming
    )
    return f'''<section class="jt-section jt-watch-home" id="short-mysteries"><div class="jt-wrap">
<div class="jt-shelf-heading"><div><span class="jt-overline">Watch on YouTube · {e(short_data['channel_handle'])}</span><h2>Short Mysteries — serialized in 1–3 minute episodes.</h2></div><a class="jt-text-link" href="short-mysteries.html" data-track="short_mysteries_hub" data-placement="home_header">Full Season &amp; Episode Guide →</a></div>
<div class="jt-watch-live-card">
  <div class="jt-watch-live-copy">
    <span class="jt-watch-badge live">{e(live_show['visual_badge'])}</span>
    <h3>{e(live_show['title'])} · Season 1</h3>
    <p>{e(live_show['hook'])}</p>
    <div class="jt-watch-meta"><span data-sm-count="{e(live_show['slug'])}" data-sm-planned="{planned}">{len(live_eps)} of {planned} episodes live now</span><span>{e(live_show['episode_length'])}</span><span>{e(live_show['cadence'])}</span></div>
    <div class="jt-actions">
      <a class="jt-btn youtube" href="{e(live_show['playlist_url'])}" target="_blank" rel="noopener noreferrer" data-track="short_mysteries_youtube_playlist" data-book="{e(live_show['slug'])}" data-placement="home_watch_playlist">Watch Season 1 on YouTube</a>
      <a class="jt-btn primary" href="{channel_sub}" target="_blank" rel="noopener noreferrer" data-track="short_mysteries_youtube_subscribe" data-placement="home_subscribe">Subscribe on YouTube</a>
      <a class="jt-btn secondary" href="short-mysteries.html" data-track="short_mysteries_hub" data-placement="home_details">All Seasons &amp; Episodes</a>
    </div>
  </div>
  <div class="jt-watch-covers" aria-label="The Hollow Bell Season 1 live episodes">{cover_strip}</div>
</div>
<div class="jt-watch-subhead">
  <div><h3>Upcoming seasons — shifting to a realistic live-action look</h3>
  <p>After <em>The Hollow Bell</em> Season 1 wraps, four standalone mystery seasons arrive on <strong>{e(short_data['channel_handle'])}</strong> in a cinematic, realistic style — not animated.</p></div>
  <a class="jt-text-link" href="short-mysteries.html#upcoming-seasons" data-track="short_mysteries_hub" data-placement="home_upcoming">See all upcoming season details →</a>
</div>
<div class="jt-watch-upcoming-grid">{upcoming_cards}</div>
</div></section>'''


def home(catalog, short_data):
    books=[x for x in catalog["books"] if x["book_status"]=="published"]
    audio_count=sum(book["audiobook_status"] == "available" for book in books)
    ku_count=sum(book.get("kindle_unlimited") is True for book in books)
    tiles="".join(f'''<a class="jt-home-book" href="{e(b['book_page'])}">
<img src="{e(b['cover'])}" alt="{e(b['title'])} {e(b['edition'])} official cover" width="240" height="360" loading="lazy">
{('<span class="jt-home-edition-badge" aria-hidden="true">'+("Full Novel" if b["edition"]=="Full novel" else "Novella")+'</span>') if b["edition"] in ("Full novel","Novella") else ""}
<span>{e(b["title"])}{ " · Novella" if b["edition"]=="Novella" else ""}</span></a>''' for b in books)
    campaign=json.loads((ROOT/'data/campaign.json').read_text(encoding='utf8'))
    novels={b['slug']:b for b in books if b.get('chapter_page')}
    featured=novels['the-absconding']
    schedule=dict(anchor=campaign['rotation_anchor'],zone=campaign['timezone'],
                  books=[{k:novels[slug][k] for k in ('slug','title','tagline','description','cover','book_page','amazon_url','chapter_page')}
                         for slug in campaign['rotation']])
    payload=json.dumps(schedule,ensure_ascii=True,separators=(',',':')).replace('<',r'\u003c')
    return body("home","Psychological Mysteries, Books & Audiobooks","Discover suspense novels, first chapter samples and Vivian audiobooks direct from JayTree Books.",
f'''<section class="jt-hero" id="top"><div class="jt-wrap jt-hero-grid">
<div class="jt-opening"><div class="jt-overline">Featured novel &middot; {e(featured['title'])}</div><h1>When the beehives<br><em>fall silent</em></h1>
<p>{e(featured['description'])}</p>
<div class="jt-actions"><a class="jt-btn primary" href="{e(featured['amazon_url'])}" data-track="featured_amazon" data-book="{featured['slug']}">View on Amazon</a>
<a class="jt-btn secondary" href="books.html" data-track="storefront_books">Explore the Books</a>
<a class="jt-btn secondary" href="audiobooks.html" data-track="storefront_audio">Shop Audiobooks</a></div>
<a class="jt-text-link" href="{e(featured['chapter_page'])}">Read Chapter One of {e(featured['title'])} &rarr;</a></div>
<div class="jt-hero-art"><a href="{e(featured['book_page'])}" aria-label="Discover {e(featured['title'])}"><img src="{e(featured['cover'])}" width="300" height="450" alt="{e(featured['title'])} official cover" fetchpriority="high"></a></div>
<script type="application/json" id="weekly-novels">{payload}</script>
<script src="weekly-novel.js"></script>
</div></section>
<section class="jt-listen-strip jt-bundle-offer" id="audiobooks" aria-label="Six-audiobook bundle offer"><div class="jt-wrap"><div><strong>Six complete Vivian audiobooks. Five mysteries. Just $7.99.</strong><span>All six Vivian Arlow editions &middot; save 33% vs. $1.99 each &middot; MP3 + chaptered M4B</span></div><div class="jt-bundle-actions"><a class="jt-btn primary" href="https://shop.jaytreebooks.com/b/8zbFB" data-track="audiobook_bundle_offer" data-placement="home_bundle">Get all six for $7.99</a><a class="jt-text-link" href="audiobooks.html">Shop individual audiobooks</a></div></div></section>
<section class="jt-section jt-dark" id="books"><div class="jt-wrap"><div class="jt-shelf-heading"><h2>The mystery collection</h2><a class="jt-text-link" href="samples.html">Explore Free Samples →</a></div>
<div class="jt-home-books">{tiles}</div>
<nav class="jt-home-discovery" aria-label="Browse mystery books by reader interest">
<strong>Find your next mystery:</strong>
<a href="psychological-mystery-books.html">Psychological mystery books</a>
<a href="mystery-books.html">New mystery books &amp; thrillers</a>
<a href="kindle-unlimited-mystery-books.html">{ku_count} Kindle Unlimited editions</a>
</nav></div></section>
{home_short_mysteries_section(short_data)}
<section class="jt-listen-strip jt-bundle-offer" id="merchandise" aria-label="JayTree collectible merchandise"><div class="jt-wrap"><div><strong>The mystery continues beyond the page.</strong><span>Apparel, coffee mugs and collectible stickers &middot; Browse prices &middot; Made to order</span></div><div class="jt-bundle-actions"><a class="jt-btn primary" href="merch.html" data-track="storefront_merchandise" data-placement="home_merchandise">Browse JayTree Merchandise</a></div></div></section>
<section class="jt-case-feature" id="challenge"><div class="jt-wrap"><span class="jt-overline">Mystery Challenge · Case 001</span><h2>Can you solve the case?</h2><div class="jt-actions"><a class="jt-btn secondary" href="experiences-v2.html">Explore the mysteries</a><a class="jt-text-link" href="https://www.youtube.com/watch?v=643W5-_bLPA">Watch the case →</a></div></div></section>'''+newsletter())


def short_mysteries_schema(short_data):
    origin = "https://jaytreebooks.com/"
    page_url = origin + "short-mysteries.html"
    shows = short_data.get("shows", [])
    series_items = []
    video_nodes = []
    for idx, show in enumerate(shows, start=1):
        slug = show["slug"]
        show_url = f"{page_url}#{slug}"
        node = {
            "@type": "CreativeWorkSeries",
            "@id": show_url,
            "name": f"{show['title']} — Short Mystery Season {int(show.get('season_number', 1))}",
            "description": show["hook"],
            "genre": ["Mystery", "Psychological thriller", "Short mystery series"],
            "inLanguage": "en",
            "url": show.get("playlist_url") or show_url,
            "publisher": {"@id": origin + "#publisher"},
            "isBasedOn": {
                "@type": "Book",
                "name": show.get("book_title") or show["title"],
                "url": origin + show["book_page"],
            },
        }
        if show.get("image"):
            node["image"] = origin + show["image"]
        elif show.get("episodes") and show["episodes"][0].get("cover"):
            node["image"] = origin + show["episodes"][0]["cover"]
        if show.get("playlist_url"):
            node["sameAs"] = [short_data["channel_url"], show["playlist_url"]]
        eps = show.get("episodes") or []
        if eps:
            ep_refs = []
            for ep in eps:
                vid = ep["video_id"]
                num = int(ep["number"])
                v_id = f"{page_url}#{slug}-s1e{num:02d}"
                ep_refs.append({"@id": v_id})
                v_node = {
                    "@type": "VideoObject",
                    "@id": v_id,
                    "name": f"{ep['title']} | {show['title']} S1 E{num}",
                    "description": ep["hook"],
                    "thumbnailUrl": (origin + ep["cover"]) if ep.get("cover") else f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
                    "contentUrl": ep["url"],
                    "embedUrl": f"https://www.youtube.com/embed/{vid}",
                    "isPartOf": {"@id": show_url},
                    "publisher": {"@id": origin + "#publisher"},
                }
                if ep.get("published"):
                    v_node["uploadDate"] = ep["published"]
                video_nodes.append(v_node)
            node["hasPart"] = ep_refs
        series_items.append({"@type": "ListItem", "position": idx, "item": node})

    graph = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebPage",
                "@id": page_url + "#webpage",
                "url": page_url,
                "name": "Short Mysteries on YouTube | Seasons & Episodes | JayTree Books",
                "description": "Watch The Hollow Bell Season 1 short mystery series on YouTube (@JayTreeBooks) and preview four upcoming realistic live-action mystery seasons.",
                "isPartOf": {"@id": origin + "#website"},
                "about": {"@id": origin + "#publisher"},
                "mainEntity": {"@id": page_url + "#series-list"},
                "breadcrumb": {"@id": page_url + "#breadcrumb"},
                "inLanguage": "en",
            },
            {
                "@type": "BreadcrumbList",
                "@id": page_url + "#breadcrumb",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "JayTree Books", "item": origin},
                    {"@type": "ListItem", "position": 2, "name": "Short Mysteries", "item": page_url},
                ],
            },
            {
                "@type": "ItemList",
                "@id": page_url + "#series-list",
                "name": "JayTree Books Short Mysteries Seasons on YouTube",
                "numberOfItems": len(series_items),
                "itemListElement": series_items,
            },
            *video_nodes,
        ],
    }
    payload = json.dumps(graph, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return (
        "<!-- JAYTREE_SHORT_MYSTERIES_SCHEMA_START -->\n"
        f'<script type="application/ld+json">{payload}</script>\n'
        "<!-- JAYTREE_SHORT_MYSTERIES_SCHEMA_END -->"
    )


def short_mysteries(short_data):
    channel_url = e(short_data["channel_url"])
    sub_url = e(short_data["subscribe_url"])
    handle = e(short_data["channel_handle"])
    shows = short_data["shows"]
    live_show = next(s for s in shows if s["status"] == "streaming")
    upcoming = [s for s in shows if s["status"] != "streaming"]
    live_eps = live_show.get("episodes", [])
    planned = int(live_show.get("planned_episodes", 20))
    latest_ep = live_eps[-1] if live_eps else None

    ep_cards = []
    for ep in live_eps:
        num = int(ep["number"])
        img_src = ep.get("cover") or f"https://i.ytimg.com/vi/{ep['video_id']}/hqdefault.jpg"
        ep_label = f"Season 1 · Episode {num}" + (f" · {ep['episode_name']}" if ep.get("episode_name") else "")
        ep_cards.append(f'''<article class="jt-ep-card" data-episode="{num}" data-video-id="{e(ep['video_id'])}">
<img src="{e(img_src)}" alt="{e(live_show['title'])} Season 1 Episode {num}: {e(ep['title'])}" width="540" height="960" loading="lazy" decoding="async">
<header><small>{e(ep_label)}</small><h3>{e(ep['title'])}</h3></header>
<p>{e(ep['hook'])}</p>
<div class="jt-card-footer"><a class="jt-btn youtube" href="{e(ep['url'])}" target="_blank" rel="noopener noreferrer" data-track="short_mysteries_episode_click" data-book="{e(live_show['slug'])}" data-placement="watch_hub_s1e{num:02d}">Watch Ep {num} on YouTube</a></div></article>''')

    next_num = (int(latest_ep["number"]) + 1) if latest_ep else 1
    next_copy = (
        f"Episode {next_num} of {planned} is next — subscribe on YouTube so you don't miss the drop."
        if next_num <= planned
        else f"All {planned} Season 1 episodes are streaming now on YouTube."
    )

    upcoming_cards = []
    for s in upcoming:
        slug = e(s["slug"])
        upcoming_cards.append(f'''<article class="jt-season-detail-card" id="{slug}" data-sm-upcoming="{slug}">
<img src="{e(s['image'])}" alt="{e(s['image_alt'])}" width="424" height="424" loading="lazy" decoding="async">
<div class="jt-season-detail-body">
  <span class="jt-watch-badge realistic">{e(s['visual_badge'])}</span>
  <h3>{e(s['title'])}</h3>
  <div class="jt-season-specs">Season 1 · {int(s['planned_episodes'])} episodes · {e(s['episode_length'])} · {e(s['order_note'])}</div>
  <p>{e(s['hook'])}</p>
  <div class="jt-card-footer">
    <a class="jt-btn youtube" href="{sub_url}" target="_blank" rel="noopener noreferrer" data-sm-upcoming-cta="1" data-track="short_mysteries_youtube_subscribe" data-book="{slug}" data-placement="watch_hub_upcoming_{slug}">Subscribe for Episode 1</a>
    <a class="jt-text-link" href="{e(s['book_page'])}">Explore the novel →</a>
  </div>
</div></article>''')

    latest_link_html = (
        f'<a class="jt-text-link" href="{e(latest_ep["url"])}" target="_blank" rel="noopener noreferrer" data-sm-latest-link="{e(live_show["slug"])}" data-track="short_mysteries_episode_click" data-book="{e(live_show["slug"])}" data-placement="watch_hub_latest">Watch Latest (Ep {int(latest_ep["number"])}: {e(latest_ep["title"])}) →</a>'
        if latest_ep else ""
    )

    return body(
        "watch",
        "Short Mysteries on YouTube | Seasons & Episodes",
        "Watch The Hollow Bell Season 1 short mystery series on YouTube (@JayTreeBooks) and preview four upcoming realistic live-action mystery seasons.",
        f'''<section class="jt-subhero"><div class="jt-wrap">
<span class="jt-overline">Watch on YouTube · {handle}</span>
<h1>Serialized mysteries,<br><em>one episode at a time.</em></h1>
<p>Binge bite-sized mystery seasons built for YouTube Shorts — starting with <strong>{e(live_show['title'])} Season 1</strong> (animated, streaming now) and followed by four standalone seasons filmed in a <strong>realistic live-action visual style</strong>.</p>
<div class="jt-actions">
  <a class="jt-btn youtube" href="{e(live_show['playlist_url'])}" target="_blank" rel="noopener noreferrer" data-track="short_mysteries_youtube_playlist" data-book="{e(live_show['slug'])}" data-placement="watch_hub_hero_playlist">Watch Season 1 Playlist on YouTube</a>
  <a class="jt-btn primary" href="{sub_url}" target="_blank" rel="noopener noreferrer" data-track="short_mysteries_youtube_subscribe" data-placement="watch_hub_hero_subscribe">Subscribe to {handle}</a>
  <a class="jt-btn secondary" href="#upcoming-seasons">Preview Realistic Seasons</a>
</div></div></section>

<section class="jt-section jt-dark" id="{e(live_show['slug'])}"><div class="jt-wrap">
<div class="jt-shelf-heading">
  <div>
    <span class="jt-watch-badge live">{e(live_show['visual_badge'])}</span>
    <h2>{e(live_show['title'])} · Season 1</h2>
  </div>
  {latest_link_html}
</div>
<p>{e(live_show['hook'])}</p>
<div class="jt-watch-meta"><span data-sm-count="{e(live_show['slug'])}" data-sm-planned="{planned}">{len(live_eps)} of {planned} episodes live now</span><span>{e(live_show['visual_style'])}</span><span>{e(live_show['episode_length'])}</span><span>{e(live_show['cadence'])}</span></div>
<div class="jt-actions">
  <a class="jt-btn youtube" href="{e(live_show['playlist_url'])}" target="_blank" rel="noopener noreferrer" data-track="short_mysteries_youtube_playlist" data-book="{e(live_show['slug'])}" data-placement="watch_hub_s1_playlist">Play Season 1 in Order on YouTube</a>
  <a class="jt-btn secondary" href="{e(live_show['book_page'])}">Read the Novel: {e(live_show['title'])}</a>
  <a class="jt-text-link" href="{e(live_show['separate_url'])}">Looking for the separate full-length animated mini-series? →</a>
</div>
<div class="jt-ep-grid" data-sm-episode-grid="{e(live_show['slug'])}">{"".join(ep_cards)}</div>
<div class="jt-upcoming-tracker">
  <div>
    <span class="jt-overline">Season 1 · 20 Episodes Total</span>
    <h3>More episodes drop every week on YouTube</h3>
    <p data-sm-next="{e(live_show['slug'])}" data-sm-planned="{planned}">{e(next_copy)}</p>
  </div>
  <div class="jt-actions">
    <a class="jt-btn youtube" href="{sub_url}" target="_blank" rel="noopener noreferrer" data-track="short_mysteries_youtube_subscribe" data-placement="watch_hub_tracker_subscribe">Subscribe on YouTube</a>
    <a class="jt-btn secondary" href="{channel_url}" target="_blank" rel="noopener noreferrer" data-track="short_mysteries_channel" data-placement="watch_hub_tracker_channel">Visit {handle}</a>
  </div>
</div>
</div></section>

<section class="jt-section" id="upcoming-seasons"><div class="jt-wrap">
<span class="jt-overline">Upcoming Seasons · Live-Action Realistic Visual Style</span>
<h2>Four realistic mystery seasons coming next.</h2>
<p>Every upcoming season moves from animation to a <strong>photorealistic live-action look</strong> — 12 standalone episodes per novel (2–3 minutes each), premiering directly on <a class="jt-text-link" href="{channel_url}" target="_blank" rel="noopener noreferrer">{handle}</a>. Release dates are announced on YouTube first.</p>
<div class="jt-season-detail-grid">{"".join(upcoming_cards)}</div>
<p class="jt-disclosure-note">Stories by JayTree Books. Episodes are created with AI video tools and AI-generated voices. Visual previews show early realistic look concepts for upcoming seasons; no release dates are implied. <em>The Hollow Bell</em> vertical short mystery series is separate from the <a class="jt-text-link" href="animated-series.html">full-length animated mini-series</a>.</p>
</div></section>''' + newsletter(),
        extra_head=legacy_block("ORG_SCHEMA") + "\n" + short_mysteries_schema(short_data),
    )


def series():
    cards=[
      ("Where Mercy Stood","images/upcoming/where-mercy-stood-1600.webp","A town stood here. The records tell another story.","where-mercy-stood"),
      ("The Fifth Copy","images/upcoming/the-fifth-copy-1600.webp","Five copies. One missing original. Whose version would you trust?","the-fifth-copy"),
      ("The Sixth Town","images/upcoming/the-sixth-town-1600.webp","The road is familiar. The history isn't.","the-sixth-town")
    ]
    art="".join(media_card("upcoming-books.html#"+slug,img,"Upcoming · working title",title,hook) for title,img,hook,slug in cards)
    return body("series","The JayTree Mystery Universe & Upcoming Novels","Follow the mystery universe and preview Where Mercy Stood, The Fifth Copy and The Sixth Town.",
    '''<section class="jt-subhero"><div class="jt-wrap"><span class="jt-overline">One universe · distinct mysteries</span>
<h1>Every secret leads <em>somewhere.</em></h1><p>Discover the published novels, then follow three upcoming mysteries built around disputed records, missing originals and histories that refuse to agree. All release dates are to be announced.</p>
<div class="jt-actions"><a class="jt-btn primary" href="books.html">Read the published books</a><a class="jt-btn secondary" href="upcoming-books.html">Read the full previews</a></div></div></section>
<section class="jt-section"><div class="jt-wrap"><h2>Upcoming novels</h2><div class="jt-media-grid">'''+art+'''</div><p style="margin-top:20px">Working titles and promotional concept art. No preorders or release dates are implied.</p></div></section>
<section class="jt-section jt-dark"><div class="jt-wrap"><span class="jt-overline">Start anywhere</span><h2>The stories before them.</h2><p>The five published novels and Hollow Bell novella stand on their own, with threads readers may recognize across the wider mystery universe.</p><div class="jt-actions"><a class="jt-btn primary" href="books.html">Browse published books</a><a class="jt-btn secondary" href="samples.html">Read a free first chapter</a></div></div></section>'''+newsletter())

def news():
    arts=[
      ("short-mysteries.html","images/short-mysteries/the-absconding-realistic.webp","Now on YouTube","Short Mysteries — Season 1 & realistic upcoming seasons","Watch The Hollow Bell Season 1 now and preview four realistic live-action seasons coming to @JayTreeBooks."),
      ("upcoming-books.html","images/upcoming/where-mercy-stood-1600.webp","Manuscript updates","Three upcoming novels","Discover the next stories taking shape."),
      ("animated-series.html","images/optimized/hollow-bell-series-trailer.webp","Full-length adaptation","The Hollow Bell animated mini-series","Watch the official trailer for the separate full-length animated mini-series."),
    ]
    tiles="".join(media_card(*p) for p in arts)
    return body("news","News & Upcoming Mysteries","Follow upcoming JayTree novels, cinematic trailers and mystery-reader updates.",
    '''<section class="jt-subhero"><div class="jt-wrap"><span class="jt-overline">Behind the pages</span><h1>Something new is <em>taking shape.</em></h1>
<p>New mysteries, trailers, reader guides, and case-file reveals—organized so you can explore without hunting through the homepage.</p></div></section>
<section class="jt-section"><div class="jt-wrap"><span class="jt-overline">Explore the latest project areas</span><h2>Follow your favorite story.</h2><div class="jt-media-grid">'''+tiles+'''</div></div></section>
<section class="jt-section jt-dark"><div class="jt-wrap"><span class="jt-overline">More from JayTree</span><h2>Take the mystery with you.</h2><p>Watch original video work or find us on social channels for short-form clues and atmosphere.</p><div class="jt-actions"><a class="jt-btn primary" href="https://www.youtube.com/@JayTreeBooks" target="_blank" rel="noopener noreferrer">JayTree Books on YouTube</a><a class="jt-btn secondary" href="experiences-v2.html">Videos & Challenges</a></div></div></section>'''+newsletter())

def experiences():
    return body("experiences","Mystery Challenges, Videos & Reading Experiences","Watch mystery case reveals, cinematic book trailers and JayTree video experiences.",
    '''<section class="jt-subhero"><div class="jt-wrap"><span class="jt-overline">Watch · Question · Solve</span><h1>Don't just read<br><em>the mystery.</em></h1>
<p>Discover cinematic book trailers, mini-series work, and interactive mysteries that carry the suspense beyond the page.</p></div></section>
<section class="jt-section" id="platform-puzzle" aria-labelledby="platform-title"><div class="jt-wrap jt-rail">
  <div>
    <span class="jt-overline">The Train That Left Twice</span>
    <h2 id="platform-title">One engine. Two departures at 11:17.</h2>
    <p>The porter slides three tickets under the glass. &ldquo;Meet me at the platform caf&eacute;,&rdquo; he says. &ldquo;You can work out its name.&rdquo;</p>
    <p>Try the free puzzle. Then take on five different locks in the full escape room. Play solo or with up to three friends using the offline browser game or the printable case.</p>
    <a class="jt-btn primary" href="https://shop.jaytreebooks.com/b/29gdG" data-track="digital_product_click" data-book="train-that-left-twice" data-placement="platform_puzzle">Get the escape room &middot; $3.99</a>
  </div>
  <div class="jt-rail-ticket">
    <span class="jt-overline">Larkspur Junction &nbsp; / &nbsp; Arrivals</span>
    <p>Sort the tickets from earliest to latest. Take the numbered letter of each destination, counting from 1.</p>
    <table aria-label="Three tickets from the same evening">
      <thead><tr><th scope="col">Arrival</th><th scope="col">Destination</th><th scope="col">Letter</th></tr></thead>
      <tbody>
        <tr><td>9:42 PM</td><td>HEATH</td><td>3</td></tr>
        <tr><td>9:07 PM</td><td>STATION</td><td>2</td></tr>
        <tr><td>9:18 PM</td><td>PIER</td><td>3</td></tr>
      </tbody>
    </table>
    <details><summary>Reveal the caf&eacute; name</summary>
      <p><strong>TEA.</strong> The 9:07 gives you the T in STATION, the 9:18 gives you the E in PIER, and the 9:42 gives you the A in HEATH.</p>
    </details>
  </div>
  <div class="jt-rail-more">
    <h3>Prefer a detective case?</h3>
    <p>A brass compass is missing from the Ashford Museum. Four people had access. Use the interviews and records in <em>The Missing Meridian</em> to find the thief and the hiding place.</p>
    <div class="jt-actions">
      <a class="jt-btn secondary" href="https://shop.jaytreebooks.com/b/doO1r" data-track="digital_product_click" data-book="missing-meridian" data-placement="platform_case">Get the printable case &middot; $1.99</a>
      <a class="jt-text-link" href="samples.html#listen-tonight">Try a free audiobook sample</a>
      <a class="jt-text-link" href="https://shop.jaytreebooks.com/" data-track="digital_store_click" data-placement="platform_store">Browse all downloads</a>
    </div>
  </div>
</div></section>
<section class="jt-section jt-dark"><div class="jt-wrap"><span class="jt-overline">Case #001 · Reveal live</span><h2>Can you solve it before the reveal?</h2><p>Watch the mystery case, decide which clues mattered, then see the official reveal.</p>
<div class="jt-actions"><a class="jt-btn primary" href="https://www.youtube.com/watch?v=643W5-_bLPA" target="_blank" rel="noopener noreferrer">Watch full case</a>
<a class="jt-btn secondary" href="https://www.youtube.com/watch?v=R-5cB9FaVOA" target="_blank" rel="noopener noreferrer">Watch the reveal</a></div></div></section>
<section class="jt-section jt-dark"><div class="jt-wrap"><span class="jt-overline">Watch more</span><h2>Choose another mystery.</h2>
<div class="jt-media-grid">'''+media_card("short-mysteries.html","images/short-mysteries/the-correction-realistic.webp","YouTube Shorts Series","Short Mysteries","Watch The Hollow Bell Season 1 now and preview four realistic upcoming seasons.")+media_card("animated-series.html","images/optimized/hollow-bell-series-trailer.webp","Full-length adaptation","Animated mini-series","Explore the separate full-length Hollow Bell animated series.")+media_card("upcoming-books.html#cinematic-teaser","images/upcoming/where-mercy-stood-1600.webp","Next in the universe","Upcoming novels teaser","A 27-second glimpse of the next JayTree mysteries.")+'''</div></div></section>'''+newsletter())

def ensure_buy_panel(source,book,path):
    if book and 'jt-detail-buy' not in source:
        actions=[]
        slug=e(book["slug"])
        if book.get("amazon_url"):
            actions.append('<a class="jt-btn secondary" href="'+e(book["amazon_url"])+'" target="_blank" rel="noopener noreferrer" data-track="amazon" data-book="'+slug+'">Buy the Book</a>')
        if book.get("chapter_page"):
            actions.append('<a class="jt-btn secondary" href="../'+e(book["chapter_page"])+'" data-track="chapter" data-book="'+slug+'">Read Chapter One</a>')
        if book.get("sample_page"):
            actions.append('<a class="jt-btn secondary" href="../'+e(book["sample_page"])+'" data-track="audio_preview" data-book="'+slug+'">Hear a Sample</a>')
        if book.get("audiobook_status") == "available":
            actions.insert(0,'<a class="jt-btn primary" href="'+e(book["payhip_url"])+'" target="_blank" rel="noopener noreferrer" data-track="audiobook_payhip" data-book="'+slug+'">Buy Vivian Audiobook · $'+e(book["audiobook_price_usd"])+'</a>')
        label=e(book["title"])+(" (Novella)" if book["edition"]=="Novella" else "")
        strip='<aside class="jt-detail-buy" aria-label="Choose format for '+label+'"><p>Choose your edition · Vivian audiobook available now; other narrators coming soon.</p><div class="jt-actions">'+''.join(actions)+'</div></aside>'
        m=re.search(r'<section class="book-hero[^"]*".*?</section>',source,flags=re.S)
        if not m:
            raise ValueError(str(path)+" missing existing book hero")
        source=source[:m.end()]+'\n'+strip+source[m.end():]
    if book and 'id="audiobook"' not in source:
        source = source.replace('<aside class="jt-detail-buy"', '<aside id="audiobook" class="jt-detail-buy"', 1)
    return source

def remove_duplicate_legacy_header(source):
    """Keep the new accessible site header; remove only the replaced legacy one.

    Called by the source generator so future --write runs never restore two
    competing navigation bars and duplicate landmark links on public pages.
    """
    if '<header class="jt-header">' not in source:
        return source
    cleaned, count = re.subn(
        r'<header\s+class="nav"[^>]*>.*?</header>\s*',
        '', source, count=1, flags=re.S | re.I
    )
    source = cleaned if count else source
    # The replaced classic header also had the only keyboard navigation
    # landmark on some pages. Keep a consistent focusable skip link.
    if '<a class="jt-skip"' not in source and re.search(r'<main\b', source, re.I):
        source = re.sub(r'<body\b[^>]*>', lambda m: m.group(0) +
            '\n<a class="jt-skip" href="#main">Skip to main content</a>', source,
            count=1, flags=re.I)
    if re.search(r'<main\b', source, re.I) and not re.search(r'<main\b[^>]*\bid="main"',source,re.I):
        source = re.sub(r'<main\b', '<main id="main"', source, count=1, flags=re.I)
    return source


def ensure_short_mystery_callout(source, book, short_data):
    """Add or refresh the Short Mysteries YouTube callout on each novel page."""
    if not book or book.get("edition") == "Novella" or not short_data:
        return source
    shows_by_slug = {s["slug"]: s for s in short_data.get("shows", [])}
    show = shows_by_slug.get(book["slug"])
    if not show:
        return source
    start = "<!-- JAYTREE_SHORT_MYSTERY_CALLOUT_START -->"
    end = "<!-- JAYTREE_SHORT_MYSTERY_CALLOUT_END -->"
    sub_url = e(short_data["subscribe_url"])
    slug = e(show["slug"])
    if show["status"] == "streaming":
        eps = show.get("episodes", [])
        thumb = "../" + e(eps[0]["cover"]) if eps and eps[0].get("cover") else ""
        img_tag = f'<img src="{thumb}" alt="{e(show["title"])} Season 1 Episode 1 cover" width="96" height="170" loading="lazy" decoding="async">' if thumb else ""
        block = (
            f'{start}\n'
            f'<aside class="jt-book-watch-callout has-thumb is-vertical" id="short-mystery-callout" aria-label="Watch {e(show["title"])} Short Mystery Season 1 on YouTube">'
            f'{img_tag}'
            f'<div><span class="jt-watch-badge live">{e(show["visual_badge"])}</span>'
            f'<h2>Watch {e(show["title"])} Season 1 on YouTube</h2>'
            f'<p>{len(eps)} of {int(show["planned_episodes"])} one-minute vertical episodes are streaming now on <strong>{e(short_data["channel_handle"])}</strong> (separate from the full-length animated mini-series). {e(show["cadence"])}.</p>'
            f'<div class="jt-actions">'
            f'<a class="jt-btn youtube" href="{e(show["playlist_url"])}" target="_blank" rel="noopener noreferrer" data-track="short_mysteries_youtube_playlist" data-book="{slug}" data-placement="book_page_playlist">Watch Season 1 on YouTube</a>'
            f'<a class="jt-btn primary" href="{sub_url}" target="_blank" rel="noopener noreferrer" data-track="short_mysteries_youtube_subscribe" data-book="{slug}" data-placement="book_page_subscribe">Subscribe on YouTube</a>'
            f'<a class="jt-btn secondary" href="../short-mysteries.html#{slug}" data-track="short_mysteries_hub" data-book="{slug}" data-placement="book_page_guide">Episode Guide</a>'
            f'</div></div></aside>\n{end}'
        )
    else:
        thumb = "../" + e(show["image"])
        block = (
            f'{start}\n'
            f'<aside class="jt-book-watch-callout has-thumb" id="short-mystery-callout" aria-label="{e(show["title"])} upcoming realistic YouTube series">'
            f'<img src="{thumb}" alt="{e(show["image_alt"])}" width="112" height="112" loading="lazy" decoding="async">'
            f'<div><span class="jt-watch-badge realistic">{e(show["visual_badge"])}</span>'
            f'<h2>{e(show["title"])} is coming to YouTube in a realistic live-action style</h2>'
            f'<p>Season 1 ({int(show["planned_episodes"])} episodes, {e(show["episode_length"])}) is planned for <strong>{e(short_data["channel_handle"])}</strong> after <em>The Hollow Bell</em> Season 1 wraps. Subscribe now so you don\'t miss Episode 1.</p>'
            f'<div class="jt-actions">'
            f'<a class="jt-btn youtube" href="{sub_url}" target="_blank" rel="noopener noreferrer" data-track="short_mysteries_youtube_subscribe" data-book="{slug}" data-placement="book_page_subscribe">Subscribe on YouTube</a>'
            f'<a class="jt-btn secondary" href="../short-mysteries.html#{slug}" data-track="short_mysteries_hub" data-book="{slug}" data-placement="book_page_guide">Preview All Seasons</a>'
            f'</div></div></aside>\n{end}'
        )
    if start in source and end in source:
        return re.sub(re.escape(start) + r".*?" + re.escape(end), lambda _: block, source, count=1, flags=re.S)
    marker = re.search(r'<aside[^>]*class="jt-detail-buy"[^>]*>.*?</aside>', source, flags=re.S)
    if marker:
        return source[:marker.end()] + "\n" + block + source[marker.end():]
    return source


def customize(path,root="",page="",book=None,short_data=None):
    source=path.read_text(encoding="utf-8")
    if 'jt-cinematic jt-modernized' in source:
        source = re.sub(r'<header class="jt-header">.*?</header>', lambda m: header(page,root), source, count=1, flags=re.S)
        source = remove_duplicate_legacy_header(ensure_buy_panel(source,book,path))
        return ensure_short_mystery_callout(source, book, short_data)
    # Preserve canonical URLs, structured data, existing main/story sections,
    # action hooks, lazy video playback, PWA, Kit and GA4.
    style=f'<link rel="stylesheet" href="{root}cinematic-site-v2.css">\n'
    script=f'<script src="{root}cinematic-site-v2.js" defer></script>\n'
    if '</head>' not in source:
        raise ValueError(str(path)+" has no closing head")
    source=source.replace('</head>',style+'</head>',1)
    source,count=re.subn(r'<body\b([^>]*)>',lambda m:'<body'+m.group(1).replace('class="','class="jt-cinematic jt-modernized ',1) + (' class="jt-cinematic jt-modernized"' if 'class="' not in m.group(1) else '')+f' data-jt-root="{root}">',source,count=1,flags=re.I)
    if count!=1: raise ValueError(str(path)+" missing body")
    idx=source.index('>',source.index('<body'))+1
    source=source[:idx]+'\n'+header(page,root)+'\n'+source[idx:]
    if '</body>' not in source:raise ValueError(str(path)+" missing end body")
    source=source.replace('</body>',script+'</body>',1)
    source=ensure_buy_panel(source,book,path)
    source=remove_duplicate_legacy_header(source)
    return ensure_short_mystery_callout(source, book, short_data)


def modernize_catalog(page, key):
    """Shared navigation for the three generated storefronts without altering static cards."""
    source=(ROOT/page).read_text(encoding="utf-8")
    if '<header class="jt-header">' in source:
        return re.sub(r'<header class="jt-header">.*?</header>', lambda m: header(key), source, count=1, flags=re.S)
    old=re.search(r'<header class="sf-(?:header|cine-header)"[^>]*>.*?</header>',source,flags=re.S)
    if not old:
        raise ValueError(page+" missing old header")
    source=source[:old.start()]+header(key)+source[old.end():]
    if '<body class="sf-site ' not in source:
        raise ValueError(page+" missing body class")
    source=source.replace('<body class="sf-site ','<body class="jt-cinematic sf-site ',1)
    source=source.replace('</head>','<link rel="stylesheet" href="cinematic-site-v2.css">\n</head>',1)
    source=source.replace('</body>','<script src="cinematic-site-v2.js" defer></script>\n</body>',1)
    return source


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    action=parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--write",action="store_true")
    action.add_argument("--check",action="store_true")
    args=parser.parse_args()
    catalog=json.loads(CATALOG.read_text(encoding="utf-8"))
    short_data=load_short_mysteries()
    pages={
      "home-v2.html":home(catalog, short_data),
      "short-mysteries.html":short_mysteries(short_data),
      "series-v2.html":series(),
      "news-v2.html":news(),
      "experiences-v2.html":experiences()
    }
    # The catalog cards remain generated by build_storefront_catalog.py.
    for page,key in (("books.html","books"),("samples.html","samples"),("audiobooks.html","audio")):
        pages[page]=modernize_catalog(page,key)
    # Keep merch.html shared header in sync without touching its generated catalog.
    if (ROOT/"merch.html").exists():
        pages["merch.html"]=modernize_catalog("merch.html","merch")
    # Preserve complete listening player scripts and chapter text; add only common chrome.
    for folder,pattern in (("audio","book-*-sample.html"),("chapters","book-*-first-chapter.html")):
        for f in sorted((ROOT/folder).glob(pattern)):
            pages[str(f.relative_to(ROOT)).replace("\\","/")]=customize(f,root="../")
    # Modernize, without replacing, original evergreen and commerce editorial pages.
    for path in LEGACY:
        f=ROOT/path
        if f.exists():pages[path]=customize(f, page="about" if path=="about.html" else "")
    for b in catalog["books"]:
        f=ROOT/b["book_page"]
        if f.exists() and b["book_status"]=="published":
            pages[b["book_page"]]=customize(f,root="../",book=b,short_data=short_data)
    from apply_social_previews import apply_to_markup
    changed=[]
    for path,html_doc in pages.items():
        html_doc=apply_to_markup(path, html_doc)
        f=ROOT/path
        if not f.exists() or f.read_text(encoding="utf-8")!=html_doc:
            changed.append(path)
            if args.write:
                f.parent.mkdir(parents=True,exist_ok=True)
                f.write_text(html_doc,encoding="utf-8")
    if args.check and changed:
        print("Out of sync:",", ".join(changed))
        return 1
    print(("Built" if args.write else "Validated"),len(pages),"full-site pages; updated",len(changed))
    if changed:print("Changed:",", ".join(changed))
    return 0
if __name__=="__main__":
    raise SystemExit(main())
