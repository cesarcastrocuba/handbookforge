# Videos and audio on the book site

A book whose chapters have narrated videos shows them on its web edition: a **Watch** and a
**Listen** button on each chapter or appendix that has one, and the overview video in the hero of
the web home with a **Listen** button and the podcast links (`HF-DEC-021`). The PDF, Word, EPUB and
Markdown editions do not change.

The videos are made and published by [MediaForge](https://github.com/cesarcastrocuba/mediaforge),
a separate tool. HandbookForge only reads what MediaForge publishes; a book that never uses it
builds exactly as before.

## What the build reads

`media.lock.json` at the root of the book repository, written by `mediaforge publish` (schema
`mediaforge.media-lock/1`, MediaForge `MF-DEC-012`). The build reads it from the commit it builds,
never from a working copy.

| Field of a video | Used for |
| --- | --- |
| `subject.kind` | `overview` goes to the web home; any other kind goes to the page of `subject.source` |
| `subject.source` | The manuscript file, such as `manuscript/chapters/ch01-x.qmd`; it must be a page of the book |
| `language` | Only videos in the book's language are shown |
| `title`, `seconds` | The audio bar's title and the times on the buttons |
| `files.mp4`, `files.poster`, `files.mp3` | The release addresses the players load; an entry without an HTTPS MP4 or MP3 is skipped |
| `youtube` | A *Watch on YouTube* link under the video, only when `links.youtube` is set too |

An optional top-level `links` object adds the podcast links to the web home: `feed` (RSS),
`spotify`, `apple` and `youtube` (the playlist). Each is shown only when it is an HTTPS address.
Uploads to YouTube start private and a link to a private video shows an error, so the videos'
own YouTube links appear only once `links.youtube` lists the playlist: add it when the videos are
public.

The captions are the `captions.vtt` that MediaForge keeps next to each script,
`video/<folder>/captions.vtt`, where `<folder>` is the part of the video's `id` after the language
(`en/ch01-x` gives `video/ch01-x/`). The build copies it into the site as `media/<folder>.vtt`:
browsers load a `<track>` only from the page's own site unless the other site allows it, and release
downloads do not.

## What the reader gets

- **Watch** opens the video in the page, above the chapter's *In this chapter* card, with the
  browser's own player, captions on, a download link for the MP4 and the subtitles, the YouTube link
  when there is one and a note that the narration uses an AI-generated voice.
- **Listen** opens a small bar at the bottom of the window that keeps playing while the reader
  scrolls, with a speed button, the MP3 and the feed. Only one player plays at a time.
- Nothing from a video platform is embedded: the files come from the book's GitHub release, so the
  page loads no third-party script or cookie.
- Labels are English, or Spanish for a book whose language starts with `es`.

## When the buttons appear

The site shows the index of the commit it was built from. MediaForge uploads to an existing
release and then commits `media.lock.json`, so the buttons appear in the next edition built after
that commit. A page whose video was made from an older text still shows it; MediaForge's own checks
(`MF-DEC-006`) decide whether a video is current before it is published.

## The library's release check

MediaForge's files sit on the book's release beside the eight declared assets. The library's
release check (`catalog_verification`, run by the hub's portal workflows) accepts them when they
follow MediaForge's names: `<lang>-overview.<ext>` or `<lang>-<chNN|appX>-<slug>.<ext>`, with
`mp4`, `mp3`, `vtt` or `jpg`. Any other extra asset still fails the check (since `0.52.2`).
