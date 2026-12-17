"""Generate the static handbook library; no manuscript content is mirrored."""

from __future__ import annotations

import argparse
from importlib.resources import files as resource_files
from html import escape
from pathlib import Path
import shutil
import tempfile
from urllib.parse import urlsplit

from coreforge.site import Link, hidden_site_paths, llms_txt

from . import design, stars
from .portal_catalog import read_catalog

CATEGORIES = {"architecture", "authoring", "cloud", "data", "engineering",
              "governance", "publishing", "security"}

HUB_URL = "https://github.com/cesarcastrocuba/handbooks-hub"
TEMPLATE_URL = "https://github.com/cesarcastrocuba/handbooks-template"
FORGE_URL = "https://github.com/cesarcastrocuba/handbookforge"
FORGE_SITE_URL = "https://cesarcastrocuba.github.io/handbookforge/"
GUIDE_URL = f"{FORGE_URL}/blob/main/docs/author-guide.md"
LISTING_URL = f"{HUB_URL}/issues/new?template=request-listing.yml"
WITHDRAWAL_URL = f"{HUB_URL}/issues/new?template=request-withdrawal.yml"

# Label of each downloadable edition, in the order the buttons are shown.
FORMATS = {"pdf": "PDF", "html": "HTML", "docx": "DOCX", "epub": "EPUB", "markdown": "Markdown", "source": "Source"}


def authors_text(authors: list[str]) -> str:
    """Join author names for display: one name, "A and B", or "A, B and C"."""

    if len(authors) == 1:
        return authors[0]
    if len(authors) == 2:
        return f"{authors[0]} and {authors[1]}"
    return ", ".join(authors[:-1]) + " and " + authors[-1]

STYLE_LAYOUT = """
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;line-height:1.6}a{color:var(--accent);text-underline-offset:4px}a:hover{text-decoration-thickness:2px}
h1,h2,h3{font-family:var(--font-display);font-weight:700;letter-spacing:-.01em;text-wrap:balance}
button,select,input{font:inherit}button,a,select,input{touch-action:manipulation}:focus-visible{outline:3px solid var(--accent);outline-offset:3px;border-radius:4px}
.skip{position:absolute;left:1rem;top:-5rem;background:var(--surface);padding:1rem;z-index:3}.skip:focus{top:1rem}
.wrap{max-width:1300px;margin:auto;padding:0 1.25rem}
nav{display:flex;justify-content:space-between;align-items:center;min-height:60px;gap:1rem;flex-wrap:wrap;padding-top:.5rem;padding-bottom:.5rem}
.brand{font-family:var(--font-display);font-weight:700;font-size:1.12rem;color:var(--ink);text-decoration:none}.brand span{color:var(--accent)}
.menu{display:flex;gap:1rem;flex-wrap:wrap;font-size:.82rem}.menu a{color:var(--ink);text-decoration:none;padding:.6rem 0}.menu a:hover{color:var(--accent);text-decoration:underline}
header{border-top:1px solid var(--line);border-bottom:1px solid var(--line);background:linear-gradient(160deg,var(--soft),var(--paper) 70%);padding:3rem 0 2.6rem}
.eyebrow{font-size:.75rem;text-transform:uppercase;letter-spacing:.14em;font-weight:700;color:var(--accent);margin:0}
h1{font-size:clamp(2.05rem,5vw,3.15rem);line-height:1.08;max-width:100%;margin:.65rem 0 .9rem}
.intro{max-width:100%;font-size:.98rem;color:var(--muted);margin:0}
.cta{display:flex;gap:.65rem;flex-wrap:wrap;margin:1.3rem 0 0}
.btn{display:inline-flex;align-items:center;min-height:40px;padding:.45rem .9rem;border-radius:7px;border:1px solid var(--accent);font-size:.84rem;font-weight:650;text-decoration:none}
.btn.primary{background:var(--accent-solid);color:var(--on-solid)}.btn:hover{text-decoration:underline}
.statusline{font-size:.8rem;color:var(--muted);margin:1.3rem 0 0}
main section{padding:2.6rem 0;border-bottom:1px solid var(--line)}main section:last-child{border-bottom:0}
h2{font-size:clamp(1.45rem,3.2vw,1.9rem);margin:0 0 .4rem}.lede{color:var(--muted);max-width:700px;margin:0 0 1.15rem;font-size:.94rem}
.toolbar{display:flex;justify-content:space-between;align-items:center;gap:1rem;flex-wrap:wrap;margin:1.1rem 0 .4rem}
.filters{display:flex;gap:.5rem;flex-wrap:wrap}
button,select,input[type=search]{border:1px solid var(--line);background:var(--surface);color:var(--ink);border-radius:999px;min-height:44px;padding:.5rem .95rem}
button{cursor:pointer}button[aria-pressed=true]{background:var(--accent-solid);color:var(--on-solid);border-color:var(--accent-solid)}
.tools{display:flex;gap:.8rem;align-items:center;flex-wrap:wrap;font-size:.9rem}.tools label{display:flex;gap:.5rem;align-items:center}
.results{color:var(--muted);font-size:.9rem;margin:.8rem 0 1.2rem}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,33rem),1fr));gap:1.15rem}
.book{display:grid;grid-template-columns:8rem 1fr;gap:1.1rem;background:var(--surface);border:1px solid var(--line);border-bottom:4px solid var(--shelf);border-radius:10px;padding:1.05rem}
.cover-link{display:block;align-self:start;color:inherit;text-decoration:none}.star{display:inline-flex;align-items:center;gap:.3rem;min-height:44px}.star .icon{width:14px;height:14px}.star-count{font-variant-numeric:tabular-nums;font-size:.7rem;padding:0 .35rem;border:1px solid var(--line);border-radius:4px}.cover{--tone:var(--accent-solid);aspect-ratio:3/4;align-self:start;display:flex;flex-direction:column;justify-content:space-between;padding:.7rem .65rem .65rem .95rem;border-radius:3px 7px 7px 3px;color:var(--on-solid);
background:linear-gradient(90deg,#0004 0 .45rem,#fff2 .45rem .55rem,#0000 .55rem),linear-gradient(155deg,#fff2,#0000 55%),var(--tone);box-shadow:3px 4px 10px #0003}
.cover-kicker{font-size:.56rem;text-transform:uppercase;letter-spacing:.14em;opacity:.85}
.cover-title{font-family:var(--font-display);font-weight:700;font-size:.82rem;line-height:1.25;overflow-wrap:anywhere}
.cover-foot{font-variant-numeric:tabular-nums;font-size:.6rem;opacity:.85}.cover-author{font-size:.58rem;line-height:1.25;opacity:.9}
.details{display:flex;flex-direction:column;min-width:0}.book h3{font-size:1.08rem;line-height:1.3;margin:.4rem 0}
.summary{color:var(--muted);margin:0;flex-grow:1;font-size:.9rem}.tags{display:flex;gap:.4rem;flex-wrap:wrap}
.tag{font-size:.66rem;background:var(--paper);color:var(--ink);padding:.16rem .48rem;border:1px solid var(--line);border-radius:4px}
.version{font-variant-numeric:tabular-nums;font-size:.72rem;color:var(--muted);margin-top:.65rem}.authors{color:var(--muted);font-size:.82rem;margin:.2rem 0 0}
.links{display:flex;gap:.75rem;flex-wrap:wrap;align-items:center;margin-top:.65rem;font-size:.76rem;white-space:nowrap}.read{font-weight:700}
.formats{display:flex;gap:.35rem;flex-wrap:wrap;margin-top:.7rem}
.fmt{display:inline-flex;align-items:center;min-height:30px;padding:.18rem .55rem;border:1px solid var(--line);border-radius:5px;background:var(--paper);font-size:.74rem;font-weight:650;text-decoration:none}
.fmt:hover{border-color:var(--accent);text-decoration:underline}
.assets{font-size:.72rem;display:flex;gap:.8rem;flex-wrap:wrap;margin-top:.6rem}
.archived{color:var(--warn);font-weight:650;font-size:.8rem;margin-top:.4rem}
.empty{background:var(--surface);border:1px dashed var(--shelf);border-radius:16px;padding:3.5rem 2rem;text-align:center}.empty h3{font-size:1.5rem;margin:0 0 1rem}.empty p{max-width:550px;margin:auto;color:var(--muted)}
.planned{margin:1.8rem 0 0;color:var(--muted);font-size:.9rem}
.flow{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(11.5rem,1fr));gap:1rem;counter-reset:step}
.flow li{counter-increment:step;background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:1.1rem 1.1rem 1.2rem}
.flow li::before{content:counter(step);display:grid;place-items:center;width:2rem;height:2rem;border-radius:50%;background:var(--accent-solid);color:var(--on-solid);font-weight:700;font-size:.9rem;margin-bottom:.7rem}
.flow strong{display:block;font-size:1.02rem;margin-bottom:.25rem}.flow span{color:var(--muted);font-size:.92rem;display:block}
.parts{display:grid;grid-template-columns:repeat(auto-fit,minmax(14rem,1fr));gap:1rem;margin:0 0 1.5rem;padding:0;list-style:none}
.parts li{border-left:4px solid var(--accent);background:var(--surface);padding:.9rem 1rem;border-radius:0 10px 10px 0}.parts strong{display:block}.parts span{color:var(--muted);font-size:.92rem}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,22rem),1fr));gap:2rem}
.two h3{font-size:1.2rem;margin:0 0 .6rem}.steps{margin:0;padding-left:1.3rem}.steps li{margin:.45rem 0}.steps li::marker{color:var(--accent);font-weight:700}
.note{background:var(--soft);border-radius:10px;padding:1rem 1.2rem;margin:1.5rem 0 0;font-size:.95rem}
details{border-bottom:1px solid var(--line);padding:.3rem 0}summary{cursor:pointer;font-weight:650;padding:.8rem 0;min-height:44px}details p{margin:0 0 1rem;color:var(--muted);max-width:760px}
footer{border-top:1px solid var(--line);padding:2rem 0;color:var(--muted);font-size:.85rem}
[hidden]{display:none!important}
@media(max-width:600px){header{padding:2.5rem 0}.wrap{padding:0 1rem}.book{grid-template-columns:6.5rem 1fr;gap:1rem;padding:1rem}.cover{padding:.6rem .5rem .5rem .9rem}.cover-title{font-size:.8rem}.tools{width:100%}.tools input{flex:1;min-width:0}.empty{padding:2rem 1rem}main section{padding:2.5rem 0}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
"""

SCRIPT = resource_files("handbookforge").joinpath("render_data/portal/filter.js").read_text()

GUIDE = f"""
<section id="how-it-works" aria-labelledby="how-title"><h2 id="how-title">How the platform works</h2>
<p class="lede">Every handbook lives in its own repository and is built by the same pinned toolkit. The hub lists a book only after its release has been verified and approved.</p>
<ul class="parts">
<li><strong>Book repository</strong><span>Owns the manuscript, its reviews and its releases. Nothing is copied into the hub.</span></li>
<li><strong>Toolkit</strong><span>One versioned tool validates the manuscript and builds every edition the same way for every book.</span></li>
<li><strong>Release</strong><span>Built once from an approved commit: HTML, PDF, DOCX, Markdown and sources, with a manifest and checksums.</span></li>
<li><strong>Catalog and portal</strong><span>The catalog records approved releases. This page is generated from it and links to the exact published files.</span></li>
</ul>
<ol class="flow" aria-label="From manuscript to library">
<li><strong>Write</strong><span>Authors write chapters in Quarto Markdown in the book repository.</span></li>
<li><strong>Check</strong><span>Automatic checks validate structure, references and the editorial profile.</span></li>
<li><strong>Release</strong><span>The book publishes a verified release and its reading site.</span></li>
<li><strong>Review</strong><span>A reviewer who did not write the change verifies the published bytes.</span></li>
<li><strong>List</strong><span>The hub owner approves the catalog change and this library updates itself.</span></li>
</ol></section>
<section id="create" aria-labelledby="create-title"><h2 id="create-title">Create your handbook in 5 steps</h2>
<p class="lede">You need a GitHub account and a topic you know well. The template brings the structure, the checks and the release workflow.</p>
<ol class="flow">
<li><strong>Use the template</strong><span>Open the template repository and choose <em>Use this template</em> to create your own book repository.</span></li>
<li><strong>Initialize</strong><span>Run the <em>Initialize book</em> workflow with your title, identifier, author and license. It prepares a branch for you to review and merge.</span></li>
<li><strong>Write</strong><span>Add chapters under <code>manuscript/</code>. Every push runs the checks and tells you what to fix.</span></li>
<li><strong>Release</strong><span>Run the release workflow on an approved commit. It builds, verifies and publishes every edition and the reading site.</span></li>
<li><strong>Request listing</strong><span>Open a listing request in the hub. After review and owner approval your book appears here.</span></li>
</ol>
<p class="cta"><a class="btn primary" href="{TEMPLATE_URL}">Open the handbook template</a><a class="btn" href="{GUIDE_URL}">Read the author guide</a></p></section>
<section id="publishing" aria-labelledby="publishing-title"><h2 id="publishing-title">How a book is published and withdrawn</h2>
<p class="lede">Nothing reaches this library without a person approving it, and anything listed can be withdrawn through the same reviewed path.</p>
<div class="two"><div><h3>Publishing</h3><ol class="steps">
<li>The author releases a version from an approved commit of the book.</li>
<li>The author opens a <a href="{LISTING_URL}">listing request</a> with the repository and the release tag.</li>
<li>A catalog change is prepared and the published files are verified against the manifest and checksums.</li>
<li>A reviewer who did not prepare the change checks it.</li>
<li>The hub owner merges the change. The library is rebuilt and deployed automatically.</li>
</ol></div><div><h3>Withdrawal</h3><ol class="steps">
<li>Anyone can open a <a href="{WITHDRAWAL_URL}">withdrawal request</a> stating the book and the reason.</li>
<li>If the release is defective or infringing, the catalog entry is removed first so readers stop being sent to it.</li>
<li>If a corrected release exists, the catalog moves to it before the old one is removed.</li>
<li>The hub owner approves the change, and the release files are deleted while the version tag is kept as a record.</li>
</ol></div></div>
<p class="note"><strong>Why the owner gate?</strong> Checksums prove that the files are the ones that were built. They do not prove that the content was reviewed. That decision stays with a person and is recorded.</p></section>
<section id="contribute" aria-labelledby="contribute-title"><h2 id="contribute-title">Contribute to an existing book</h2>
<p class="lede">Each handbook accepts corrections and proposals in its own repository.</p>
<ol class="steps">
<li>Open the reading site of the book and follow its link to the source repository.</li>
<li>Open an issue for an error or a proposal, or send a pull request with the change.</li>
<li>The book's checks run on your pull request, and a maintainer reviews it.</li>
<li>Accepted changes appear in the next release of the book and then in this library.</li>
</ol>
<p class="note">To improve the toolkit, the template or this portal, contribute to the <a href="{HUB_URL}">hub repository</a>.</p></section>
<section id="faq" aria-labelledby="faq-title"><h2 id="faq-title">Questions and answers</h2>
<details><summary>Which formats does a handbook have?</summary><p>A reading site, and downloadable PDF, DOCX, HTML and Markdown editions with the sources. Older releases may offer fewer formats; each card shows what its release provides.</p></details>
<details><summary>Can an AI tool read a handbook?</summary><p>Yes. Releases built with the current toolkit include one Markdown file with the whole book in reading order. The file <a href="llms.txt">llms.txt</a> on this site lists every handbook and its Markdown edition.</p></details>
<details><summary>What does "verified release" mean?</summary><p>Before a book is listed, its published files are downloaded and compared with the manifest and checksums of the release, and the reading site is compared with the released HTML.</p></details>
<details><summary>Who decides what is listed?</summary><p>The hub owner approves every catalog change after a review by someone who did not prepare it. Authors keep full control of their own repository.</p></details>
<details><summary>Under which license are the books published?</summary><p>Content defaults to CC BY-SA 4.0 and code to MIT. Each book states its own license and third-party notices.</p></details>
<details><summary>Does the hub host my manuscript?</summary><p>No. Your repository holds the manuscript and the releases. The hub stores only the catalog entry that points to your approved release.</p></details>
<details><summary>What does it cost?</summary><p>Nothing. The platform uses public repositories, their release pages and static sites.</p></details>
</section>"""


def _repository_url(release_url: str) -> str | None:
    """Return the GitHub repository of a release URL, or None when it is not GitHub."""

    parts = urlsplit(release_url)
    segments = [segment for segment in parts.path.split("/") if segment]
    if parts.scheme != "https" or parts.hostname != "github.com":
        return None
    if len(segments) < 4 or segments[2] != "releases":
        return None
    return f"https://github.com/{segments[0]}/{segments[1]}"


def _card(book: dict) -> str:
    release = book["latest_release"]
    tags = "".join(f'<span class="tag">{escape(category.title())}</span>' for category in book["categories"])
    archived = '<span class="archived">Archived handbook</span>' if book["status"] == "archived" else ''
    title = escape(book["title"])
    author_names = list(book.get("authors", []))
    byline = escape(authors_text(author_names)) if author_names else ""
    cover_author = f'<span class="cover-author">{byline}</span>' if byline else ""
    authors_line = f'<p class="authors">By {byline}</p>' if byline else ""
    authors_data = escape(" | ".join(author_names), quote=True)
    assets = release.get("assets", {})
    formats = "".join(
        f'<a class="fmt" href="{escape(assets[role], quote=True)}" aria-label="Download {escape(book["title"], quote=True)} as {label}">{label}</a>'
        for role, label in FORMATS.items() if role in assets
    )
    if release.get("browse_url"):
        formats = (f'<a class="fmt fmt-browse" href="{escape(release["browse_url"], quote=True)}" '
                   f'aria-label="Browse the first pages of {escape(book["title"], quote=True)}">Browse</a>') + formats
    extras = release.get("extras")
    extras_checksums = ""
    if extras:
        formats += (
            f'<a class="fmt" href="{escape(extras["archive"], quote=True)}" '
            f'aria-label="Download {escape(book["title"], quote=True)} extras">Extras</a>'
        )
        extras_checksums = (
            f'<a href="{escape(extras["checksums_url"], quote=True)}">Extras checksums</a>'
        )
    if formats:
        formats = f'<div class="formats">{formats}</div>'
    repository = _repository_url(release["url"])
    source = (
        f'<a href="{escape(repository, quote=True)}">Source and issues</a>'
        if repository
        else ''
    )
    if book.get('github_edition'):
        source = f'<a href="{escape(book["github_edition"], quote=True)}">Read on GitHub</a>' + source
    owner_name = stars.github_repository(repository)
    star = (stars.star_link(repository, owner_name, stars.star_count(owner_name))
            if repository and owner_name else '')
    return f'''<article class="book" data-title="{escape(book['title'], quote=True)}" data-date="{release['published_at']}" data-categories="{' '.join(book['categories'])}" data-authors="{authors_data}">
<a class="cover-link" href="{escape(book['reading_url'], quote=True)}" tabindex="-1" aria-hidden="true"><div class="cover" data-tone="{book['categories'][0]}"><span class="cover-kicker">{escape(book['categories'][0])}</span><span class="cover-title">{title}</span>{cover_author}<span class="cover-foot">Handbooks Hub · v{release['version']}</span></div></a>
<div class="details"><div class="tags">{tags}</div>{archived}<h3>{title}</h3>{authors_line}<p class="summary">{escape(book['summary'])}</p>
<div class="version">v{release['version']} · <time datetime="{release['published_at']}">{release['published_at']}</time></div>
<div class="links"><a class="read" href="{escape(book['reading_url'], quote=True)}">Read handbook →</a>{source}<a href="{escape(release['url'], quote=True)}">Release downloads</a>{star}</div>{formats}
<div class="assets"><a href="{escape(release['manifest_url'], quote=True)}">Manifest</a><a href="{escape(release['checksums_url'], quote=True)}">Checksums</a>{extras_checksums}</div></div></article>'''


def llms_text(books: list[dict], context: set[str] | frozenset[str] = frozenset()) -> str:
    """Return the ``llms.txt`` index: one link per handbook, to its Markdown edition when it has one.

    ``context`` names the slugs whose book card and chapter summaries the site publishes under
    ``context/<slug>/`` (``handbookforge context library``, HF-DEC-006). The file format comes
    from CoreForge (``coreforge.site.llms_txt``, ``CF-DEC-005``).
    """

    handbooks = []
    for book in books:
        release = book["latest_release"]
        markdown = release.get("assets", {}).get("markdown")
        edition = "Markdown edition" if markdown else "reading site"
        handbooks.append(Link(book["title"], markdown or book["reading_url"],
                              f"{book['summary']} Version {release['version']}, {edition}."))
    summaries = []
    for book in books:
        if book["slug"] in context:
            base = f"context/{book['slug']}/"
            summaries.append(Link(f"{book['title']}: book card", f"{base}book-card.md",
                                  "one page: scope, audience, chapters and terms."))
            summaries.append(Link(f"{book['title']}: chapter summaries", f"{base}chapter-summaries.md",
                                  "introduction, when to use, key takeaway, sections with anchors and terms per chapter."))
    sections = [("Handbooks", handbooks)]
    if summaries:  # ``empty`` below is for the handbook list only
        sections.append(("Context", summaries))
    sections.append(("Optional", [Link("Author guide", GUIDE_URL, "how to create and publish a handbook.")]))
    return llms_txt(
        "Handbook Hub",
        "Independent technical handbooks published as verified releases. Each entry links to the whole "
        "book as one Markdown file when its release provides one, and otherwise to its reading site.",
        sections,
        empty="No handbook is listed yet.",
    )


def _require_publishable(site: Path) -> None:
    """A static host does not publish hidden paths; a page that needs one loads without styles."""
    hidden = hidden_site_paths(path.relative_to(site).as_posix() for path in site.rglob("*"))
    if hidden:
        raise ValueError("portal has paths that static hosts do not publish: " + ", ".join(hidden[:5]))


def build_portal(catalog: Path, output: Path, *, engine: str = "legacy", site: str = "library",
                 registry: Path | None = None) -> Path:
    """Build a fresh static directory from a validated catalog; never fetch drafts.

    This offline build checks structure. Release bytes and URLs must independently
    verify before the catalog update is accepted and this directory is deployed. *site* chooses
    the Quarto site: the ``library`` portal or the ``forge`` site of HandbookForge. *registry*, the
    library's book registry, adds each book's companion case sites to its card (HF-DEC-007).
    """
    if site != "library" and engine != "quarto":
        raise ValueError("only the quarto engine builds the HandbookForge site")
    if engine == "quarto":
        from .portal_quarto import build_quarto_portal
        index = build_quarto_portal(catalog, output, site=site, registry=registry)
        _require_publishable(index.parent)
        return index
    if engine != "legacy":
        raise ValueError(f"unknown portal engine: {engine}")
    books = read_catalog(catalog)
    stars.prefetch_counts(stars.github_repository(_repository_url(book["latest_release"]["url"]))
                          for book in books)
    categories = sorted({category for book in books for category in book["categories"]})
    unknown = set(categories) - CATEGORIES
    if unknown:
        raise ValueError("unknown catalog categories: " + ", ".join(sorted(unknown)))
    published = sum(book["status"] == "published" for book in books)
    archived = len(books) - published
    if books:
        buttons = '<button type="button" data-filter="all" aria-controls="book-grid" aria-pressed="true">All topics</button>'
        buttons += "".join(f'<button type="button" data-filter="{category}" aria-controls="book-grid" aria-pressed="false">{category.title()}</button>' for category in categories)
        author_names = sorted({name for book in books for name in book.get("authors", [])}, key=lambda value: (value.casefold(), value))
        author_options = "".join(f'<option value="{escape(name, quote=True)}">{escape(name)}</option>' for name in author_names)
        content = f'''<div class="toolbar"><div class="filters" role="group" aria-label="Filter by topic">{buttons}</div>
<div class="tools"><label for="author">Author <select id="author" aria-controls="book-grid"><option value="all">All authors</option>{author_options}</select></label>
<label for="search">Search <input type="search" id="search" autocomplete="off" aria-controls="book-grid"></label>
<label for="sort">Sort by <select id="sort"><option value="az">Title A–Z</option><option value="za">Title Z–A</option><option value="latest">Latest release</option></select></label></div></div>
<p class="results" id="results" aria-live="polite">Showing {len(books)} of {len(books)} {'handbook' if len(books) == 1 else 'handbooks'}</p><div class="grid" id="book-grid">{''.join(_card(book) for book in books)}</div>'''
    else:
        content = '''<div class="empty"><h3>The first handbook is being prepared.</h3><p>Handbooks appear here after an approved release and artifact verification. Each book will have its own reading site, source repository and downloadable editions.</p></div>'''
    planned = sorted(CATEGORIES - set(categories))
    if planned:
        content += '<p class="planned"><strong>Planned topics:</strong> ' + " · ".join(category.title() for category in planned) + '. Topics become filters when a released handbook is available.</p>'
    page = f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="description" content="A library of independent technical handbooks, maintained in public and published as verified releases."><title>Handbook Hub — An open library of technical handbooks</title><style>{design.portal_theme_css()}{STYLE_LAYOUT}</style></head>
<body><a class="skip" href="#library">Skip to handbooks</a><nav class="wrap" aria-label="Main navigation"><a class="brand" href="./">Handbook<span>Hub</span></a>
<div class="menu"><a href="#library">Library</a><a href="#how-it-works">How it works</a><a href="#create">Create a handbook</a><a href="#publishing">Publishing</a><a href="#faq">FAQ</a><a href="{HUB_URL}">GitHub</a></div></nav>
<header><div class="wrap"><p class="eyebrow">Independent books · Shared standards</p><h1>Knowledge worth keeping.<br>Handbooks worth sharing.</h1><p class="intro">An open library of practical technical handbooks. Read online, download an edition, or write the next one.</p>
<p class="cta"><a class="btn primary" href="#library">Browse the library</a><a class="btn" href="#create">Create your handbook</a></p><p class="statusline">{published} published · {archived} archived · Verified release downloads</p></div></header>
<main class="wrap"><section id="library" aria-labelledby="library-title"><h2 id="library-title">Explore the library</h2>{content}</section>{GUIDE}</main>
<footer><div class="wrap">Handbooks Hub — an independent publisher of open handbooks.<br>Each handbook owns its source, review process and releases. This catalog links to approved editions; it does not mirror manuscript content.<br>Content: CC BY-SA 4.0 · Platform code: MIT · Fonts: <a href="fonts/inter/OFL.txt">Inter OFL</a>, <a href="fonts/jetbrains-mono/OFL.txt">JetBrains Mono OFL</a> · <a href="{HUB_URL}">Source and contribution guide</a> · <a href="llms.txt">llms.txt</a></div></footer><script>{SCRIPT}</script></body></html>'''
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    staged = Path(tempfile.mkdtemp(prefix=".portal-", dir=output.parent))
    try:
        (staged / "index.html").write_text(page, encoding="utf-8")
        (staged / "llms.txt").write_text(llms_text(books), encoding="utf-8")
        for relative, data in design.font_assets().items():
            target = staged / "fonts" / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        for relative, data in design.font_licenses().items():
            target = staged / "fonts" / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        staged.rename(output)
    finally:
        if staged.exists():
            shutil.rmtree(staged)
    return output / "index.html"


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the static approved-release handbook library")
    parser.add_argument("catalog", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--engine", choices=("legacy", "quarto"), default="legacy")
    parser.add_argument("--site", choices=("library", "forge"), default="library",
                        help="library: the Handbook Hub portal; forge: the HandbookForge site (quarto engine)")
    parser.add_argument("--registry", type=Path, default=None,
                        help="the book registry (catalog/xref-books.yaml): cards link companion case sites")
    args = parser.parse_args()
    try:
        print(build_portal(args.catalog, args.output, engine=args.engine, site=args.site,
                           registry=args.registry))
    except (OSError, ValueError) as error:
        parser.exit(1, f"portal build failed: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
