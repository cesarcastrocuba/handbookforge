"""Orchestrate a verified seven-file publication without publishing it."""

from __future__ import annotations
import os
from pathlib import Path
import shutil
import tempfile
from typing import Any
import zipfile
import yaml
from . import __version__
from . import design
from .artifacts import inspect_payload
from .publication import verify_publication, write_manifest
from .profiles import validate_profile
from .profile_resources import load_profile
from .books import validate_book
from .references import validate_references
from .render_resources import RENDER_DIRECTORY, stage_render_resources
from .validation import (
    DocumentError,
    load_document,
    load_packaged_schema,
)
from .print_layout import (
    DEFAULT_RUNNING_HEADER,
    document_control_table,
    edition_date,
    edition_fields,
    inject_document_control,
    license_label,
    toc_depth,
    typst_book_data,
    typst_front,
)

from .build_types import (
    ROLES,
    PAYLOADS,
    BuildError,
    BuildResult,
    _run,
    _git,
)
from .build_identity import (
    _require_clean_commit,
    _book_version,
    _require_prerelease_version,
    _epoch,
    _tool_versions,
    validation_version,
)
from .build_staging import (
    _reading_groups,
    _validate_manuscripts,
    _prepare_render,
    _render_config,
    _extract_source,
)
from .reading_site import (add_chapter_headers, apply_book_home, mark_table_scrollers, prepare_reading_site,
                          restore_first_source, site_url)
from designforge.sitechrome import apply_book_site
from .book_seo import collect_book_seo_context
from .artifact_optimize import optimize_pdf, optimize_staged_pngs
from .web_lists import generate_list_pages
from .build_html import (
    _payload_paths,
)
from .build_markdown import (
    _markdown_sources,
    _markdown_header,
    _clean_markdown,
    _reject_local_paths,
    _render_markdown,
)

QUARTO_HEAP_MB = 13312  # Quarto's HTML pass of a long book (a 16 GB runner); see build_book

__all__ = ["build_book", "BuildError", "BuildResult", "PAYLOADS", "ROLES", "_render_config", "_clean_markdown", "_markdown_header", "_markdown_sources", "_reject_local_paths"]

def build_book(
    repo: Path,
    commit: str,
    output: Path,
    *,
    profile: Path | None = None,
    version: str | None = None,
    epoch: int | None = None,
    quarto: str = "quarto",
    mode: str = "chapter",
    preview: bool = False,
    require_page_numbers: bool = False,
    optimize: bool = True,
    github_edition: Path | None = None,
) -> BuildResult:
    """Build a verified seven-file publication directory at *output*.

    ``output`` must not exist and must be outside the source repository. All work
    happens in a private sibling staging directory; only a complete, inspected
    and identity-verified directory is atomically renamed into place.
    """

    # The given spellings are kept for the leak check: a symlinked temporary directory, such as
    # macOS /var -> /private/var, resolves to a different string than the one a book may contain.
    given_repo = Path(repo).absolute()
    repo = given_repo.resolve()
    raw_output = Path(output)
    profile_path = Path(profile).resolve() if profile is not None else None
    if mode not in {"chapter", "section-pilot"}:
        raise BuildError('mode must be "chapter" or "section-pilot"')

    _require_clean_commit(repo, commit)
    if raw_output.is_symlink() or raw_output.exists():
        raise BuildError(f"output already exists: {raw_output}")
    output = raw_output.resolve()
    if output.exists() or output.is_symlink():
        raise BuildError(f"output already exists: {output}")
    try:
        output.relative_to(repo)
    except ValueError:
        pass
    else:
        raise BuildError("output must be outside the source repository")
    github_target: Path | None = None
    if github_edition is not None:
        if Path(github_edition).is_symlink() or Path(github_edition).exists():
            raise BuildError(f"GitHub edition directory already exists: {github_edition}")
        github_target = Path(github_edition).resolve()
        try:
            github_target.relative_to(repo)
        except ValueError:
            pass
        else:
            raise BuildError("the GitHub edition directory must be outside the source repository")
    output.parent.mkdir(parents=True, exist_ok=True)

    source_epoch = _epoch(repo, commit, epoch)
    tool_versions = _tool_versions(quarto)

    staging = Path(tempfile.mkdtemp(prefix=".handbook-build-", dir=output.parent))
    dist = staging / "dist"
    workspace = staging / "work"
    dist.mkdir()
    try:
        source_zip = dist / PAYLOADS["source"]
        _git(repo, "archive", "--format=zip", f"--output={source_zip}", commit)
        with zipfile.ZipFile(source_zip) as archive:
            if archive.comment.decode("ascii", errors="replace") != commit:
                raise BuildError("git archive did not record the exact source commit")
        source_issues = inspect_payload(source_zip, "source", source_commit=commit)
        if source_issues:
            raise BuildError(
                "source inspection failed: " + "; ".join(map(str, source_issues))
            )
        _extract_source(source_zip, workspace)
        if optimize:
            optimize_staged_pngs(workspace)

        book_path = workspace / "book.yaml"
        book_result = validate_book(book_path, load_packaged_schema("book.schema.json"))
        if not book_result.ok:
            raise BuildError("invalid book descriptor: " + "; ".join(map(str, book_result.issues)))
        book = load_document(book_path)
        if profile_path is not None:
            profile_result = validate_profile(
                profile_path, load_packaged_schema("profile.schema.json")
            )
            if not profile_result.ok:
                raise BuildError(
                    "invalid profile: " + "; ".join(map(str, profile_result.issues))
                )
            profile_document = load_document(profile_path)
        else:
            try:
                profile_document = load_profile(
                    book["profile"]["id"], book["profile"]["version"]
                )
            except DocumentError as exc:
                raise BuildError(
                    "cannot resolve the book profile from the installed package: " + str(exc)
                ) from exc
        if book["profile"]["id"] != profile_document["id"] or book["profile"]["version"] != profile_document["version"]:
            raise BuildError("book.yaml profile pin does not match the resolved profile")
        if book["toolkit"] != __version__ and not preview:
            raise BuildError(
                f"book.yaml toolkit pin {book['toolkit']} does not match builder {__version__}; "
                "use an explicit --preview build only for a non-release preview"
            )
        reference_result = validate_references(
            workspace / "book.yaml", load_packaged_schema("book.schema.json")
        )
        if not reference_result.ok:
            raise BuildError(
                "reference validation failed: "
                + "; ".join(map(str, reference_result.issues))
            )
        groups = _reading_groups(book, workspace)
        entries = [entry for group in ("front", "chapters", "back", "appendices", "references") for entry in groups[group]]
        _validate_manuscripts(workspace, book, profile_document, mode)
        # Study data (cards, questions) is read from the manuscript as written, before any build
        # step adds links or marks; the web build turns it into study pages (HF-DEC-010).
        from .study_site import read_study
        study = read_study(workspace)
        if study is None and (workspace / "study.yaml").is_file():
            # A study.yaml that no longer matches the text must stop the build: dropping it would
            # publish the edition without its reference cards and study material.
            from .study import StudyError, study_data
            try:
                study_data(workspace)
            except StudyError as exc:
                raise BuildError(f"study.yaml: {exc}") from exc
        # Keyed cross-book references ({SA:5.1}) become links from xrefs.lock.json, before any
        # edition reads the text; the source archive keeps them as written.
        from .crossbook import stage_book_references
        stage_book_references(workspace, entries)
        # SEO descriptions and sitemap timestamps read the canonical page text before the
        # build injects document control, cross-reference links or glossary indexes.
        canonical_sources = {
            entry: (workspace / entry).read_text(encoding="utf-8") for entry in entries
        }
        # Worked examples link to the cases that develop them, from the companions in the lock
        # (HF-DEC-007): a line at the end of each section and a column in case index tables.
        from .companions import stage_case_links
        from .crossbook import read_lock
        stage_case_links(workspace, entries, read_lock(workspace))
        book_version = _book_version(workspace, version)
        _require_prerelease_version(book_version, mode, preview)
        resources = stage_render_resources(workspace / RENDER_DIRECTORY)
        brand = design.load_tokens()
        brand_colours = {
            role: values["light"] for role, values in brand["color"].items()
        }
        (workspace / "_brand.yml").write_text(
            "color:\n"
            f"  palette:\n    canvas: \"{brand_colours['canvas']}\"\n"
            f"    ink: \"{brand_colours['text']}\"\n"
            f"    accent: \"{brand_colours['accent']}\"\n"
            "  background: canvas\n  foreground: ink\n  primary: accent\n",
            encoding="utf-8",
        )
        metadata_path = workspace / "publishing/metadata.yaml"
        metadata: dict[str, Any] = {}
        if metadata_path.is_file():
            try:
                loaded_meta = yaml.safe_load(metadata_path.read_text(encoding="utf-8"))
                if isinstance(loaded_meta, dict):
                    metadata = loaded_meta
            except (OSError, yaml.YAMLError) as exc:
                raise BuildError(f"cannot read publishing/metadata.yaml: {exc}") from exc

        config_path = workspace / "publishing/_quarto.yml"
        try:
            config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as exc:
            raise BuildError(f"cannot read publishing/_quarto.yml: {exc}") from exc
        if not isinstance(config, dict):
            raise BuildError("publishing/_quarto.yml must be a YAML mapping")

        author = str(metadata.get("author") or config.get("book", {}).get("author") or "")
        language = str(metadata.get("language") or config.get("lang") or "en")
        fields = edition_fields(
            book,
            metadata,
            version=book_version,
            preview=preview,
            epoch=source_epoch,
            profile=profile_document,
            author=author,
            language=language,
        )
        from .figure_layout import stage_figures
        stage_figures(workspace, entries, config)
        control_table = document_control_table(fields)
        appendix_entries = list(groups.get("appendices", []))
        # The Markdown edition carries its own document-control header, so it is captured
        # before the print editions inject the table into the front matter.
        navigation = None
        glossary_enabled = bool(book["manuscript"].get("glossary"))
        index_entry: str | None = None
        original_texts = {e: (workspace/e).read_text() for e in entries} if glossary_enabled else {}
        if glossary_enabled or book.get("publication", {}).get("cross_reference_links", False):
            from .xref_links import stage_cross_references
            navigation = stage_cross_references(workspace, entries, groups=groups,
                link_prose=book.get("publication", {}).get("cross_reference_links", False))
        if glossary_enabled:
            from .glossary_index import stage_glossary_index
            index_entry = stage_glossary_index(workspace, book, groups, navigation, original_texts)
            entries.append(index_entry)
        markdown_source = _markdown_sources(workspace, entries, appendices=appendix_entries)
        github_source: str | None = None
        if github_target is not None:
            from .github_edition import anchor_headings, mark_entries, place_markers
            unmarked = {entry: (workspace / entry).read_text(encoding="utf-8") for entry in entries}
            mark_entries(workspace, entries)
            github_source = anchor_headings(place_markers(
                _markdown_sources(workspace, entries, appendices=appendix_entries)))
            for entry, text in unmarked.items():
                (workspace / entry).write_text(text, encoding="utf-8")
        # Reference cards (HF-DEC-017) go in after the Markdown editions are captured: those
        # editions keep the text as written, and the cards are pictures of the same words.
        from .cards import stage_cards
        stage_cards(workspace, entries, study, edition=book_version, quarto=quarto, config=config,
                    sources=canonical_sources, font_dir=resources["fonts/inter/Inter-Regular.ttf"].parent,
                    before=next(iter(groups.get("references", [])), None))
        # Learning inside the book (HF-DEC-018): the print editions get a "Practice this chapter"
        # box after each chapter's Review Questions; the answers appendix is checked against them.
        from .learning import LEARNING_CSS, stage_learning
        learning = stage_learning(workspace, entries, study, sources=canonical_sources,
                                  site=site_url(book, metadata, config))
        if learning:
            reading_css = resources["html/reading.css"]
            reading_css.write_text(reading_css.read_text(encoding="utf-8") + "\n" + LEARNING_CSS, encoding="utf-8")
        for entry in entries:
            entry_path = workspace / entry
            content = entry_path.read_text(encoding="utf-8")
            injected = inject_document_control(
                content, control_table, version=validation_version(book_version, preview)
            )
            if injected is not None:
                entry_path.write_text(injected, encoding="utf-8")
                break

        entry_texts = [(workspace / entry).read_text(encoding="utf-8") for entry in entries]
        depth = toc_depth(entry_texts)

        rendered_entries = _prepare_render(workspace, entries, appendices=appendix_entries)
        from .print_figures import stage_print_figures
        print_figures = stage_print_figures(workspace, rendered_entries)

        title = str(book.get("title", ""))
        licenses = book.get("license", {})
        license_text = license_label(str(licenses.get("content", "")))
        running_header = str(metadata.get("series_label") or DEFAULT_RUNNING_HEADER)
        book_data_file = resources["typst/handbook-typst.typ"].parent / "book-data.typ"
        book_data_file.write_text(
            typst_book_data(
                title=title,
                license_text=license_text,
                running_header=running_header,
                appendix_start=getattr(rendered_entries, "appendix_start", None),
            ),
            encoding="utf-8",
        )
        resources["typst/book-data.typ"] = book_data_file

        front_file = resources["typst/handbook-typst.typ"].parent / "front.typ"
        edition_dt = edition_date(source_epoch)
        date_str = edition_dt.strftime("%B %Y")
        version_line = f"Version {book_version}, {date_str}"
        scope_line = str(metadata.get("scope_banner") or "")
        series_label = str(metadata.get("series_label") or "")
        disclaimer = str(metadata.get("disclaimer") or "")
        front_file.write_text(
            typst_front(
                series_label=series_label,
                version_line=version_line,
                scope_line=scope_line,
                author=author,
                license_text=license_text,
                disclaimer=disclaimer,
                depth=depth,
            ),
            encoding="utf-8",
        )
        resources["typst/front.typ"] = front_file

        from .epub import write_cover
        try:
            epub_cover = write_cover(
                quarto, resources["html/handbook.css"].parent.parent / "epub",
                resources["fonts/inter/Inter-Regular.ttf"].parent,
                title=title, author=author, edition=version_line,
                kicker=series_label or DEFAULT_RUNNING_HEADER,
            )
        except ValueError as exc:
            raise BuildError(str(exc)) from exc

        (workspace / "_quarto.yml").write_text(
            yaml.safe_dump(
                _render_config(
                    book,
                    config,
                    rendered_entries,
                    resources,
                    workspace,
                    toc_depth=depth,
                    edition_date=date_str,
                    epub_cover=epub_cover,
                ),
                sort_keys=True,
                allow_unicode=True,
            ),
            encoding="utf-8",
        )
        environment = os.environ.copy()
        environment["SOURCE_DATE_EPOCH"] = str(source_epoch)
        # Quarto's HTML pass of a long book keeps every page in memory: the largest books reach
        # Quarto's own 8 GB heap (Solutions Architecture 6.4.0 with its reference cards went over
        # it). A larger heap leaves room on a 16 GB runner; a caller's own setting wins.
        environment.setdefault("QUARTO_DENO_V8_OPTIONS", f"--max-old-space-size={QUARTO_HEAP_MB}")
        for print_format in ("typst", "docx", "epub"):
            originals = {}
            if glossary_enabled and print_format == "docx":
                from .glossary_index import word_glossary_sources
                originals = word_glossary_sources(workspace, entries, navigation)
            try:
                _run([quarto, "render", ".", "--to", print_format, "--no-clean", "--no-execute"],
                     cwd=workspace, env=environment)
            finally:
                for path, text in originals.items():
                    path.write_text(text)
        print_figures.restore(workspace)

        # Lists are native HTML chapters; print and Markdown keep their own indexes.
        html_config = yaml.safe_load((workspace / "_quarto.yml").read_text())
        source_alias = restore_first_source(workspace, entries, groups)
        if source_alias:
            html_config["handbook-root-source-index"] = source_alias
            for key in list(canonical_sources):
                if (workspace / key).resolve() == (workspace / "index.qmd").resolve():
                    canonical_sources[source_alias] = canonical_sources.pop(key)
                    break
        if glossary_enabled:
            from .glossary_index import rewrite_glossary_links
            rewrite_glossary_links(workspace, entries, navigation, source_alias)
        if navigation is not None:
            from .xref_links import rewrite_html_links
            rewrite_html_links(workspace, entries, navigation, source_alias)
        lists = generate_list_pages(workspace, entries)
        html_config = prepare_reading_site(workspace, html_config, book, metadata, groups,
                                           lists, fields, author, book_version,
                                           date_str, preview)
        if glossary_enabled:
            html_config["book"]["chapters"].append(index_entry)
        from .cards import CARDS_PAGE, add_cards_nav
        practice_sections: tuple[str, ...] = ()
        study_pages: list[str] = []
        if study is not None:
            from .learning import STUDY_PAGES, add_study_nav, write_book_page, words as learning_words
            study_pages = write_book_page(workspace, study)
            if study_pages and CARDS_PAGE in entries:
                # In a book with a study section the cards are part of it, right after the overview.
                after = STUDY_PAGES["overview"]
                study_pages.insert(study_pages.index(after) + 1 if after in study_pages else 0, CARDS_PAGE)
            if study_pages:
                study_words = learning_words(str(study.get("language", "en")))
                add_study_nav(html_config, study_words["nav"], part=study_words["pageTitle"], pages=study_pages)
                practice_sections = (study_words["pageTitle"],)
        if CARDS_PAGE in entries and CARDS_PAGE not in study_pages:
            add_cards_nav(html_config, before=next(iter(groups.get("references", [])), None))
        (workspace / "_quarto.yml").write_text(yaml.safe_dump(html_config), encoding="utf-8")
        _run([quarto, "render", ".", "--to", "html", "--no-clean", "--no-execute"],
             cwd=workspace, env=environment)
        from .cards import publish_web_cards
        publish_web_cards(workspace, workspace / "_output", resources["fonts/inter/Inter-Regular.ttf"].parent)
        mark_table_scrollers(workspace / "_output")
        add_chapter_headers(workspace / "_output", groups)
        apply_book_site(workspace / "_output", practice=practice_sections)
        apply_book_home(workspace / "_output", groups)
        if study is not None:
            from .study_site import read_products, write_study_site
            study["book"]["edition"] = book_version
            write_study_site(workspace / "_output", study, read_products(workspace), sources=workspace)
        # Watch and Listen buttons where MediaForge published a video (HF-DEC-021).
        from .media_site import apply_media
        apply_media(workspace, workspace / "_output", groups, language)

        compresslevel = 9 if optimize else None
        seo = collect_book_seo_context(
            repo=repo,
            commit=commit,
            source_epoch=source_epoch,
            quarto=quarto,
            workspace=workspace,
            book=book,
            metadata=metadata,
            config=config,
            book_version=book_version,
            author=author,
            language=language,
            site_url=site_url(book, metadata, config),
            preview=preview,
            optimize=optimize,
            canonical_groups=groups,
            canonical_sources=canonical_sources,
            source_alias=source_alias,
            lists=lists,
            index_entry=index_entry,
        )
        payloads = _payload_paths(
            workspace, dist, source_epoch, compresslevel=compresslevel, seo=seo
        )
        if optimize:
            pdf_optimization = optimize_pdf(payloads["pdf"], required=not preview)
            if isinstance(pdf_optimization.get("version"), str):
                tool_versions["qpdf"] = str(pdf_optimization["version"])
        else:
            pdf_bytes = payloads["pdf"].stat().st_size
            pdf_optimization = {
                "tool": "qpdf",
                "status": "skipped: --no-optimize",
                "before": pdf_bytes,
                "after": pdf_bytes,
                "saved": 0,
            }
        from .docx_tables import keep_fitting_tables
        tool_versions.update(keep_fitting_tables(
            payloads["docx"], workspace / RENDER_DIRECTORY / "fonts",
            required=require_page_numbers, compresslevel=compresslevel))
        from .docx_figure_place import place_figures
        tool_versions.update(place_figures(
            payloads["docx"], workspace / RENDER_DIRECTORY / "fonts",
            required=require_page_numbers, compresslevel=compresslevel))
        from .docx_pages import cache_page_numbers
        tool_versions.update(cache_page_numbers(
            payloads["docx"], workspace / RENDER_DIRECTORY / "fonts", required=require_page_numbers,
            compresslevel=compresslevel))
        markdown_text = _markdown_header(book, fields, commit) + _clean_markdown(
            _render_markdown(workspace, markdown_source, resources, quarto, environment,
                             crossref=html_config.get('crossref'), language=language)
        )
        _reject_local_paths(
            markdown_text,
            [repo, given_repo, workspace, staging, output, Path.home(), Path.home().resolve(),
             raw_output.absolute(), raw_output.absolute().parent / staging.name],
        )
        markdown_path = dist / PAYLOADS["markdown"]
        markdown_path.write_text(markdown_text, encoding="utf-8")
        github_staging: Path | None = None
        if github_target is not None and github_source is not None:
            from .github_edition import write_github_edition
            github_rendered = _render_markdown(
                workspace, github_source, resources, quarto, environment,
                crossref=html_config.get('crossref'), language=language)
            _reject_local_paths(
                github_rendered,
                [repo, given_repo, workspace, staging, output, Path.home(), Path.home().resolve(),
                 raw_output.absolute(), raw_output.absolute().parent / staging.name],
            )
            github_staging = staging / "github-edition"
            write_github_edition(github_rendered, workspace, github_staging,
                                 title=str(book.get("title", "")), fields=fields, commit=commit)
        payloads["markdown"] = markdown_path
        for role in ROLES:
            issues = inspect_payload(
                payloads[role],
                role,
                source_commit=commit if role == "source" else None,
                version=book_version if role == "markdown" else None,
            )
            if issues:
                raise BuildError(
                    f"{role} inspection failed: " + "; ".join(map(str, issues))
                )

        metadata = {
            "book": {"id": book["id"], "version": book_version, "commit": commit},
            "toolkit": __version__,
            "profile": {
                "id": profile_document["id"],
                "version": profile_document["version"],
            },
            "build": {
                "command": "handbookforge build-book --commit "
                + commit
                + f" --mode {mode}"
                + (" --preview" if preview else "")
                + (" --require-page-numbers" if require_page_numbers else ""),
                "source_date_epoch": source_epoch,
                "tool_versions": tool_versions,
                "optimization": {"pdf": pdf_optimization},
            },
        }
        write_manifest(dist, metadata, {role: payloads[role].name for role in ROLES})
        verification = verify_publication(dist)
        if not verification.ok:
            raise BuildError(
                "publication identity verification failed: "
                + "; ".join(map(str, verification.issues))
            )
        if output.exists() or output.is_symlink():
            raise BuildError(f"output appeared during build; refusing to replace: {output}")

        os.replace(dist, output)
        if github_target is not None and github_staging is not None:
            github_target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(github_staging), str(github_target))
        return BuildResult(output, commit, book_version, source_epoch, tool_versions)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    finally:
        shutil.rmtree(staging, ignore_errors=True)

