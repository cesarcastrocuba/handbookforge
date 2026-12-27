"""Video and audio buttons on a book's web pages, read from MediaForge's ``media.lock.json`` (HF-DEC-021).

MediaForge publishes each narrated video, its poster, captions and MP3 as assets of the book's GitHub
release and writes ``media.lock.json`` (schema ``mediaforge.media-lock/1``, MediaForge ``MF-DEC-012``)
at the book's root. The build reads that index: a chapter or appendix with an entry gets a *Watch*
and a *Listen* button under its metadata line, and the web home gets the overview's video in the hero
with a *Listen* button and the podcast links. A page without an entry is left as it was, and a book
without ``media.lock.json`` builds exactly as before.

The video and the MP3 play from the release with the browser's own player; nothing from a video
platform is embedded. Captions must come from the same site as the page (a ``<track>`` from another
origin needs CORS, which release downloads do not send), so the ``captions.vtt`` that MediaForge keeps
next to each script (``video/<folder>/captions.vtt``, ``MF-DEC-006``) is copied into the site.
"""
from __future__ import annotations

import json
import os
import re
import shutil
from html import escape
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

FILE = "media.lock.json"
SCHEMA = "mediaforge.media-lock/1"
CAPTIONS_DIR = "media"
LINKS = ("feed", "spotify", "apple", "youtube")

LABELS = {
    "en": {
        "watch": "Watch", "listen": "Listen", "close": "Close", "video": "Chapter video",
        "in": "{what} in {time}", "chapter": "This chapter", "overview": "The book in brief",
        "mp4": "Download MP4", "vtt": "Subtitles (VTT)", "mp3": "MP3", "youtube_video": "Watch on YouTube",
        "ai": "The narration uses an AI-generated voice.", "player": "Audio player",
        "speed": "Playback speed", "podcast": "Every chapter as a podcast:", "captions": "English",
        "links": {"feed": "RSS", "spotify": "Spotify", "apple": "Apple Podcasts", "youtube": "YouTube playlist"},
    },
    "es": {
        "watch": "Ver", "listen": "Escuchar", "close": "Cerrar", "video": "Vídeo del capítulo",
        "in": "{what} en {time}", "chapter": "Este capítulo", "overview": "El libro en breve",
        "mp4": "Descargar MP4", "vtt": "Subtítulos (VTT)", "mp3": "MP3", "youtube_video": "Ver en YouTube",
        "ai": "La narración usa una voz generada con IA.", "player": "Reproductor de audio",
        "speed": "Velocidad", "podcast": "Cada capítulo como pódcast:", "captions": "Español",
        "links": {"feed": "RSS", "spotify": "Spotify", "apple": "Apple Podcasts", "youtube": "Lista de YouTube"},
    },
}

PLAY = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path class="hbm-fill" d="M8 5v14l11-7z"/></svg>'
HEADPHONES = ('<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M4 15v-3a8 8 0 0 1 16 0v3"/>'
              '<rect x="3" y="14" width="5" height="7" rx="2"/><rect x="16" y="14" width="5" height="7" rx="2"/></svg>')

# Only DesignForge tokens, so the light and dark themes of every book apply without extra rules.
CSS = """
.handbook-media{display:flex;flex-wrap:wrap;gap:10px;margin:0.4rem 0 0.2rem}
.hbm-btn{display:inline-flex;align-items:center;gap:7px;min-height:38px;padding:7px 14px 7px 11px;border:1px solid var(--accent);border-radius:999px;background:var(--surface);color:var(--accent);font:600 0.92rem/1 var(--font-sans);white-space:nowrap;cursor:pointer;text-decoration:none}
.hbm-btn svg{width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.hbm-btn svg .hbm-fill{fill:currentColor;stroke:none}
.hbm-btn .hbm-time{font-weight:400;opacity:0.85;font-variant-numeric:tabular-nums}
.hbm-btn--solid{background:var(--accent-solid);border-color:var(--accent-solid);color:var(--on-solid)}
.hbm-btn:focus-visible{outline:3px solid rgba(var(--accent-rgb),0.45);outline-offset:2px}
.hbm-btn[aria-expanded="true"]{box-shadow:0 0 0 3px rgba(var(--accent-rgb),0.18)}
.hbm-panel{margin:0.6rem 0 1.2rem;border:1px solid var(--border);border-radius:var(--card-radius);background:var(--surface);overflow:hidden}
.hbm-panel[hidden]{display:none}
.hbm-panel video,.handbook-media-hero-video video{display:block;width:100%;aspect-ratio:16/9;background:black}
.hbm-foot{display:flex;flex-wrap:wrap;align-items:center;gap:6px 18px;padding:10px 16px;color:var(--muted);font-size:0.9rem}
.hbm-foot b{color:var(--text);font-weight:600}
.hbm-foot a{color:var(--accent);text-decoration:none}
.hbm-foot a:hover{text-decoration:underline}
.hbm-note{font-size:0.82rem}
.hbm-x{margin-left:auto;min-width:32px;min-height:32px;border:0;background:none;color:var(--muted);font-size:1.3rem;line-height:1;cursor:pointer}
.hbm-audio{position:fixed;left:50%;bottom:18px;z-index:2000;transform:translateX(-50%);width:min(760px,calc(100vw - 24px));display:flex;align-items:center;gap:12px;padding:10px 12px 10px 16px;border:1px solid var(--border);border-radius:14px;background:var(--surface);color:var(--text);box-shadow:0 10px 30px rgba(0,0,0,0.18);font-size:0.9rem}
.hbm-audio[hidden]{display:none}
.hbm-audio-title{flex:0 1 auto;max-width:34%;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.hbm-audio audio{flex:1;min-width:0;height:40px}
.hbm-speed{min-width:44px;min-height:32px;padding:3px 9px;border:1px solid var(--border);border-radius:999px;background:none;color:var(--text);font:600 0.82rem var(--font-sans);cursor:pointer;font-variant-numeric:tabular-nums}
.hbm-audio a{color:var(--accent);text-decoration:none;font-size:0.85rem;white-space:nowrap}
.site-hero-in.handbook-media-hero{display:grid;grid-template-columns:minmax(0,1fr) minmax(280px,440px);gap:48px;align-items:center}
.handbook-media-hero-video{margin:0;border:1px solid rgba(255,255,255,0.15);border-radius:12px;overflow:hidden;background:black;box-shadow:0 14px 40px rgba(0,0,0,0.35)}
.handbook-media-hero-video figcaption{display:flex;font-style:normal;justify-content:space-between;gap:10px;padding:10px 14px;background:rgba(0,0,0,0.25);color:#fff;font-size:0.9rem}
.handbook-media-hero-video figcaption b{font-weight:600}
.handbook-media-listen{display:flex;flex-wrap:wrap;align-items:center;gap:8px 16px;margin-top:14px;color:rgba(255,255,255,0.85);font-size:0.9rem}
.handbook-media-listen a{color:#fff;text-decoration:underline;text-underline-offset:3px}
.handbook-media-listen .hbm-btn{background:transparent;border-color:rgba(255,255,255,0.7);color:#fff}
@media (max-width:900px){.site-hero-in.handbook-media-hero{grid-template-columns:1fr;gap:26px}}
@media (max-width:600px){.hbm-audio{bottom:10px;gap:8px;padding:8px 10px}.hbm-audio-title,.hbm-audio a{display:none}}
@media print{.handbook-media,.hbm-panel,.hbm-audio{display:none}}
"""

# Plain script, no library: open and close the video panel, open the audio bar, one player at a time.
SCRIPT = """
(function(){
  var bar=document.getElementById('hbm-audio');
  function audio(){return bar?bar.querySelector('audio'):null}
  function stopVideos(){document.querySelectorAll('video').forEach(function(v){v.pause()})}
  document.addEventListener('click',function(e){
    var b=e.target.closest('[data-hbm]');if(!b)return;
    var kind=b.getAttribute('data-hbm');
    if(kind==='video'){var p=document.getElementById(b.getAttribute('aria-controls'));if(!p)return;
      var open=p.hidden;p.hidden=!open;b.setAttribute('aria-expanded',String(open));
      var v=p.querySelector('video');if(open&&v){if(audio())audio().pause();v.play().catch(function(){})}else if(v){v.pause()}}
    else if(kind==='close'){var q=b.closest('.hbm-panel');q.hidden=true;var v2=q.querySelector('video');if(v2)v2.pause();
      var t=document.querySelector('[aria-controls="'+q.id+'"]');if(t){t.setAttribute('aria-expanded','false');t.focus()}}
    else if(kind==='listen'&&bar){bar.hidden=false;stopVideos();audio().play().catch(function(){})}
    else if(kind==='speed'){var a=audio(),s=[1,1.25,1.5,2,0.75],i=(s.indexOf(a.playbackRate)+1)%s.length;
      a.playbackRate=s[i];b.textContent=String(s[i]).replace('0.','.')+'\\u00d7'}
    else if(kind==='stop'&&bar){audio().pause();bar.hidden=true}
  });
  document.addEventListener('play',function(e){if(e.target.tagName==='VIDEO'&&audio())audio().pause()},true);
})();
"""


def labels(language: str) -> dict[str, Any]:
    return LABELS["es"] if str(language or "").lower().startswith("es") else LABELS["en"]


def _https(value: Any) -> str:
    """A release or link address, or ``""`` when it is not a plain HTTPS URL."""
    if not isinstance(value, str) or any(c.isspace() for c in value):
        return ""
    try:
        parts = urlsplit(value)
    except ValueError:
        return ""
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        return ""
    return value


def read_lock(repo: Path, language: str) -> dict[str, Any]:
    """The book's published media for ``language``: ``{"videos": [...], "links": {...}}``.

    Missing, unreadable or foreign files give no media; entries without an HTTPS MP4 or MP3 are
    skipped, so a half-written index never puts a broken button on a page.
    """
    path = repo / FILE
    empty: dict[str, Any] = {"videos": [], "links": {}}
    if not path.is_file():
        return empty
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return empty
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        return empty
    wanted = str(language or "en").lower().split("-")[0]
    videos = []
    for video in data.get("videos") or []:
        if not isinstance(video, dict) or not isinstance(video.get("subject"), dict):
            continue
        if str(video.get("language") or "en").lower().split("-")[0] != wanted:
            continue
        files = {k: _https(v) for k, v in (video.get("files") or {}).items() if isinstance(k, str)}
        files = {k: v for k, v in files.items() if v}
        if not (files.get("mp4") or files.get("mp3")):
            continue
        try:
            seconds = float(video.get("seconds") or 0)
        except (TypeError, ValueError):
            seconds = 0.0
        videos.append({"id": str(video.get("id") or ""), "subject": video["subject"],
                       "title": str(video.get("title") or ""), "seconds": seconds, "files": files,
                       "youtube": _https(video.get("youtube"))})
    links = data.get("links") if isinstance(data.get("links"), dict) else {}
    return {"videos": videos, "links": {k: _https(links.get(k)) for k in LINKS if _https(links.get(k))}}


def clock(seconds: float) -> str:
    whole = max(0, round(seconds))
    return f"{whole // 60}:{whole % 60:02d}"


def _spoken(seconds: float, language: str) -> str:
    whole = max(0, round(seconds))
    if str(language).lower().startswith("es"):
        return f"{whole} segundos" if whole < 120 else f"{round(whole / 60)} minutos"
    return f"{whole} seconds" if whole < 120 else f"{round(whole / 60)} minutes"


def _folder(video: dict[str, Any]) -> str:
    """The script folder under ``video/`` (``en/ch01-x`` gives ``ch01-x``), safe as a path part."""
    folder = video["id"].split("/", 1)[-1]
    return folder if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", folder) else ""


def copy_captions(repo: Path, output: Path, videos: list[dict[str, Any]]) -> dict[str, str]:
    """Copy each video's committed ``captions.vtt`` into the site; returns id to site path."""
    copied = {}
    for video in videos:
        folder = _folder(video)
        source = repo / "video" / folder / "captions.vtt" if folder else None
        if source is None or not source.is_file():
            continue
        target = output / CAPTIONS_DIR / f"{folder}.vtt"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        copied[video["id"]] = f"{CAPTIONS_DIR}/{folder}.vtt"
    return copied


def _attr(value: str) -> str:
    return escape(value, quote=True)


def _video_tag(video: dict[str, Any], captions: str, words: dict[str, Any], language: str, *, preload: str = "none") -> str:
    files = video["files"]
    poster = f' poster="{_attr(files["poster"])}"' if files.get("poster") else ""
    track = (f'<track kind="captions" src="{_attr(captions)}" srclang="{_attr(language)}" '
             f'label="{_attr(words["captions"])}" default>') if captions else ""
    return (f'<video controls playsinline preload="{preload}"{poster}>'
            f'<source src="{_attr(files["mp4"])}" type="video/mp4">{track}</video>')


def _audio_bar(video: dict[str, Any], title: str, words: dict[str, Any], podcast: str) -> str:
    mp3 = video["files"]["mp3"]
    more = f'<a href="{_attr(podcast)}">RSS</a>' if podcast else ""
    return (f'<div id="hbm-audio" class="hbm-audio" role="region" aria-label="{_attr(words["player"])}" hidden>'
            f'<span class="hbm-audio-title">{escape(title)}</span>'
            f'<audio controls preload="none" src="{_attr(mp3)}"></audio>'
            f'<button type="button" class="hbm-speed" data-hbm="speed" aria-label="{_attr(words["speed"])}">1×</button>'
            f'<a href="{_attr(mp3)}">{escape(words["mp3"])}</a>{more}'
            f'<button type="button" class="hbm-x" data-hbm="stop" aria-label="{_attr(words["close"])}">×</button></div>')


def _assets(html: str, bar: str) -> str:
    style = f'<style id="handbook-media-css">{CSS}</style>'
    script = f'<script id="handbook-media-js">{SCRIPT}</script>'
    html = html.replace("</head>", style + "\n</head>", 1)
    return html.replace("</body>", bar + script + "\n</body>", 1)


def chapter_media_html(html: str, video: dict[str, Any], *, captions: str, language: str,
                       podcast: str = "", youtube_public: bool = False) -> str:
    """One chapter page with its buttons, its video panel and its audio bar.

    A video's YouTube address is linked only when ``youtube_public``: the book lists its playlist in
    ``links.youtube``. Uploads start private, and a link to a private video shows the reader an
    error, so the owner adds the playlist once the channel's videos are public.
    """
    marker = '<p class="handbook-chapter-meta">'
    at = html.find(marker)
    if at < 0 or 'class="handbook-media"' in html:
        return html
    end = html.find("</p>", at) + len("</p>")
    words = labels(language)
    files = video["files"]
    time = clock(video["seconds"]) if video["seconds"] else ""
    stamp = f'<span class="hbm-time">{escape(time)}</span>' if time else ""
    buttons, panel, bar = [], "", ""
    if files.get("mp4"):
        buttons.append(f'<button type="button" class="hbm-btn hbm-btn--solid" data-hbm="video" '
                       f'aria-expanded="false" aria-controls="hbm-video">{PLAY}{escape(words["watch"])}{stamp}</button>')
        links = [f'<a href="{_attr(files["mp4"])}">{escape(words["mp4"])}</a>']
        if captions:
            links.append(f'<a href="{_attr(captions)}">{escape(words["vtt"])}</a>')
        if video["youtube"] and youtube_public:
            links.append(f'<a href="{_attr(video["youtube"])}">{escape(words["youtube_video"])}</a>')
        what = words["in"].format(what=words["chapter"], time=_spoken(video["seconds"], language)) if video["seconds"] else words["chapter"]
        panel = (f'<section id="hbm-video" class="hbm-panel" aria-label="{_attr(words["video"])}" hidden>'
                 f'{_video_tag(video, captions, words, language)}'
                 f'<div class="hbm-foot"><b>{escape(what)}</b>{"".join(links)}'
                 f'<span class="hbm-note">{escape(words["ai"])}</span>'
                 f'<button type="button" class="hbm-x" data-hbm="close" aria-label="{_attr(words["close"])}">×</button>'
                 '</div></section>')
    if files.get("mp3"):
        buttons.append(f'<button type="button" class="hbm-btn" data-hbm="listen" aria-controls="hbm-audio">'
                       f'{HEADPHONES}{escape(words["listen"])}{stamp}</button>')
        bar = _audio_bar(video, video["title"], words, podcast)
    block = f'<div class="handbook-media">{"".join(buttons)}</div>{panel}'
    return _assets(html[:end] + block + html[end:], bar)


def home_media_html(html: str, video: dict[str, Any], *, captions: str, language: str,
                    links: dict[str, str]) -> str:
    """The web home's hero with the overview video beside the text and *Listen* under the buttons."""
    start = html.find('<section class="site-hero site-hero-home">')
    if start < 0 or "handbook-media-hero" in html:
        return html
    inner = html.find('<div class="site-hero-in">', start)
    close = html.find("</section>", start)
    if inner < 0 or close < 0 or inner > close:
        return html
    words = labels(language)
    files = video["files"]
    listen_parts = []
    if files.get("mp3"):
        time = f'<span class="hbm-time">{escape(clock(video["seconds"]))}</span>' if video["seconds"] else ""
        listen_parts.append(f'<button type="button" class="hbm-btn" data-hbm="listen" aria-controls="hbm-audio">'
                            f'{HEADPHONES}{escape(words["listen"])}{time}</button>')
    shown = [f'<a href="{_attr(links[k])}">{escape(words["links"][k])}</a>' for k in LINKS if links.get(k)]
    if shown:
        listen_parts.append(f'<span>{escape(words["podcast"])}</span>' + "".join(shown))
    listen = f'<div class="handbook-media-listen">{"".join(listen_parts)}</div>' if listen_parts else ""
    figure = ""
    if files.get("mp4"):
        when = f'<span>{escape(clock(video["seconds"]))}</span>' if video["seconds"] else ""
        figure = (f'<figure class="handbook-media-hero-video">{_video_tag(video, captions, words, language)}'
                  f'<figcaption><b>{escape(words["overview"])}</b>{when}</figcaption></figure>')
    # The hero's own box closes right before </section>; the text column ends there too.
    box_end = html.rfind("</div>", inner, close)
    html = (html[:inner] + '<div class="site-hero-in handbook-media-hero"><div class="handbook-media-hero-text">'
            + html[inner + len('<div class="site-hero-in">'):box_end] + listen + "</div>" + figure
            + html[box_end:])
    bar = _audio_bar(video, video["title"], words, links.get("feed", "")) if files.get("mp3") else ""
    return _assets(html, bar)


def apply_media(repo: Path, output: Path, groups: dict[str, list[str]], language: str) -> int:
    """Add the buttons to every page of ``output`` that has a published video; returns the page count.

    ``repo`` is the book's source tree as staged from the built commit, so the index and the
    captions are those of that commit, never of a working copy.
    """
    lock = read_lock(repo, language)
    if not lock["videos"]:
        return 0
    captions = copy_captions(repo, output, lock["videos"])
    pages = {entry for key in ("chapters", "appendices", "front", "back") for entry in groups.get(key, [])}
    updated = 0
    for video in lock["videos"]:
        feed = lock["links"].get("feed", "")
        if video["subject"].get("kind") == "overview":
            path = output / "index.html"
            if not path.is_file():
                continue
            html = path.read_text(encoding="utf-8")
            new = home_media_html(html, video, captions=captions.get(video["id"], ""), language=language,
                                  links=lock["links"])
        else:
            source = str(video["subject"].get("source") or "")
            path = output / (source[:-4] + ".html")
            if source not in pages or not source.endswith(".qmd") or not path.is_file():
                continue
            relative = captions.get(video["id"], "")
            if relative:
                relative = os.path.relpath(output / relative, path.parent).replace(os.sep, "/")
            html = path.read_text(encoding="utf-8")
            new = chapter_media_html(html, video, captions=relative, language=language, podcast=feed,
                                     youtube_public=bool(lock["links"].get("youtube")))
        if new != html:
            path.write_text(new, encoding="utf-8")
            updated += 1
    return updated
