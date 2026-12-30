"""Command-line interface for the handbook toolkit."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

from . import __version__
from .books import validate_book
from .build import BuildError, build_book
from .catalog import validate_catalog
from .manuscript import validate_manuscript
from .profiles import validate_profile
from .references import validate_references
from .repository import verify_repository
from .validation import (
    CheckResult,
    DocumentError,
    Issue,
    load_document,
    load_schema_source,
    resolve_document,
)

DEFAULT_CATALOG = "catalog/catalog.json"
DEFAULT_PROFILE = "profiles/standard/profile.yaml"
DEFAULT_BOOK = "book.yaml"


def _print_result(result: CheckResult) -> None:
    status = "OK" if result.ok else f"{len(result.issues)} problem(s)"
    print(f"{result.label}: {status}")
    for issue in result.issues:
        print(f"  {issue}", file=sys.stderr)


def _summary(name: str, results: list[CheckResult]) -> int:
    problems = sum(len(result.issues) for result in results)
    print(f"{name}: {len(results)} check(s), {problems} problem(s)")
    return 0 if problems == 0 else 1


def _schema_override(args: argparse.Namespace) -> Path | None:
    return Path(args.schemas).resolve() if args.schemas else None


def _load_schema(args: argparse.Namespace, name: str) -> dict[str, Any] | None:
    try:
        return load_schema_source(name, _schema_override(args))
    except DocumentError as exc:
        _print_result(CheckResult(name, (Issue(name, str(exc)),)))
        return None


def command_verify(args: argparse.Namespace) -> int:
    results = verify_repository(
        Path(args.root), full=args.full, schemas=_schema_override(args)
    )
    for result in results:
        _print_result(result)
    return _summary("VERIFY (full)" if args.full else "VERIFY", results)


def command_catalog(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    path = resolve_document(root, args.path, DEFAULT_CATALOG)
    schema = _load_schema(args, "catalog.schema.json")
    if schema is None:
        return 1
    result = validate_catalog(path, schema)
    _print_result(result)
    return 0 if result.ok else 1


def command_profile(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    path = resolve_document(root, args.path, DEFAULT_PROFILE)
    schema = _load_schema(args, "profile.schema.json")
    if schema is None:
        return 1
    result = validate_profile(path, schema)
    _print_result(result)
    return 0 if result.ok else 1


def command_book(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    path = resolve_document(root, args.path, DEFAULT_BOOK)
    schema = _load_schema(args, "book.schema.json")
    if schema is None:
        return 1
    result = validate_book(path, schema, full=args.full)
    _print_result(result)
    if args.full and result.ok:
        from .crossbook import check_book

        crossbook = check_book(path.parent)
        if crossbook.issues:
            _print_result(crossbook)
        return 0 if crossbook.ok else 1
    return 0 if result.ok else 1


def command_manuscript(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    path = resolve_document(root, args.path, args.path)
    profile_path = resolve_document(root, args.profile, args.profile)

    schema = _load_schema(args, "profile.schema.json")
    if schema is None:
        return 1

    profile_result = validate_profile(profile_path, schema)
    if not profile_result.ok:
        _print_result(profile_result)
        return 1

    try:
        profile = load_document(profile_path)
    except DocumentError as exc:
        _print_result(CheckResult(str(profile_path), (Issue(str(profile_path), str(exc)),)))
        return 1

    result = validate_manuscript(path, profile, args.mode)
    _print_result(result)
    return 0 if result.ok else 1


def command_build(args: argparse.Namespace) -> int:
    try:
        result = build_book(
            Path(args.repo),
            args.commit,
            Path(args.output),
            profile=Path(args.profile) if args.profile else None,
            version=args.version,
            epoch=args.epoch,
            quarto=args.quarto,
            mode=args.mode,
            preview=args.preview,
            require_page_numbers=args.require_page_numbers,
            optimize=args.optimize,
            github_edition=Path(args.github_edition) if args.github_edition else None,
        )
    except (BuildError, DocumentError, OSError, ValueError) as exc:
        print(f"BUILD: FAILED: {exc}", file=sys.stderr)
        return 1

    print(f"{result.output}: OK")
    print(f"commit: {result.commit}")
    print(f"version: {result.version}")
    print(f"epoch: {result.epoch}")
    if args.github_edition:
        print(f"github edition: {Path(args.github_edition).resolve()}")
    print("tool_versions: " + ", ".join(f"{key}={value}" for key, value in sorted(result.tool_versions.items())))
    return 0


def command_references(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    path = resolve_document(root, args.path, DEFAULT_BOOK)
    schema = _load_schema(args, "book.schema.json")
    if schema is None:
        return 1
    result = validate_references(path, schema)
    _print_result(result)
    return 0 if result.ok else 1


def command_portal(args: argparse.Namespace) -> int:
    from .portal import build_portal
    try:
        print(build_portal(Path(args.catalog),Path(args.output),engine=args.engine,site=args.site))
    except (OSError,ValueError) as exc:
        print(f"PORTAL: FAILED: {exc}",file=sys.stderr)
        return 1
    return 0


def command_design_preview(args: argparse.Namespace) -> int:
    from .portal_quarto import build_quarto_portal
    try:
        print(build_quarto_portal(None,Path(args.output),design_only=True))
    except (OSError,ValueError) as exc:
        print(f"DESIGN PREVIEW: FAILED: {exc}",file=sys.stderr)
        return 1
    return 0


def command_context(args: argparse.Namespace) -> int:
    from .build_types import BuildError
    from . import context
    from .crossbook import DEFAULT_CATALOG, DEFAULT_REGISTRY

    try:
        if args.context_command == "book":
            root = Path(args.root).resolve()
            output = Path(args.output) if args.output else root / context.DEFAULT_OUTPUT
            result = context.book_context(root, output, offline=args.offline,
                                          registry=args.registry or DEFAULT_REGISTRY,
                                          catalog=args.catalog or DEFAULT_CATALOG)
            for issue in result.issues:
                print(f"CONTEXT WARNING: {issue}", file=sys.stderr)
            print(f"CONTEXT: wrote {context.CARD_NAME}, {context.SUMMARIES_MD} and "
                  f"{context.SUMMARIES_JSON} to {output}")
            return 0
        slugs = context.library_site(args.catalog or DEFAULT_CATALOG, args.registry or DEFAULT_REGISTRY,
                                     Path(args.site))
        print(f"CONTEXT: {len(slugs)} book(s) in {Path(args.site) / 'context'}: {', '.join(slugs)}")
        return 0
    except (BuildError, OSError, ValueError, KeyError) as error:
        print(f"CONTEXT: FAILED: {error}", file=sys.stderr)
        return 1


def command_xref(args: argparse.Namespace) -> int:
    from .build_types import BuildError
    from . import crossbook

    root = Path(args.root).resolve()
    try:
        if args.xref_command == "index":
            document = crossbook.section_index(root)
            text = json.dumps(document, indent=2, sort_keys=True) + "\n"
            if args.output:
                Path(args.output).write_text(text, encoding="utf-8")
            else:
                sys.stdout.write(text)
            return 0
        if args.xref_command == "refs":
            for reference, places in sorted(crossbook.book_references(root).items()):
                print(f"{{{reference}}}\t{len(places)}\t{places[0]}")
            return 0
        if args.xref_command == "lock":
            lock, problems = crossbook.write_lock(root, registry=args.registry or crossbook.DEFAULT_REGISTRY,
                catalog=args.catalog or crossbook.DEFAULT_CATALOG)
            for problem in problems:
                print(f"XREF: {problem}", file=sys.stderr)
            if problems:
                print(f"XREF LOCK: FAILED, {len(problems)} problem(s); {crossbook.LOCK_NAME} unchanged",
                      file=sys.stderr)
                return 1
            cases = sum(len(site["cases"]) for site in lock.get("companions", []))
            print(f"XREF LOCK: {len(lock['targets'])} target(s) in {len(lock['books'])} book(s); "
                  f"{cases} case(s) from {len(lock.get('companions', []))} companion site(s)")
            return 0
        result = crossbook.check_book(root)
        _print_result(result)
        if not result.ok:
            return 1
        if args.online:
            notes = crossbook.check_drift(root, registry=args.registry or crossbook.DEFAULT_REGISTRY,
                catalog=args.catalog or crossbook.DEFAULT_CATALOG)
            for note in notes:
                print(f"XREF DRIFT: {note}")
            if notes and args.strict:
                return 1
        return 0
    except (BuildError, OSError, ValueError) as exc:
        print(f"XREF: FAILED: {exc}", file=sys.stderr)
        return 1


def command_forge(args: argparse.Namespace) -> int:
    """``check``, ``doctor``, ``status``, ``release-check``, ``release`` and ``upgrade`` (HF-DEC-004)."""
    from . import forge

    root = Path(args.root).resolve()
    steps = None
    if args.command in {"new-book", "retire-book"}:
        from . import lifecycle

        if args.command == "new-book":
            result = lifecycle.new_book(title=args.title, author=args.author, summary=args.summary,
                                        category=args.category, key=args.key, owner=args.owner, repo=args.repo,
                                        private=args.private, create=args.create,
                                        hub=Path(args.hub).resolve() if args.hub else None)
        else:
            result = lifecycle.retire_book(root, args.slug, reason=args.reason, write=not args.dry_run)
    elif args.command == "check":
        result, steps = forge.check(root)
    elif args.command == "doctor":
        result = forge.doctor(build=args.build)
    elif args.command == "status":
        result = forge.status(root, online=args.online)
    elif args.command == "release-check":
        result = forge.release_check(root, args.version, online=not args.offline)
    elif args.command == "release":
        result = forge.release(root, args.version, dispatch=args.dispatch, wait=args.wait,
                               catalog=args.catalog, online=not args.offline)
    else:
        result = forge.upgrade(root, to=args.to, write=not args.dry_run)
    return forge.emit(result, as_json=args.json, github=args.github, steps=steps)


def command_library(args: argparse.Namespace) -> int:
    """Shared library records cited by key: lock, generate, check and status (``HF-DEC-022``)."""
    from . import library

    root = Path(args.root).resolve()
    try:
        if library.load_config(root) is None:
            print(f"LIBRARY: no {library.CONFIG}; nothing to do")
            return 0
        if args.library_command == "lock":
            lock, missing = library.write_lock(root, args.hub)
            for problem in missing:
                print(problem)
            if missing:
                print(f"LIBRARY LOCK: FAILED, {len(missing)} key(s) missing; {library.LOCK_NAME} unchanged", file=sys.stderr)
                return 1
            print(f"LIBRARY LOCK: {', '.join(f'{len(lock[k])} {k}' for k in library.KINDS)}")
            return 0
        if args.library_command == "generate":
            problems = library.generate(root, write=True)
            for location, message in problems:
                print(f"{location}: {message}")
            print("LIBRARY: regions generated" if not problems else "LIBRARY: FAILED")
            return 1 if problems else 0
        if args.library_command == "check":
            found = library.check(root)
            for severity, location, message in found:
                print(f"{severity.upper()} {location}: {message}")
            errors = sum(severity == "error" for severity, _l, _m in found)
            print(f"LIBRARY CHECK: {errors} error(s), {len(found) - errors} warning(s)")
            return 1 if errors else 0
        changes = library.status(root, args.hub)
        if args.json:
            print(json.dumps(changes, indent=2))
        else:
            for change in changes:
                print(f"{change['record']}: changed {', '.join(change['changed'])}")
                for place in change["places"]:
                    print(f"  - {place}")
            print(f"LIBRARY STATUS: {'up to date' if not changes else f'{len(changes)} record(s) changed'}")
        return 0
    except (library.LibraryError, OSError, KeyError, ValueError) as exc:
        print(f"handbookforge library: {exc}", file=sys.stderr)
        return 2


def command_catalogs(args: argparse.Namespace) -> int:
    """Generate or check the book's catalog appendices from its chapters (``HF-DEC-008``)."""
    from .catalogs import CatalogError, catalog_problems, load_config

    root = Path(args.root).resolve()
    try:
        if load_config(root) is None:
            print("CATALOGS: no catalogs.yaml; nothing to generate")
            return 0
        problems = catalog_problems(root, write=not args.check)
    except (CatalogError, OSError, KeyError, ValueError) as exc:
        print(f"handbookforge catalogs: {exc}", file=sys.stderr)
        return 2
    for location, message in problems:
        print(f"{location}: {message}")
    if problems:
        return 1
    print(f"CATALOGS: appendices {'checked' if args.check else 'generated'}")
    return 0


def command_study(args: argparse.Namespace) -> int:
    """Write or check the book's study data, the source of its study products (``HF-DEC-010``)."""
    from .study import StudyError, study_data, study_problems, write_study

    root = Path(args.root).resolve()
    try:
        data = study_data(root, edition=args.edition, seed=args.seed)
    except (StudyError, OSError, UnicodeDecodeError, ValueError) as exc:
        print(f"handbookforge study: {exc}", file=sys.stderr)
        return 2
    from .study_site import StudySiteError, read_products, study_index, study_index_problems

    try:
        products = read_products(root)
    except (StudySiteError, ValueError) as exc:
        print(f"handbookforge study: {exc}", file=sys.stderr)
        return 2
    problems = study_problems(data)
    if args.edition or not any(p.get("edition") for p in products):
        problems += study_index_problems(study_index(data, products), data)
    for problem in problems:
        print(f"STUDY: {problem}")
    if args.check:
        return 1 if problems else 0
    output = Path(args.output) if args.output else root / "build" / "study.json"
    write_study(data, output)
    chapters = data["chapters"]
    print(
        f"STUDY: {output} ({len(chapters)} chapters, {len(data['glossary'])} terms, "
        f"{sum(len(c['pitfalls']) for c in chapters)} pitfalls, "
        f"{sum(len(c['decisions']) for c in chapters)} decisions)"
    )
    return 0


def command_diagrams(args: argparse.Namespace) -> int:
    """Render or check the book's figures, Graphviz and YAML, with DiagramForge (``DG-DEC-002``, ``DG-DEC-014``)."""
    from diagramforge.graphviz import main as diagrams_main

    argv = [*args.names, "--root", str(Path(args.root).resolve())]
    if args.check:
        argv.append("--check")
    if args.style:
        argv += ["--style", args.style]
    return diagrams_main(argv, prog="handbookforge diagrams")


def command_version(_args: argparse.Namespace) -> int:
    print(f"handbookforge {__version__}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="handbookforge",
        description="Deterministic validators and shared tooling for handbook repositories.",
    )
    parser.add_argument(
        "--root",
        default=".",
        help="repository root (default: current directory)",
    )
    parser.add_argument(
        "--schemas",
        help="optional schema directory override (default: schemas bundled with the installed toolkit)",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    portal = subparsers.add_parser("build-portal",help="build the offline catalog portal")
    portal.add_argument("--catalog",default=DEFAULT_CATALOG)
    portal.add_argument("--output",required=True)
    portal.add_argument("--engine",choices=("legacy","quarto"),default="legacy")
    portal.add_argument("--site",choices=("library","forge"),default="library",
                        help="library: the Handbook Hub portal; forge: the HandbookForge site (quarto engine)")
    portal.set_defaults(func=command_portal)
    preview = subparsers.add_parser("design-preview",help="render the packaged living design contract")
    preview.add_argument("--output",required=True)
    preview.set_defaults(func=command_design_preview)

    verify = subparsers.add_parser("verify", help="run all repository validations")
    verify.add_argument(
        "--full",
        action="store_true",
        help="add documentation-link and template completeness checks",
    )
    verify.set_defaults(func=command_verify)

    catalog = subparsers.add_parser("validate-catalog", help="validate a catalog document")
    catalog.add_argument("path", nargs="?", help=f"default: {DEFAULT_CATALOG}")
    catalog.set_defaults(func=command_catalog)

    profile = subparsers.add_parser("validate-profile", help="validate an editorial profile")
    profile.add_argument("path", nargs="?", help=f"default: {DEFAULT_PROFILE}")
    profile.set_defaults(func=command_profile)

    book = subparsers.add_parser("validate-book", help="validate a book descriptor")
    book.add_argument("path", nargs="?", help=f"default: {DEFAULT_BOOK}")
    book.add_argument("--full", action="store_true", help="also check every manuscript file is listed")
    book.set_defaults(func=command_book)

    manuscript = subparsers.add_parser(
        "validate-manuscript",
        help="validate a section pilot or chapter against an explicit profile",
    )
    manuscript.add_argument("path", help="Markdown/Quarto file to validate")
    manuscript.add_argument(
        "--mode",
        required=True,
        choices=("section-pilot", "chapter", "appendix"),
        help="structural mode: one section pilot, a full chapter, or an appendix",
    )
    manuscript.add_argument(
        "--profile",
        required=True,
        help="profile YAML to validate against; explicit until packaged profile resolution exists",
    )
    manuscript.set_defaults(func=command_manuscript)

    build = subparsers.add_parser(
        "build-book",
        help="build a local seven-file publication payload set without publishing",
    )
    build.add_argument("--repo", required=True, help="book repository path")
    build.add_argument("--commit", required=True, help="exact clean 40-character source commit")
    build.add_argument("--output", required=True, help="new external output directory; must not exist")
    build.add_argument(
        "--profile",
        help="optional explicit reviewed profile YAML; default resolves the exact book pin from the installed package",
    )
    build.add_argument("--version", help="book version; defaults to publishing/metadata.yaml")
    build.add_argument("--epoch", type=int, help="SOURCE_DATE_EPOCH; defaults to commit timestamp")
    build.add_argument("--quarto", default="quarto", help="Quarto executable (default: quarto)")
    build.add_argument(
        "--mode",
        default="chapter",
        choices=("chapter", "section-pilot"),
        help="structural manuscript gate; section-pilot is for a partial pilot build (default: chapter)",
    )
    build.add_argument(
        "--preview",
        action="store_true",
        help="explicit non-release preview: allow a book.yaml toolkit pin that differs from the builder and skip the required qpdf compaction",
    )
    build.add_argument("--require-page-numbers", action="store_true",
                       help="require verified LibreOffice page numbers in native Word indexes")
    build.add_argument(
        "--no-optimize",
        dest="optimize",
        action="store_false",
        default=True,
        help="opt out of lossless PNG, ZIP and PDF (qpdf) size optimization",
    )
    build.add_argument(
        "--github-edition",
        metavar="DIR",
        help="also write the GitHub edition (one Markdown file per manuscript file, with figures) "
        "to DIR, a new directory outside the repository; it is not a release payload",
    )
    build.set_defaults(func=command_build)

    references = subparsers.add_parser(
        "validate-references",
        help="validate explicit labels, cross-references and local images across the reading order",
    )
    references.add_argument("path", nargs="?", help=f"default: {DEFAULT_BOOK}")
    references.set_defaults(func=command_references)

    xref = subparsers.add_parser(
        "xref", help="cross-book references: {KEY:N.M} resolved through the library's book registry"
    )
    xref_commands = xref.add_subparsers(dest="xref_command", required=True)
    xref_index = xref_commands.add_parser("index", help="print this book's section index (number -> page, anchor, title)")
    xref_index.add_argument("--output", help="write the JSON here instead of standard output")
    xref_commands.add_parser("refs", help="list the keyed references the manuscript uses")
    for name, text in (("lock", "resolve every reference and the book's companion cases; write xrefs.lock.json"),
                       ("check", "fail when a reference is missing from xrefs.lock.json (offline)")):
        command = xref_commands.add_parser(name, help=text)
        command.add_argument("--registry", default=None, help="book registry URL or path")
        command.add_argument("--catalog", default=None, help="library catalog URL or path")
        if name == "check":
            command.add_argument("--online", action="store_true",
                                 help="also report targets that moved since the lock was written")
            command.add_argument("--strict", action="store_true", help="with --online, fail on drift")
    xref.set_defaults(func=command_xref)

    library_parser = subparsers.add_parser(
        "library", help="shared sources, terms and products cited by key from the hub (HF-DEC-022)")
    library_commands = library_parser.add_subparsers(dest="library_command", required=True)
    for name, text in (("lock", "copy the hub records the book uses into library.lock.json"),
                       ("generate", "write the references and glossary regions from the lock"),
                       ("check", "offline: keys in the lock, regions up to date, span words match"),
                       ("status", "what changed in the hub since the lock, and which sections cite it")):
        command = library_commands.add_parser(name, help=text)
        if name in {"lock", "status"}:
            command.add_argument("--hub", default=None, help="hub library directory or URL base")
        if name == "status":
            command.add_argument("--json", action="store_true", help="print the work list as JSON")
    library_parser.set_defaults(func=command_library)

    context_parser = subparsers.add_parser(
        "context", help="book card and chapter summaries extracted from the manuscript (HF-DEC-006)")
    context_commands = context_parser.add_subparsers(dest="context_command", required=True)
    context_book = context_commands.add_parser(
        "book", help="write book-card.md and the chapter summaries of this book (default _build/context)")
    context_book.add_argument("--output", help="directory to write (default: _build/context, ignored by Git)")
    context_book.add_argument("--offline", action="store_true",
                              help="skip the registry and catalog: no key, edition or series")
    context_library = context_commands.add_parser(
        "library", help="write context/<slug>/ for every catalog book into a built library site")
    context_library.add_argument("--site", required=True, help="the built portal directory (gets context/)")
    for command in (context_book, context_library):
        command.add_argument("--registry", default=None, help="book registry URL or path")
        command.add_argument("--catalog", default=None, help="library catalog URL or path")
    context_parser.set_defaults(func=command_context)

    def forge_command(name: str, text: str) -> argparse.ArgumentParser:
        command = subparsers.add_parser(name, help=text)
        command.add_argument("--json", action="store_true", help="print one coreforge.result/v1 document")
        command.add_argument("--github", action="store_true",
                             help="also write GitHub annotations and a short job summary")
        command.set_defaults(func=command_forge)
        return command

    forge_command("check", "run the book's fast gate (validate-book --full, validate-references, "
                  "cross-book lock) with one short report")
    doctor = forge_command("doctor", "check that this machine has the tools to validate (or build) a book")
    doctor.add_argument("--build", action="store_true", help="treat Quarto and qpdf as required")
    status = forge_command("status", "show the pinned, installed and latest HandbookForge and the book's state")
    status.add_argument("--online", action="store_true", help="also look up the latest HandbookForge release")
    release_check = forge_command("release-check", "check that the book is ready to release VERSION")
    release_check.add_argument("version", help="X.Y.Z or X.Y.Z-rc.N, without a leading v")
    release_check.add_argument("--offline", action="store_true", help="skip the remote tag and branch checks")
    release = forge_command("release", "check, run the book's release workflow and list it in the catalog")
    release.add_argument("version", help="X.Y.Z or X.Y.Z-rc.N, without a leading v")
    release.add_argument("--dispatch", action="store_true",
                         help="start the release workflow (needs GH_TOKEN); without it, only check")
    release.add_argument("--wait", action="store_true", help="wait for the release workflow to finish")
    release.add_argument("--catalog", action="store_true",
                         help="after a successful final release, start the hub's catalog-update (implies --wait)")
    release.add_argument("--offline", action="store_true", help="skip the remote tag and branch checks")
    new_book = forge_command("new-book", "create a book repository from the template and register its key")
    new_book.add_argument("--title", required=True, help="book title, such as 'Security Architecture Handbook'")
    new_book.add_argument("--author", required=True, help="author or copyright holder")
    new_book.add_argument("--summary", required=True, help="catalog summary (at most 280 characters, 160 shown)")
    new_book.add_argument("--category", required=True, help="primary catalog category, such as security")
    new_book.add_argument("--key", required=True, help="cross-book key, such as SEC")
    new_book.add_argument("--owner", default="cesarcastrocuba", help="GitHub owner of the new repository")
    new_book.add_argument("--repo", help="repository name (default: handbook-<topic> from the title)")
    new_book.add_argument("--private", action="store_true", help="create a private repository")
    new_book.add_argument("--create", action="store_true",
                          help="create the repository and start initialize-book (needs GH_TOKEN)")
    new_book.add_argument("--hub", help="handbooks-hub checkout whose registry gets the draft key")
    retire = forge_command("retire-book", "in a hub checkout: remove a book from the catalog, keep its key")
    retire.add_argument("slug", help="catalog slug of the book")
    retire.add_argument("--reason", required=True, help="why the book leaves the catalog")
    retire.add_argument("--dry-run", action="store_true", help="report the change without writing it")
    upgrade = forge_command("upgrade", "move requirements.txt and book.yaml to a HandbookForge release")
    upgrade.add_argument("--to", help="release tag such as v0.27.0 (default: the latest)")
    upgrade.add_argument("--dry-run", action="store_true", help="report the change without writing it")

    catalogs = subparsers.add_parser(
        "catalogs", help="generate the catalog appendices (callouts, patterns) named in catalogs.yaml")
    catalogs.add_argument("--check", action="store_true",
                          help="fail when a committed appendix is out of date (also run by check)")
    catalogs.set_defaults(func=command_catalogs)

    study = subparsers.add_parser(
        "study", help="write the study data (chapters' callouts, sections, glossary) as JSON")
    study.add_argument("-o", "--output", help="JSON file to write (default: build/study.json)")
    study.add_argument("--edition", help="edition the data comes from, such as 1.1.0")
    study.add_argument("--seed", type=int, default=1,
                       help="fixes the order of quiz options; change it for another version (default 1)")
    study.add_argument("--check", action="store_true",
                       help="report what the study products would miss and write nothing")
    study.set_defaults(func=command_study)

    diagrams = subparsers.add_parser(
        "diagrams", help="render the book's figures, .dot and .yaml (assets/diagrams), or check their manifest")
    diagrams.add_argument("names", nargs="*", help="source names without .dot or .yaml (default: all)")
    diagrams.add_argument("--check", action="store_true",
                          help="verify sources, renders and manifest; needs no Graphviz (also run by check)")
    diagrams.add_argument("--style", choices=("book", "classic", "transparent"),
                          help="switch the book's house style and render every figure")
    diagrams.set_defaults(func=command_diagrams)

    version = subparsers.add_parser("version", help="print the toolkit version")
    version.set_defaults(func=command_version)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


def legacy_main(argv: list[str] | None = None) -> int:
    """The deprecated ``handbook-toolkit`` command: same behaviour, with a notice on stderr."""
    print("handbook-toolkit is now handbookforge; the old name is removed in 1.0.0",
          file=sys.stderr)
    return main(argv)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
