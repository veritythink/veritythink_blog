"""Build the VerityThink blog preview site. Standard library only.

Input: sanitized snapshots under content/posts/<folder>/ (exported from the
authoring Google Docs) plus content/site.json (Site tab of the Sheet).
This build does not fetch private Google data or deploy Pages itself.

URL model:
- Canonical post pages: /post/<YYYY-MM-DD-slug>/
- Legacy Tumblr paths /post/<id>/ and /post/<id>/<slug>/ serve redirect stubs
  (browser redirects; server 301s are not possible on GitHub Pages).
- The labelled pipeline test post keeps its pilot URL and stays out of the
  index, post navigation and RSS.
"""
import email.utils
import hashlib
import html
import json
from datetime import datetime, timezone
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parent
OUT = ROOT / '_site'
POSTS_ROOT = ROOT / 'content' / 'posts'

# Public URL configuration. At live cutover these become
# BASE = '' and SITE_URL = 'https://blog.veritythink.com'.
BASE = ''
SITE_URL = 'https://blog.veritythink.com'

# The import step blocks every private source ID (sheet, Posts folder, all
# source Docs); this is defence-in-depth with the two public-known IDs plus
# payload markers. Legacy public links (incl. old public Google links) pass.
BLOCKED = ['1ylsr0porjld59j9xg1jbzecnu1s0klyl', '11qcbcyin-3glyu2gytxgij54kprhydum', 'data:image', '<script', '<iframe', '<form']

CSS = '''
:root{--ink:#22211e;--paper:#ffffff;--red:#a72b31;--line:#d8d2c6;--grey:#6b675e}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink)}
a{color:var(--red);text-underline-offset:3px}a:hover{color:#6b151b}
.wrap{max-width:1120px;margin:auto;padding:0 28px}
.banner{font:12px/1.5 system-ui,sans-serif;background:var(--red);color:#fff;text-align:center;padding:9px 18px;letter-spacing:.07em;text-transform:uppercase}
.banner a{color:#fff;text-decoration:underline}
.topbar{display:flex;justify-content:space-between;align-items:center;padding:14px 0 0;font:11px system-ui,sans-serif;letter-spacing:.14em;text-transform:uppercase}
.topbar .feed{color:var(--grey);text-decoration:none}.topbar .feed:hover{color:var(--red)}
.topbar nav a{color:var(--ink);text-decoration:none;margin-left:22px}.topbar nav a:hover{color:var(--red)}
.masthead{padding:30px 0 18px;border-bottom:4px double var(--ink);text-align:center}
.name{font:bold clamp(42px,8vw,76px)/1 Georgia,serif;letter-spacing:-.06em;color:var(--ink);text-decoration:none}
.tagline{font:11px/1.5 system-ui,sans-serif;letter-spacing:.22em;text-transform:uppercase;margin:14px 0 0;color:var(--grey)}
.edition{display:flex;justify-content:space-between;border-bottom:1px solid var(--line);padding:11px 0;font:10px system-ui,sans-serif;letter-spacing:.12em;text-transform:uppercase;color:var(--grey)}
article{max-width:750px;margin:50px auto 60px}
.kicker{font:11px system-ui,sans-serif;color:var(--red);text-transform:uppercase;letter-spacing:.16em}
h1{font:normal clamp(36px,6vw,56px)/1.08 Georgia,serif;letter-spacing:-.03em;margin:15px 0 20px}
.byline{border-top:1px solid var(--line);border-bottom:1px solid var(--line);padding:12px 0;margin:25px 0 32px;font:12px system-ui,sans-serif;color:var(--grey);letter-spacing:.04em}
.body{font:19px/1.75 Georgia,serif}.body p{margin:0 0 24px}.body>p:first-child{font-size:23px;line-height:1.6}
.body img{display:block;max-width:100%;height:auto;margin:32px auto;background:#fff}
.body blockquote{margin:28px 0;padding:4px 0 4px 22px;border-left:3px solid var(--red);font-style:italic;color:#3a382f}
.body blockquote p{margin:0 0 12px}.body ul,.body ol{margin:0 0 24px;padding-left:26px}.body li{margin:0 0 8px}
.body h2{font:normal 30px/1.2 Georgia,serif;margin:36px 0 14px}.body h3{font:normal 24px/1.25 Georgia,serif;margin:30px 0 12px}
.body h4{font:bold 19px/1.3 Georgia,serif;margin:26px 0 10px}.body hr{border:0;border-top:1px solid var(--line);margin:32px 0}
.note{border-left:3px solid var(--red);padding:10px 18px;font:13px/1.6 system-ui,sans-serif;background:#f6f4ef;margin-top:42px}
.postnav{display:flex;justify-content:space-between;gap:18px;border-top:4px double var(--ink);border-bottom:1px solid var(--line);padding:16px 0;margin-top:46px;font:13px/1.5 system-ui,sans-serif}
.postnav a{text-decoration:none;color:var(--ink);max-width:46%}.postnav a:hover{color:var(--red)}
.postnav .dir{display:block;font:10px;letter-spacing:.14em;text-transform:uppercase;color:var(--grey);margin-bottom:4px}
.postnav .next{text-align:right;margin-left:auto}
footer{background:var(--ink);color:#d1d1d2;padding:40px 6vw;font:14px/1.6 system-ui,sans-serif;display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px}
footer a{color:#fff;text-decoration:none;border-bottom:1px solid var(--red)}footer a:hover{color:var(--red)}
.footLinks{display:flex;gap:24px;flex-wrap:wrap}
@media(max-width:600px){.wrap{padding:0 20px}.topbar nav a{margin-left:14px}.masthead{padding-top:24px}.tagline{letter-spacing:.11em}
article{margin-top:34px}.body{font-size:18px}.body>p:first-child{font-size:21px}footer{display:block}.postnav{flex-direction:column}.postnav a{max-width:100%}.postnav .next{text-align:left}}
'''

CSS += '''
/* direction A: dark header, red edge, pale cards */
:root{--red:#d73a42;--ink:#17181e;--line:#e6e7eb;--grey:#61666c}
html,body{overflow-x:hidden}
a:hover{color:#a72b31}
.topbar,.masthead{background:#17181e;box-shadow:0 0 0 100vmax #17181e;clip-path:inset(0 -100vmax)}
.topbar{padding:18px 0 0;color:#d1d1d2}.topbar .feed{color:#d1d1d2}.topbar .feed:hover,.topbar nav a:hover{color:#ff6a72}
.topbar nav a{color:#fff}
.masthead{position:relative;border-bottom:0;text-align:left;padding:34px 0 60px}
.masthead::after{content:"";position:absolute;left:-100vmax;right:-100vmax;bottom:0;height:8px;background:#d73a42}
.name{color:#fff}.tagline{color:#ff6a72;font-weight:700;margin-top:18px}
.topbar{justify-content:flex-end;padding-bottom:8px}.topbar nav.sm a{color:#fff;text-decoration:none;margin-left:26px;padding-bottom:3px;border-bottom:2px solid transparent}
.topbar nav.sm a:hover{color:#ff6a72}.topbar nav.sm a.cur{border-bottom-color:#d73a42}
.mt{display:none}.mb{display:none;cursor:pointer;color:#fff}
.backblog{font:13px system-ui,sans-serif;margin:30px 0 0}.backblog a{color:var(--ink);text-decoration:none}.backblog a:hover{color:var(--red)}
@media(max-width:600px){.topbar{flex-wrap:wrap}.mb{display:block;margin-left:auto;padding:6px 0}.topbar nav.sm{display:none;width:100%;flex-direction:column;padding:8px 0 4px}.mt:checked~nav.sm{display:flex}.topbar nav.sm a{margin:0;padding:10px 0;border-bottom:1px solid #2c2d35}.topbar nav.sm a.cur{border-bottom-color:#d73a42}}
.name{transition:color .24s ease-out}.name .dot{color:#d73a42}.name:hover{color:#d73a42}
.edition{border-bottom:0;padding:22px 0 0;color:#61666c}
main .count{border-bottom:0;color:#d73a42;font-weight:700}
main .list{margin-top:28px}
main .list .entry{background:#f7f8fb;border-left:6px solid #d73a42;border-bottom:0;padding:0;display:flex;overflow:hidden;margin-bottom:28px}
main .list .txt{padding:30px 28px;flex:1;min-width:0}
main .list .th{flex:none;width:180px;position:relative;background:#17181e;margin:0}
main .list .th img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block;filter:grayscale(1);transition:filter .25s}
main .list .entry:hover .th img{filter:none}
main .list .th.cv img{object-fit:contain}
main .list .when{color:#d73a42;font-weight:700}
main .list h2{font-weight:bold}main .list a:hover h2{color:#d73a42}
.kicker{font-weight:700;color:#d73a42}
article h1{font-weight:bold}
.body{line-height:1.8}.body p{margin-bottom:28px}
.body blockquote{border-left:6px solid #d73a42}
.postnav{border-top:6px solid #d73a42}
.note{border-left:6px solid #d73a42}
@media(max-width:600px){.masthead{padding:26px 0 44px}main .list .txt{padding:18px 16px}main .list .th{display:none}}
'''

FAVICON_B64 = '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KBRcUin7Az7t7SKEoNKucH3j6s7lPq010+U5hktTW+7HRvRayf3jVG7H5QgEVyqLvNRvY7zL2XhgAUBDTkQcGT/AE0c+zsnZOSzLIIw0tXoPpSCXc8jnHD6M714QCOrdGt959ducX3xl66qsJm2lmT7wKMJOodO5pDlgvwu2A6az9ceCnt/n5U4TJR5QAJQQvJ6fxC5kcF2DXNYkisHzIrrdAMuS5PMOxof0BTDbYahtpfjJ/Iu8uXZlyyUJDo0fxS6NJxuwNJP2LUImIGy7HBWz2k/aoN1LBhIAqTULmREuFGeQIim+UjqJ9nw/QmvIZm0yKROl7t5t/oMeB7TW5FMFDo0cwg89Xrz2AtV2csuymCmRTxeg34HQQ3jd5G9Mm9vJuzW/R1/fO1UzcAAIoG9aPDdynK6ZrCitIdjqL61Ucj94ZMhNmnXchXYwTTB2ofenFJKDI7PYpkOtV+Pc/IsEUUDaTlPOj8H2YSvoQxgkFnEbDVENA/rvcjIfOABAc7Eww43b+PXtS/QAsdKkUybFgk0Q6retfiHAMu8OzPseiU7cUDFdBARXN67y+s1LGNJgojiJ4WYSpSsFcZgo/zaf78UxwYNkAUJr5jNlfjh6fOfGotxKqm8rJAxjRkbSxCpJuLxVbEsQRbvTdVKjSdkpJgoTJB12Y15Z/CmVdoWx/BiOk0G72eTDaqtK7zYAlI6TfnX3EJn0VR6MlydNfjBynKaZSjqp6MSd6K33YZRMplhw8H31tn9hGMn8ty1jN14CyVhhfOf7aurdOj+++iNA4FouuGm0YSYuiO2xJhuTUAqx9f6dXqYxVNzHNX/negutNPHwEEPmra9WS7sQhBA70O0GpMbSlEsO3Z5GObf+OqmASBLwu8lICCE4NjHFtco4/dBHIPDiGvPVVxnOZ3CdMqRsiALIlUCG6ChEAxOOiz1cQlo24h08oohubgxMVUQsBE0zRXyb1xS3VT1HsUJKgZTirpHPduua3RQBxEpR77W2DmTb1zx00uhAgIoVWsVIw0TF4c4gXMNgNp3GvEd+4P8DJIwMzLvjlb0AAAAldEVYdGRhdGU6Y3JlYXRlADIwMTktMDgtMzBUMjE6NTY6NDYrMDA6MDApAqHjAAAAJXRFWHRkYXRlOm1vZGlmeQAyMDE5LTA4LTMwVDIxOjU2OjQ2KzAwOjAwWF8ZXwAAAEZ0RVh0c29mdHdhcmUASW1hZ2VNYWdpY2sgNi43LjgtOSAyMDE0LTA1LTEyIFExNiBodHRwOi8vd3d3LmltYWdlbWFnaWNrLm9yZ9yG7QAAAAAYdEVYdFRodW1iOjpEb2N1bWVudDo6UGFnZXMAMaf/uy8AAAAYdEVYdFRodW1iOjpJbWFnZTo6aGVpZ2h0ADE5Mg8AcoUAAAAXdEVYdFRodW1iOjpJbWFnZTo6V2lkdGgAMTky06whCAAAABl0RVh0VGh1bWI6Ok1pbWV0eXBlAGltYWdlL3BuZz+yVk4AAAAXdEVYdFRodW1iOjpNVGltZQAxNTY3MjAyMjA2NWxsdAAAAA90RVh0VGh1bWI6OlNpemUAMEJClKI+7AAAAFZ0RVh0VGh1bWI6OlVSSQBmaWxlOi8vL21udGxvZy9mYXZpY29ucy8yMDE5LTA4LTMwLzJhNmMyYzgwNGQ3ODY5MzFjMzk5MTFkMjM2MDNmOTgyLmljby5wbmfA7zjgAAAAAElFTkSuQmCC'

LIST_CSS = '''.list{max-width:750px;margin:44px auto 60px}.list a{text-decoration:none;color:var(--ink)}
.list a:hover h2{color:var(--red)}.list h2{font:normal clamp(24px,4vw,34px)/1.18 Georgia,serif;letter-spacing:-.02em;margin:6px 0 8px}
.list .when{font:11px system-ui,sans-serif;color:var(--grey);letter-spacing:.1em;text-transform:uppercase}
.list .teaser{font:17px/1.6 Georgia,serif;color:var(--grey);margin:10px 0 0;overflow-wrap:break-word;hyphens:none}.list .entry{border-bottom:1px solid var(--line);padding:24px 0}
.count{font:11px system-ui,sans-serif;color:var(--grey);letter-spacing:.14em;text-transform:uppercase;border-bottom:1px solid var(--line);padding-bottom:14px}'''

def esc(s):
    return html.escape(str(s), quote=True)

def load_config():
    cfg_path = ROOT / 'content' / 'site.json'
    cfg = {}
    if cfg_path.exists():
        cfg = json.loads(cfg_path.read_text())
    return {
        'site_title': cfg.get('site_title') or 'verity•think',
        'tagline': cfg.get('tagline') or 'Humanitarian ideas. Technology. Possibility.',
        'rss_enabled': (cfg.get('rss_enabled') or 'yes').lower() == 'yes',
        'preview_banner': cfg.get('preview_banner') or '',
        'nav': sorted([(k[:-6], cfg[k]) for k in cfg if k.startswith('nav_') and k.endswith('_label') and cfg.get(k[:-6] + '_url')],
                      key=lambda x: x[0]),
    }

def load_posts():
    posts = []
    for folder in sorted(p for p in POSTS_ROOT.iterdir() if p.is_dir()):
        post = json.loads((folder / 'post.json').read_text())
        assert set(post) - {'teaser', 'seo_description', 'rss_eligible', 'thumbnail'} == {'id', 'slug', 'title', 'date', 'display_date', 'timestamp_utc', 'original_url', 'kind', 'html', 'images'}, folder.name
        assert post['date'] + '-' + post['slug'] == folder.name, folder.name + ': folder must stay date-first and match slug'
        low = post['html'].lower()
        for b in BLOCKED:
            assert b not in low, folder.name + ': blocked content ' + b
        assert post['html'].count('<img ') == len(post['images']) - (1 if post.get('thumbnail') else 0), folder.name + ': image count'
        for name in post['images']:
            assert (folder / 'images' / name).is_file(), folder.name + ': missing ' + name
        posts.append((folder.name, post))
    if not posts:
        raise SystemExit('No approved post snapshot present')
    return posts

def page_head(title, cfg, extra_css='', post=None):
    description = (post.get('seo_description') or post.get('teaser') or post['title']) if post else cfg['tagline']
    url = SITE_URL + (canonical(post) if post and post['kind'] != 'new-test' else BASE + '/post/' + post['id'] + '/' + post['slug'] + '/' if post else BASE + '/')
    metadata = ('<meta name="description" content="' + esc(description) + '">'
                '<link rel="canonical" href="' + esc(url) + '">'
                '<meta property="og:title" content="' + esc(title) + '">'
                '<meta property="og:description" content="' + esc(description) + '">'
                '<meta property="og:url" content="' + esc(url) + '">'
                '<meta property="og:site_name" content="' + esc(cfg['site_title']) + '">'
                '<meta property="og:type" content="' + ('article' if post else 'website') + '">'
                '<meta name="twitter:card" content="summary">'
                '<meta name="twitter:title" content="' + esc(title) + '">'
                '<meta name="twitter:description" content="' + esc(description) + '">')
    if not post:  # blog home: fixed share card (social-card.jpg in the repo root)
        home_title = 'verity\u2022think blog | Andrej Verity'
        home_desc = "Andrej Verity's writing on humanitarian work and technology, from 2011 to today."
        card_url = SITE_URL + BASE + '/social-card.jpg'
        card_alt = 'The blog, since 2011. Art from three posts.'
        metadata = ('<meta name="description" content="' + esc(home_desc) + '">'
                    '<link rel="canonical" href="' + esc(url) + '">'
                    '<meta property="og:title" content="' + esc(home_title) + '">'
                    '<meta property="og:description" content="' + esc(home_desc) + '">'
                    '<meta property="og:url" content="' + esc(url) + '">'
                    '<meta property="og:site_name" content="' + esc(cfg['site_title']) + '">'
                    '<meta property="og:type" content="website">'
                    '<meta property="og:image" content="' + esc(card_url) + '">'
                    '<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
                    '<meta property="og:image:alt" content="' + esc(card_alt) + '">'
                    '<meta name="twitter:card" content="summary_large_image">'
                    '<meta name="twitter:title" content="' + esc(home_title) + '">'
                    '<meta name="twitter:description" content="' + esc(home_desc) + '">'
                    '<meta name="twitter:image" content="' + esc(card_url) + '">')
    if post and post.get('thumbnail'):
        img_url = SITE_URL + canonical(post) + 'images/' + post['thumbnail']
        metadata += '<meta property="og:image" content="' + esc(img_url) + '"><meta name="twitter:image" content="' + esc(img_url) + '">'
    if post:
        metadata += ('<meta name="author" content="Andrej Verity">'
                     '<meta property="article:published_time" content="' + esc(post.get('timestamp_utc') or post['date']) + '">')
        structured = {'@context':'https://schema.org', '@type':'BlogPosting', 'headline':post['title'],
                      'description':description, 'datePublished':post.get('timestamp_utc') or post['date'],
                      'author':{'@type':'Person','name':'Andrej Verity'}, 'url':url,
                      'mainEntityOfPage':{'@type':'WebPage','@id':url}}
        metadata += '<script type="application/ld+json">' + json.dumps(structured, ensure_ascii=False).replace('<', '\\u003c') + '</script>'
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            + ('<meta name="robots" content="noindex,nofollow">' if post and post['kind'] == 'new-test' else '')
            + '<link rel="alternate" type="application/rss+xml" title="' + esc(cfg['site_title']) + '" href="' + BASE + '/feed.xml">'
            + '<link rel="icon" type="image/png" sizes="96x96" href="' + BASE + '/favicon-96x96.png">'
            + metadata + '<title>' + esc(title) + '</title><style>' + CSS + extra_css + '</style></head><body>')

SHARED_MENU = [('Home', 'https://veritythink.com/'), ('Blog', 'https://blog.veritythink.com/'), ('Reading Room', 'https://veritythink.com/papers/'), ('Workshop', 'https://workshop.veritythink.com/'), ('About', 'https://veritythink.com/about/')]

def chrome_top(cfg, edition_left='', edition_right=''):
    nav = ''.join('<a href="' + esc(u) + '">' + esc(l) + '</a>' for l, u in nav_items(cfg))
    out = ('<div class="banner">' + esc(cfg['preview_banner']) + '</div>' if cfg['preview_banner'] else '') + '<div class="wrap">'
    menu = ''.join('<a href="' + u + '"' + (' class="cur" aria-current="page"' if l == 'Blog' else '') + '>' + l + '</a>' for l, u in SHARED_MENU)
    out += ('<div class="topbar"><input type="checkbox" id="mt" class="mt"><label for="mt" class="mb" aria-label="Menu">Menu &#9776;</label>'
            '<nav class="sm">' + menu + '</nav></div>')
    out += ('<header class="masthead"><a class="name" href="https://veritythink.com/">' + esc(cfg['site_title']).replace('\u2022', '<span class="dot">\u2022</span>') + '</a>'
            '<p class="tagline">' + esc(cfg['tagline']) + '</p></header>')
    if edition_left or edition_right:
        out += '<div class="edition"><span>' + esc(edition_left) + '</span><span>' + esc(edition_right) + '</span></div>'
    return out

def nav_items(cfg):
    # cfg['nav'] holds (label_key, label); resolve URLs from the raw site.json
    raw = json.loads((ROOT / 'content' / 'site.json').read_text()) if (ROOT / 'content' / 'site.json').exists() else {}
    items = []
    for key, label in cfg['nav']:
        url = raw.get(key + '_url')
        if url:
            items.append((label, url))
    if not items:
        items = [('veritythink.com', 'https://veritythink.com/')]
    return items

def chrome_foot(cfg):
    nav = ' &nbsp;·&nbsp; '.join('<a href="' + esc(u) + '">' + esc(l) + '</a>' for l, u in nav_items(cfg))
    return ('</div><footer class="sans"><span>&copy; Andrej Verity &middot; verity&bull;think &middot; Humanitarian ideas. Technology. Possibility.</span>'
            '<div class="footLinks"><a href="https://blog.veritythink.com/">Blog</a><a href="https://veritythink.com/papers/">Reading Room</a><a href="https://workshop.veritythink.com/">Workshop</a><a href="https://veritythink.com/about/">About</a><a href="https://veritythink.com/contact/">Contact</a><a href="https://www.linkedin.com/in/andrejverity/">LinkedIn</a></div></footer><script src="https://veritythink.com/nav.js" defer></script></body></html>')

def canonical(post):
    return BASE + '/post/' + post['date'] + '-' + post['slug'] + '/'

def render_article(post, prev_post, next_post, cfg):
    if post['kind'] == 'new-test':
        kicker = 'Pipeline test'
        note = ('Pipeline test: this is a labelled test post, not a real article. It stays out of the index, '
                'post navigation and RSS, and no email distribution is active.')
        edition_left = 'Pipeline test / No. ' + post['id']
    elif post['kind'] == 'new':
        kicker = 'Ideas & reflections'
        note = ''
        edition_left = 'New writing'
    else:
        kicker = ''
        note = ''
        edition_left = ''
    nav = ''
    if prev_post:
        nav += '<a href="' + canonical(prev_post) + '"><span class="dir">&larr; Newer</span>' + esc(prev_post['title']) + '</a>'
    else:
        nav += '<span></span>'
    if next_post:
        nav += '<a class="next" href="' + canonical(next_post) + '"><span class="dir">Older &rarr;</span>' + esc(next_post['title']) + '</a>'
    body = (chrome_top(cfg, edition_left, ('' if post['kind'] == 'archive' else post['display_date']))
            + '<main><article>' + ('<div class="kicker">' + kicker + '</div>' if kicker else '') + '<h1>' + esc(post['title']) + '</h1>'
            + '<div class="byline">Andrej Verity &nbsp; / &nbsp; <time datetime="' + post['date'] + '">' + esc(post['display_date']) + '</time></div>'
            + '<div class="body">' + post['html'] + '</div>'
            + ('<aside class="note">' + note + '</aside>' if note else '')
            + '<p class="backblog"><a href="' + BASE + '/">&larr; Back to the blog</a></p><nav class="postnav">' + nav + '</nav></article></main>'
            + chrome_foot(cfg))
    return page_head(post['title'] + ' | ' + cfg['site_title'], cfg, post=post) + body

def img_size(path):
    d = path.read_bytes()
    st = __import__('struct')
    if d[:8] == b'\x89PNG\r\n\x1a\n':
        return st.unpack('>II', d[16:24])
    if d[:6] in (b'GIF87a', b'GIF89a'):
        return st.unpack('<HH', d[6:10])
    if d[:2] == b'\xff\xd8':
        i = 2
        while i + 9 < len(d):
            if d[i] != 0xFF:
                i += 1
                continue
            m = d[i + 1]
            if m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7:
                i += 2
                continue
            n = st.unpack('>H', d[i + 2:i + 4])[0]
            if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
                h, w = st.unpack('>HH', d[i + 5:i + 9])
                return w, h
            i += 2 + n
    return None

def thumb(post):
    m = __import__('re').search(r'<img[^>]*src="images/([^"]+)"', post['html'])
    explicit = post.get('thumbnail')
    if not m and not explicit:
        return ''
    name = explicit or m.group(1)
    try:
        size = img_size(POSTS_ROOT / (post['date'] + '-' + post['slug']) / 'images' / name)
    except Exception:
        size = None
    if not size or (min(size) < 300 and not explicit):
        return ''
    return ('<a class="th' + (' cv' if (not explicit and size[0] < size[1] * 0.9) else '') + '" href="' + canonical(post) + '" tabindex="-1" aria-hidden="true"><img src="' + canonical(post)
            + 'images/' + esc(name) + '" alt="" loading="lazy"></a>')

def render_index(archive_posts, cfg):
    entries = ''
    for post in archive_posts:
        entries += ('<div class="entry"><div class="txt"><div class="when">' + esc(post['display_date']) + '</div>'
                    '<a href="' + canonical(post) + '"><h2>' + esc(post['title']) + '</h2></a>'
                    + ('<p class="teaser">' + esc(post['teaser']) + '</p>' if post.get('teaser') else '') + '</div>' + thumb(post) + '</div>\n')
    years = str(archive_posts[-1]['date'][:4]) + '–' + str(archive_posts[0]['date'][:4]) if archive_posts else ''
    body = (chrome_top(cfg)
            + '<main><div class="list"><div class="count">' + str(len(archive_posts)) + ' posts · ' + years + '</div>'
            + entries + '</div></main>' + chrome_foot(cfg))
    return page_head(cfg['site_title'], cfg, LIST_CSS) + body

def render_redirect(post):
    target = canonical(post)
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<link rel="canonical" href="' + SITE_URL + target + '">'
            '<meta http-equiv="refresh" content="0; url=' + esc(target) + '">'
            '<title>' + esc(post['title']) + '</title></head><body>'
            '<p>This post moved to <a href="' + esc(target) + '">' + esc(post['title']) + '</a>.</p>'
            '</body></html>')

def rfc2822(post):
    ts = post.get('timestamp_utc') or ''
    try:
        dt = datetime.fromisoformat(ts.replace('Z', '+00:00'))
    except ValueError:
        dt = datetime.fromisoformat(post['date'] + 'T00:00:00+00:00')
    return email.utils.format_datetime(dt)

def render_feed(archive_posts, cfg):
    base_abs = SITE_URL
    items = ''
    for post in archive_posts:
        content = post['html'].replace('src="images/', 'src="' + SITE_URL + canonical(post) + 'images/')
        content = content.replace(']]>', ']]&gt;')
        items += ('<item><title>' + esc(post['title']) + '</title>'
                  '<link>' + base_abs + canonical(post) + '</link>'
                  '<guid isPermaLink="true">' + esc(post['original_url'] or base_abs + canonical(post)) + '</guid>'
                  '<pubDate>' + rfc2822(post) + '</pubDate>'
                  '<content:encoded><![CDATA[' + content + ']]></content:encoded></item>\n')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/">'
            '<channel><title>' + esc(cfg['site_title']) + '</title>'
            '<link>' + SITE_URL + BASE + '/</link>'
            '<description>' + esc(cfg['tagline']) + '</description>'
            '<language>en</language>\n' + items + '</channel></rss>\n')

def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    cfg = load_config()
    posts = load_posts()
    archive = [p for _, p in posts if p['kind'] != 'new-test']
    test = [p for _, p in posts if p['kind'] == 'new-test']
    archive.sort(key=lambda p: (p['date'], p['id']), reverse=True)
    for i, post in enumerate(archive):
        prev_post = archive[i-1] if i > 0 else None
        next_post = archive[i+1] if i < len(archive)-1 else None
        article_dir = OUT / 'post' / (post['date'] + '-' + post['slug'])
        (article_dir / 'images').mkdir(parents=True)
        for name in post['images']:
            shutil.copyfile(POSTS_ROOT / (post['date'] + '-' + post['slug']) / 'images' / name, article_dir / 'images' / name)
        (article_dir / 'index.html').write_text(render_article(post, prev_post, next_post, cfg))
        for stub in ((OUT / 'post' / post['id'], OUT / 'post' / post['id'] / post['slug']) if post['kind'] == 'archive' else ()):
            stub.mkdir(parents=True, exist_ok=True)
            (stub / 'index.html').write_text(render_redirect(post))
    for post in test:
        article_dir = OUT / 'post' / post['id'] / post['slug']
        article_dir.mkdir(parents=True, exist_ok=True)
        (article_dir / 'index.html').write_text(render_article(post, None, None, cfg))
    (OUT / 'index.html').write_text(render_index(archive, cfg))
    if cfg['rss_enabled']:
        (OUT / 'feed.xml').write_text(render_feed([p for p in archive if p.get('rss_eligible', True)], cfg))
    shutil.copyfile(ROOT / 'social-card.jpg', OUT / 'social-card.jpg')
    (OUT / 'robots.txt').write_text('User-agent: *\nAllow: /\n')
    (OUT / 'favicon-96x96.png').write_bytes(__import__('base64').b64decode(FAVICON_B64))
    manifest = {'posts': [{'folder': p['date'] + '-' + p['slug'], 'post_id': p['id'], 'date': p['date'], 'kind': p['kind']} for p in archive + test],
                'archive_posts': sum(p['kind'] == 'archive' for p in archive), 'new_posts': sum(p['kind'] == 'new' for p in archive), 'rss_emitted': cfg['rss_enabled'],
                'image_sha256': {(p['date'] + '-' + p['slug']) + '/' + n: hashlib.sha256((POSTS_ROOT / (p['date'] + '-' + p['slug']) / 'images' / n).read_bytes()).hexdigest()
                                 for p in archive + test for n in p['images']}}
    (OUT / 'build-manifest.json').write_text(json.dumps(manifest, indent=2))
    print('PASS: ' + str(len(archive)) + ' archive post(s) + ' + str(len(test)) + ' test post(s) built; redirect stubs and feed written; no deployment here.')

if __name__ == '__main__':
    build()
