"""Deterministic structural validation for a pilot section or a chapter.

This module checks the shape declared by an editorial profile. It does not judge meaning, factual
accuracy, prose quality or visual usefulness. It never requires a diagram or table.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Any

from .validation import CheckResult, Issue

HEADING = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
PARAGRAPH = re.compile(r"^\*\*(?P<label>[^*\n]+?)\*\*(?P<rest>.*)$")
CALLOUT_START = re.compile(r"^:::\s*\{(?P<attrs>[^}]*)\}\s*$")
CALLOUT_END = re.compile(r"^:::\s*$")
TITLE_ATTRIBUTE = re.compile(r"title\s*=\s*(?P<quote>[\"'])(?P<title>.*?)(?P=quote)")
CLASS_ATTRIBUTE = re.compile(r"\.callout-([A-Za-z0-9_-]+)")
FENCE = re.compile(r"^(?P<indent>[ \t]*)(?P<marker>`{3,}|~{3,})(?P<rest>.*)$")
NUMBER_PREFIX = re.compile(r"^(?:\d+|[A-Z])(?:\.\d+)*[ .]+")
TRAILING_ATTRIBUTES = re.compile(r"\s*\{[^}]*\}\s*$")
PLACEHOLDER_TITLES = {"section", "chapter", "untitled", "todo", "tbd", "example"}


@dataclass(frozen=True)
class Heading:
    line: int
    level: int
    title: str


@dataclass(frozen=True)
class Callout:
    line: int
    end_line: int
    title: str
    kind: str
    body: str


@dataclass(frozen=True)
class Paragraph:
    line: int
    label: str
    rest: str


@dataclass(frozen=True)
class Manuscript:
    headings: tuple[Heading, ...]
    callouts: tuple[Callout, ...]
    paragraphs: tuple[Paragraph, ...]
    plain_lines: tuple[tuple[int, str], ...]
    malformed: tuple[tuple[int, str], ...]
    line_count: int
    table_lines: frozenset[int] = frozenset()
    fence_lines: frozenset[int] = frozenset()


def _slice(manuscript: Manuscript, start: int, end: int) -> Manuscript:
    """Return the elements whose start line is within [start, end)."""

    return Manuscript(
        tuple(heading for heading in manuscript.headings if start <= heading.line < end),
        tuple(callout for callout in manuscript.callouts if start <= callout.line < end),
        tuple(paragraph for paragraph in manuscript.paragraphs if start <= paragraph.line < end),
        tuple(item for item in manuscript.plain_lines if start <= item[0] < end),
        (),
        manuscript.line_count,
        frozenset(line for line in manuscript.table_lines if start <= line < end),
        frozenset(line for line in manuscript.fence_lines if start <= line < end),
    )


def _clean_title(title: str) -> str:
    return TRAILING_ATTRIBUTES.sub("", title).strip()


def _base_title(title: str) -> str:
    return NUMBER_PREFIX.sub("", _clean_title(title)).strip()


def _meaningful_title(title: str) -> bool:
    base = _base_title(title)
    if len(re.findall(r"[A-Za-z]", base)) < 3:
        return False
    return base.strip(" .:-_").casefold() not in PLACEHOLDER_TITLES


def _matches_title(actual: str, expected: str, *, allow_qualified: bool = False) -> bool:
    actual_base = _base_title(actual).casefold()
    expected_base = _clean_title(expected).casefold()
    if actual_base == expected_base:
        return True
    separators = (" —", " –", " -", ":")
    if any(
        actual_base.startswith(expected_base + separator)
        for separator in separators
    ):
        return True
    if allow_qualified:
        start = 0
        while True:
            idx = actual_base.find(expected_base, start)
            if idx == -1:
                break
            before = actual_base[:idx]
            after = actual_base[idx + len(expected_base):]
            start = idx + 1
            # Word-boundary check: one or more whitespace-separated words must precede expected_base.
            # "Pre-Review Checklist" must NOT match: before is "pre-" which does not end with a space.
            if before.endswith(" ") and bool(before.strip()):
                if after == "" or any(after.startswith(separator) for separator in separators):
                    return True
    return False


def _matches_label(actual: str, expected: str) -> bool:
    return actual.strip().casefold() == expected.strip().casefold()


def _label_base(label: str) -> str:
    return label.strip().rstrip(".").casefold()


def _inside_callout(line: int, callouts: tuple[Callout, ...]) -> bool:
    return any(callout.line < line < callout.end_line for callout in callouts)


def _find_table_lines(lines: list[str]) -> set[int]:
    """Find line numbers belonging to pipe tables so table cell text is ignored."""
    table_lines: set[int] = set()
    table_sep = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)+\|?\s*$")
    n = len(lines)
    i = 0
    while i < n:
        line = lines[i]
        stripped = line.strip()
        if stripped.startswith("|"):
            table_lines.add(i + 1)
            i += 1
            continue
        if table_sep.match(stripped):
            table_lines.add(i + 1)
            # preceding header lines
            j = i - 1
            while j >= 0 and "|" in lines[j] and lines[j].strip():
                table_lines.add(j + 1)
                j -= 1
            # following body lines
            j = i + 1
            while j < n and "|" in lines[j] and lines[j].strip():
                table_lines.add(j + 1)
                j += 1
            i = j + 1
            continue
        i += 1
    return table_lines


def scan(
    text: str,
    *,
    ignore_table_cells: bool = False,
    allow_custom_containers: bool = False,
    allow_fenced_callout_body: bool = False,
) -> Manuscript:
    """Parse headings, callouts and bold-label paragraphs outside fenced code."""

    headings: list[Heading] = []
    callouts: list[Callout] = []
    paragraphs: list[Paragraph] = []
    plain_lines: list[tuple[int, str]] = []
    malformed: list[tuple[int, str]] = []
    stack: list[tuple[int, str, str, list[str]]] = []
    in_fence = False
    fence_char = ""
    fence_length = 0
    lines = text.splitlines()
    table_lines = _find_table_lines(lines)
    fence_lines: set[int] = set()

    for number, line in enumerate(lines, start=1):
        stripped = line.strip()
        fence = FENCE.match(line)
        if fence:
            marker = fence.group("marker")
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_length = len(marker)
                fence_lines.add(number)
                if stack and allow_fenced_callout_body:
                    stack[-1][3].append(line)
                continue
            if (
                marker[0] == fence_char
                and len(marker) >= fence_length
                and not fence.group("rest").strip()
            ):
                in_fence = False
                fence_char = ""
                fence_length = 0
                fence_lines.add(number)
                if stack and allow_fenced_callout_body:
                    stack[-1][3].append(line)
                continue
        if in_fence:
            fence_lines.add(number)
            if stack and allow_fenced_callout_body:
                stack[-1][3].append(line)
            continue

        callout = CALLOUT_START.match(stripped)
        if callout:
            attributes = callout.group("attrs")
            title = TITLE_ATTRIBUTE.search(attributes)
            kind = CLASS_ATTRIBUTE.search(attributes)
            stack.append(
                (
                    number,
                    _clean_title(title.group("title")) if title else "",
                    kind.group(1) if kind else "",
                    [],
                )
            )
            continue
        if CALLOUT_END.match(stripped):
            if not stack:
                malformed.append((number, "closing ::: without an open callout"))
                continue
            start, title, kind, body_lines = stack.pop()
            if kind:
                callouts.append(
                    Callout(start, number, title, kind, "\n".join(body_lines).strip())
                )
            elif title:
                malformed.append(
                    (start, f'callout "{title}" has no callout-* class')
                )
            elif not allow_custom_containers:
                malformed.append(
                    (start, 'callout "untitled" has no callout-* class')
                )
            continue

        if stack:
            stack[-1][3].append(line)

        heading = HEADING.match(line)
        if heading:
            headings.append(
                Heading(number, len(heading.group(1)), _clean_title(heading.group(2)))
            )
            continue

        if not (ignore_table_cells and number in table_lines):
            paragraph = PARAGRAPH.match(stripped)
            if paragraph:
                paragraphs.append(
                    Paragraph(number, paragraph.group("label").strip(), paragraph.group("rest").strip())
                )
                continue

        if stripped:
            plain_lines.append((number, stripped))

    for start, title, kind, body_lines in stack:
        malformed.append(
            (start, f'unclosed callout "{title or "untitled"}" starting at line {start}')
        )
    if in_fence:
        malformed.append((len(lines), "unclosed fenced code block"))

    return Manuscript(
        tuple(headings),
        tuple(callouts),
        tuple(paragraphs),
        tuple(plain_lines),
        tuple(malformed),
        len(lines),
        frozenset(table_lines),
        frozenset(fence_lines),
    )


def _occurrence_issue(
    path: str,
    issues: list[Issue],
    element: str,
    expected: str,
    correct: list[int],
    wrong: list[tuple[int, str]],
    *,
    allow_multiple: bool = False,
) -> None:
    if not correct:
        if wrong:
            line, detail = wrong[0]
            issues.append(Issue(f"{path}:{line}", f"{element} must be {expected}; {detail}"))
        else:
            issues.append(Issue(path, f"missing {element}: expected {expected}"))
        return
    if len(correct) > 1 and not allow_multiple:
        issues.append(
            Issue(
                f"{path}:{correct[0]}",
                f"duplicate {element}: expected exactly one {expected}; found lines "
                + ", ".join(str(line) for line in correct),
            )
        )
    if wrong:
        line, detail = wrong[0]
        issues.append(
            Issue(f"{path}:{line}", f"{element} has an additional wrong-form occurrence; {detail}")
        )


def _require_paragraph_body(
    path: str,
    manuscript: Manuscript,
    issues: list[Issue],
    lines: list[int],
    label: str,
    *,
    allow_block_body: bool = False,
) -> None:
    by_line = {paragraph.line: paragraph for paragraph in manuscript.paragraphs}
    for line in lines:
        if by_line[line].rest.strip():
            continue
        if allow_block_body:
            next_elements = [
                h.line for h in manuscript.headings if h.line > line
            ] + [
                c.line for c in manuscript.callouts if c.line > line
            ] + [
                p.line for p in manuscript.paragraphs if p.line > line
            ]
            next_limit = min(next_elements, default=manuscript.line_count + 1)
            has_plain_body = any(
                line < item[0] < next_limit and item[1].strip()
                for item in manuscript.plain_lines
            )
            if has_plain_body:
                continue
        issues.append(
            Issue(f"{path}:{line}", f'{label} must include non-empty body text')
        )


def _require_callout_body(
    path: str,
    manuscript: Manuscript,
    issues: list[Issue],
    lines: list[int],
    label: str,
) -> None:
    by_line = {callout.line: callout for callout in manuscript.callouts}
    for line in lines:
        if not by_line[line].body.strip():
            issues.append(
                Issue(f"{path}:{line}", f'{label} must include non-empty body text')
            )


def _wrong_forms(
    title: str,
    manuscript: Manuscript,
    expected: str,
    *,
    allow_qualified: bool = False,
    allow_heading_body_label: bool = False,
    ignore_table_cells: bool = False,
) -> list[tuple[int, str]]:
    """Return occurrences of the element title in a form other than *expected*."""

    wrong: list[tuple[int, str]] = []
    if expected == "heading":
        for callout in manuscript.callouts:
            if _matches_title(callout.title, title, allow_qualified=allow_qualified):
                wrong.append((callout.line, "found a callout instead of the required heading"))

        # Headings matching title define the section for this element;
        # paragraphs and plain lines inside that section are body content.
        section_spans: list[tuple[int, int]] = []
        if allow_heading_body_label:
            for h in manuscript.headings:
                if _matches_title(h.title, title, allow_qualified=allow_qualified):
                    next_h_line = min(
                        (
                            other.line
                            for other in manuscript.headings
                            if other.line > h.line and other.level <= h.level
                        ),
                        default=manuscript.line_count + 1,
                    )
                    section_spans.append((h.line, next_h_line))

        def _inside_matching_section(line: int) -> bool:
            return any(start <= line < end for start, end in section_spans)

        for paragraph in manuscript.paragraphs:
            if ignore_table_cells and paragraph.line in manuscript.table_lines:
                continue
            if _inside_matching_section(paragraph.line):
                continue
            if _matches_label(paragraph.label, title + "."):
                wrong.append((paragraph.line, "found a bold paragraph instead of a heading"))
        for line, text in manuscript.plain_lines:
            if ignore_table_cells and line in manuscript.table_lines:
                continue
            if _inside_matching_section(line):
                continue
            if text.casefold().startswith(_clean_title(title).casefold()):
                wrong.append((line, "found plain text instead of a heading"))
    else:
        for heading in manuscript.headings:
            if _matches_title(heading.title, title, allow_qualified=allow_qualified):
                wrong.append((heading.line, "found a heading instead of the required callout"))
        for paragraph in manuscript.paragraphs:
            if ignore_table_cells and paragraph.line in manuscript.table_lines:
                continue
            if _matches_label(paragraph.label, title + "."):
                wrong.append(
                    (paragraph.line, "found a bold paragraph instead of the required callout")
                )
        for line, text in manuscript.plain_lines:
            if ignore_table_cells and line in manuscript.table_lines:
                continue
            if text.casefold().startswith(_clean_title(title).casefold()):
                wrong.append((line, "found plain text instead of the required callout"))
    return wrong


def _check_heading(
    path: str,
    heading: Heading | None,
    issues: list[Issue],
    *,
    allowed_levels: tuple[int, ...],
    label: str,
) -> None:
    if heading is None:
        issues.append(Issue(path, f"missing {label} heading with a real title"))
        return
    if heading.level not in allowed_levels:
        expected = " or ".join(f"H{level}" for level in allowed_levels)
        issues.append(
            Issue(
                f"{path}:{heading.line}",
                f"{label} must start with a {expected} heading",
            )
        )
    elif not _meaningful_title(heading.title):
        issues.append(
            Issue(
                f"{path}:{heading.line}",
                f"{label} heading must contain a meaningful title, not only a number or placeholder",
            )
        )


def _check_labels(
    path: str,
    manuscript: Manuscript,
    profile: dict[str, Any],
    issues: list[Issue],
) -> None:
    is_v11 = profile.get("version", "1.0.0") not in ("1.0.0", "0.2.0")
    labels = profile["unit"]["required_labels"]
    label_positions: list[int] = []
    for label in labels:
        correct = [
            paragraph.line
            for paragraph in manuscript.paragraphs
            if _matches_label(paragraph.label, label)
            and not _inside_callout(paragraph.line, manuscript.callouts)
        ]
        wrong: list[tuple[int, str]] = []
        for heading in manuscript.headings:
            if _label_base(heading.title) == _label_base(label):
                wrong.append((heading.line, "found a heading instead of a bold paragraph"))
        for callout in manuscript.callouts:
            if _label_base(callout.title) == _label_base(label):
                wrong.append((callout.line, "found a callout instead of a bold paragraph"))
        for paragraph in manuscript.paragraphs:
            if _matches_label(paragraph.label, label) and _inside_callout(
                paragraph.line, manuscript.callouts
            ):
                wrong.append((paragraph.line, "found the label inside a callout, not a paragraph"))
        for line, text in manuscript.plain_lines:
            if is_v11 and line in manuscript.table_lines:
                continue
            if text.casefold().startswith(label.casefold()):
                wrong.append((line, "found plain text instead of a bold paragraph"))
        _occurrence_issue(
            path,
            issues,
            f'required label "{label}"',
            f'a bold paragraph starting with "**{label}**"',
            correct,
            wrong,
        )
        _require_paragraph_body(
            path, manuscript, issues, correct, f'required label "{label}"', allow_block_body=is_v11
        )
        if len(correct) == 1:
            label_positions.append(correct[0])

    if label_positions != sorted(label_positions):
        issues.append(
            Issue(
                path,
                "required labels are misordered; expected " + ", ".join(labels),
            )
        )


def _check_closing(
    path: str,
    manuscript: Manuscript,
    profile: dict[str, Any],
    issues: list[Issue],
) -> None:
    is_v11 = profile.get("version", "1.0.0") not in ("1.0.0", "0.2.0")
    section_elements = {
        element["id"]: element for element in profile["section"]["required_elements"]
    }
    element_positions: list[tuple[str, list[int]]] = []
    closing_positions: list[int] = []
    for element_id in profile["section"]["closing_order"]:
        element = section_elements[element_id]
        title = element["title"]
        kind = element["kind"]
        if kind == "paragraph":
            label = title + "."
            correct = [
                paragraph.line
                for paragraph in manuscript.paragraphs
                if _matches_label(paragraph.label, label)
                and not _inside_callout(paragraph.line, manuscript.callouts)
            ]
            wrong = [
                (callout.line, "found a callout instead of a bold paragraph")
                for callout in manuscript.callouts
                if _matches_title(callout.title, title, allow_qualified=is_v11)
            ]
            wrong.extend(
                (heading.line, "found a heading instead of a bold paragraph")
                for heading in manuscript.headings
                if _matches_title(heading.title, title, allow_qualified=is_v11)
            )
            wrong.extend(
                (paragraph.line, "found the label inside a callout, not a paragraph")
                for paragraph in manuscript.paragraphs
                if _matches_label(paragraph.label, label)
                and _inside_callout(paragraph.line, manuscript.callouts)
            )
            _occurrence_issue(
                path,
                issues,
                f'closing element "{title}"',
                f'a bold paragraph starting with "**{label}**"',
                correct,
                wrong,
                allow_multiple=is_v11,
            )
            _require_paragraph_body(
                path,
                manuscript,
                issues,
                correct,
                f'closing element "{title}"',
                allow_block_body=is_v11,
            )
        elif kind in {"callout", "checklist-callout"}:
            correct = [
                callout.line
                for callout in manuscript.callouts
                if _matches_title(callout.title, title, allow_qualified=is_v11)
            ]
            wrong = [
                (heading.line, "found a heading instead of the required callout")
                for heading in manuscript.headings
                if _matches_title(heading.title, title, allow_qualified=is_v11)
            ]
            wrong.extend(
                (paragraph.line, "found a bold paragraph instead of the required callout")
                for paragraph in manuscript.paragraphs
                if _matches_title(paragraph.label.rstrip("."), title, allow_qualified=is_v11)
            )
            _occurrence_issue(
                path,
                issues,
                f'closing element "{title}"',
                f'a callout titled "{title}"',
                correct,
                wrong,
                allow_multiple=is_v11,
            )
            _require_callout_body(
                path, manuscript, issues, correct, f'closing element "{title}"'
            )
        else:
            issues.append(
                Issue(path, f'unsupported section element kind "{kind}" for "{title}"')
            )
            continue
        if correct:
            element_positions.append((element_id, correct))
            if len(correct) == 1:
                closing_positions.append(correct[0])

    if is_v11:
        misordered = False
        for i in range(len(element_positions)):
            for j in range(i + 1, len(element_positions)):
                lines_i = element_positions[i][1]
                lines_j = element_positions[j][1]
                if lines_i and lines_j and max(lines_i) > min(lines_j):
                    misordered = True
                    break
            if misordered:
                break
        if misordered:
            issues.append(
                Issue(
                    path,
                    "section closing elements are misordered; expected "
                    + ", ".join(
                        section_elements[element_id]["title"]
                        for element_id in profile["section"]["closing_order"]
                    ),
                )
            )
    else:
        if closing_positions != sorted(closing_positions):
            issues.append(
                Issue(
                    path,
                    "section closing elements are misordered; expected "
                    + ", ".join(
                        section_elements[element_id]["title"]
                        for element_id in profile["section"]["closing_order"]
                    ),
                )
            )


def _check_section(
    path: str,
    manuscript: Manuscript,
    profile: dict[str, Any],
    issues: list[Issue],
) -> None:
    _check_heading(
        path,
        manuscript.headings[0] if manuscript.headings else None,
        issues,
        allowed_levels=(2, 3),
        label="section pilot",
    )
    _check_labels(path, manuscript, profile, issues)
    _check_closing(path, manuscript, profile, issues)


BULLET_ITEM = re.compile(r"^[-*+]\s+\S")
NUMBERED_ITEM = re.compile(r"^\d+[.)]\s+\S")


def _check_chapter_review(
    path: str,
    manuscript: Manuscript,
    profile: dict[str, Any],
    elements: dict[str, dict[str, Any]],
    h2: list[Heading],
    worked_heading: Heading | None,
    is_v11: bool,
    issues: list[Issue],
) -> None:
    """The chapter review: an H2 between the worked example and Further Reading (profile 1.2.0).

    It holds two H3 subsections in order, a bullet list of key takeaways and a numbered list of
    review questions, each with a number of items within the profile's range.
    """

    title = elements["chapter-review"]["title"]
    correct = [heading for heading in h2 if _matches_title(heading.title, title)]
    wrong = _wrong_forms(
        title,
        manuscript,
        "heading",
        allow_qualified=is_v11,
        allow_heading_body_label=is_v11,
        ignore_table_cells=is_v11,
    )
    _occurrence_issue(
        path,
        issues,
        f'chapter element "{title}"',
        f'an H2 section titled "{title}"',
        [heading.line for heading in correct],
        wrong,
    )
    if len(correct) != 1:
        return
    review = correct[0]
    index = h2.index(review)
    further_title = elements.get("further-reading", {}).get("title", "")
    following = h2[index + 1] if index + 1 < len(h2) else None
    if further_title and (following is None or not _matches_title(following.title, further_title)):
        issues.append(
            Issue(f"{path}:{review.line}", f'"{title}" must come directly before {further_title}')
        )
    if worked_heading is not None and review.line < worked_heading.line:
        issues.append(
            Issue(f"{path}:{review.line}", f'"{title}" must come after the worked-example section')
        )

    end = following.line if following is not None else manuscript.line_count + 1
    inside = _slice(manuscript, review.line + 1, end)
    subsections = [heading for heading in inside.headings if heading.level == 3]
    rules = profile["chapter"].get("review") or {}
    found: list[tuple[str, Heading]] = []
    for name, pattern, form in (
        ("takeaways", BULLET_ITEM, "bullet"),
        ("questions", NUMBERED_ITEM, "numbered"),
    ):
        rule = rules.get(name)
        if not rule:
            continue
        matches = [heading for heading in subsections if _matches_title(heading.title, rule["title"])]
        if len(matches) != 1:
            issues.append(
                Issue(
                    f"{path}:{review.line}",
                    f'"{title}" needs one subsection (H3) titled "{rule["title"]}", found {len(matches)}',
                )
            )
            continue
        heading = matches[0]
        found.append((name, heading))
        stop = min(
            (other.line for other in inside.headings if other.line > heading.line and other.level <= 3),
            default=end,
        )
        items = [
            text
            for line, text in inside.plain_lines
            if heading.line < line < stop and line not in inside.fence_lines and pattern.match(text)
        ]
        count = len(items)
        if not rule["min_items"] <= count <= rule["max_items"]:
            issues.append(
                Issue(
                    f"{path}:{heading.line}",
                    f'"{rule["title"]}" needs {rule["min_items"]}–{rule["max_items"]} {form} items, found {count}',
                )
            )
    if len(found) == 2 and found[0][1].line > found[1][1].line:
        issues.append(
            Issue(
                f"{path}:{review.line}",
                f'"{rules["takeaways"]["title"]}" must come before "{rules["questions"]["title"]}"',
            )
        )


def _check_chapter(
    path: str,
    manuscript: Manuscript,
    profile: dict[str, Any],
    issues: list[Issue],
) -> None:
    is_v11 = profile.get("version", "1.0.0") not in ("1.0.0", "0.2.0")
    h1 = next((heading for heading in manuscript.headings if heading.level == 1), None)
    if h1 is None:
        issues.append(Issue(path, "missing chapter heading: expected an H1 with a real title"))
    elif not _meaningful_title(h1.title):
        issues.append(
            Issue(
                f"{path}:{h1.line}",
                "chapter heading must contain a meaningful title, not only a number or placeholder",
            )
        )

    h2 = [heading for heading in manuscript.headings if heading.level == 2]
    if not h2:
        issues.append(Issue(path, "missing numbered sections: expected at least one H2"))
        return
    first_section = h2[0].line

    elements = {element["id"]: element for element in profile["chapter"]["required_elements"]}
    callout_positions: list[tuple[str, int]] = []
    worked_heading: Heading | None = None

    for element_id in ("when-to-use", "key-takeaway"):
        if element_id not in elements:
            continue
        element = elements[element_id]
        title = element["title"]
        correct = [
            callout.line
            for callout in manuscript.callouts
            if _matches_title(callout.title, title, allow_qualified=is_v11)
        ]
        wrong = _wrong_forms(title, manuscript, "callout", allow_qualified=is_v11, ignore_table_cells=is_v11)
        _occurrence_issue(path, issues, f'chapter element "{title}"', f'a callout titled "{title}"', correct, wrong)
        _require_callout_body(path, manuscript, issues, correct, f'chapter element "{title}"')
        if len(correct) == 1:
            callout_positions.append((element_id, correct[0]))
            if correct[0] > first_section:
                issues.append(
                    Issue(
                        f"{path}:{correct[0]}",
                        f'"{title}" must appear before the first numbered section (line {first_section})',
                    )
                )

    ordered = [position for _, position in callout_positions]
    if ordered != sorted(ordered):
        issues.append(
            Issue(path, "when-to-use and key-takeaway callouts are misordered in the chapter")
        )

    if "worked-example" in elements:
        element = elements["worked-example"]
        title = element["title"]
        correct = [heading for heading in h2 if _matches_title(heading.title, title)]
        wrong = _wrong_forms(
            title,
            manuscript,
            "heading",
            allow_qualified=is_v11,
            allow_heading_body_label=is_v11,
            ignore_table_cells=is_v11,
        )
        _occurrence_issue(
            path,
            issues,
            f'chapter element "{title}"',
            f'an H2 section titled "{title}"',
            [heading.line for heading in correct],
            wrong,
        )
        if len(correct) == 1:
            worked_heading = correct[0]
            closing_titles = ["Further Reading"]
            if "chapter-review" in elements:
                closing_titles.append(elements["chapter-review"]["title"])
            content_sections = [
                heading
                for heading in h2
                if not any(_matches_title(heading.title, closing) for closing in closing_titles)
            ]
            if content_sections and content_sections[-1].line != worked_heading.line:
                before = (
                    f'{elements["chapter-review"]["title"]} and Further Reading'
                    if "chapter-review" in elements
                    else "Further Reading"
                )
                issues.append(
                    Issue(
                        f"{path}:{worked_heading.line}",
                        f"worked-example section must be the last section before {before}",
                    )
                )

    if "review-checklist" in elements:
        element = elements["review-checklist"]
        title = element["title"]
        correct = [
            callout.line
            for callout in manuscript.callouts
            if _matches_title(callout.title, title, allow_qualified=is_v11)
        ]
        wrong = _wrong_forms(title, manuscript, "callout", allow_qualified=is_v11, ignore_table_cells=is_v11)
        _occurrence_issue(
            path,
            issues,
            f'chapter element "{title}"',
            f'a callout titled "{title}"',
            correct,
            wrong,
        )
        _require_callout_body(path, manuscript, issues, correct, f'chapter element "{title}"')
        if len(correct) == 1:
            line = correct[0]
            if worked_heading is None:
                issues.append(
                    Issue(
                        f"{path}:{line}",
                        f'"{title}" must be inside the worked-example section, but that section is missing',
                    )
                )
            else:
                next_h2 = min(
                    (heading.line for heading in h2 if heading.line > worked_heading.line),
                    default=None,
                )
                inside = (
                    line > worked_heading.line
                    if next_h2 is None
                    else worked_heading.line < line < next_h2
                )
                if not inside:
                    if next_h2 is None:
                        issues.append(
                            Issue(
                                f"{path}:{line}",
                                f'"{title}" must be inside the worked-example section starting at line {worked_heading.line}',
                            )
                        )
                    else:
                        issues.append(
                            Issue(
                                f"{path}:{line}",
                                f'"{title}" must be inside the worked-example section (lines '
                                f"{worked_heading.line + 1}–{next_h2 - 1})",
                            )
                        )

    if "further-reading" in elements:
        element = elements["further-reading"]
        title = element["title"]
        correct = [heading for heading in h2 if _matches_title(heading.title, title)]
        wrong = _wrong_forms(
            title,
            manuscript,
            "heading",
            allow_qualified=is_v11,
            allow_heading_body_label=is_v11,
            ignore_table_cells=is_v11,
        )
        _occurrence_issue(
            path,
            issues,
            f'chapter element "{title}"',
            f'a final H2 section titled "{title}"',
            [heading.line for heading in correct],
            wrong,
        )
        if len(correct) == 1 and correct[0].line != h2[-1].line:
            issues.append(
                Issue(
                    f"{path}:{correct[0].line}",
                    f'"{title}" must be the last numbered section (H2)',
                )
            )

    if "chapter-review" in elements:
        _check_chapter_review(
            path, manuscript, profile, elements, h2, worked_heading, is_v11, issues
        )

    # Apply the section/unit rules to every ordinary content section. Worked Example, Chapter
    # Review and Further Reading are special sections with their own chapter-level rules above.
    worked_title = elements.get("worked-example", {}).get("title", "")
    further_title = elements.get("further-reading", {}).get("title", "")
    review_title = elements.get("chapter-review", {}).get("title", "")
    content_sections = [
        heading
        for heading in h2
        if not (worked_title and _matches_title(heading.title, worked_title))
        and not (further_title and _matches_title(heading.title, further_title))
        and not (review_title and _matches_title(heading.title, review_title))
    ]
    for index, section in enumerate(content_sections):
        next_h2 = next(
            (heading.line for heading in h2 if heading.line > section.line),
            manuscript.line_count + 1,
        )
        section_slice = _slice(manuscript, section.line, next_h2)
        units = [heading for heading in section_slice.headings if heading.level == 3]
        if units:
            _check_heading(
                path,
                section,
                issues,
                allowed_levels=(2,),
                label="content section",
            )
            if profile["section"].get("forbid_single_unit", False) and len(units) == 1:
                issues.append(
                    Issue(
                        f"{path}:{section.line}",
                        f'content section "{section.title}" has a single subsection; add a second unit or merge it',
                    )
                )
            for unit_index, unit in enumerate(units):
                unit_end = (
                    units[unit_index + 1].line
                    if unit_index + 1 < len(units)
                    else next_h2
                )
                unit_slice = _slice(manuscript, unit.line, unit_end)
                _check_heading(
                    path,
                    unit,
                    issues,
                    allowed_levels=(3,),
                    label="unit",
                )
                _check_labels(path, unit_slice, profile, issues)
            _check_closing(path, section_slice, profile, issues)
        else:
            _check_section(path, section_slice, profile, issues)


def _check_appendix(
    path: str,
    manuscript: Manuscript,
    profile: dict[str, Any],
    issues: list[Issue],
) -> None:
    """Validate an appendix under profile 1.1.0 appendix rules."""

    h1 = [heading for heading in manuscript.headings if heading.level == 1]
    if not h1:
        issues.append(Issue(path, "appendix must start with an H1 heading"))
    else:
        _check_heading(
            path,
            h1[0],
            issues,
            allowed_levels=(1,),
            label="appendix",
        )
        if len(h1) > 1:
            issues.append(
                Issue(
                    f"{path}:{h1[1].line}",
                    f"appendix must contain exactly one H1 heading; found {len(h1)}",
                )
            )

    has_body = bool(
        manuscript.plain_lines
        or manuscript.paragraphs
        or manuscript.callouts
        or manuscript.fence_lines
    )
    if not has_body:
        issues.append(Issue(path, "appendix body must not be empty"))


def _is_appendix_path(path: Path | str) -> bool:
    p = Path(path)
    return "appendices" in p.parts or p.name.startswith("appendix-") or p.name.startswith("appendix_")


def validate_manuscript(
    path: Path, profile: dict[str, Any], mode: str
) -> CheckResult:
    """Validate a manuscript file against the profile's structural rules."""

    label = str(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return CheckResult(label, (Issue(label, f"cannot read manuscript: {exc}"),))

    if not text.strip():
        return CheckResult(label, (Issue(label, "manuscript file is empty"),))

    is_v11 = profile.get("version", "1.0.0") not in ("1.0.0", "0.2.0")
    manuscript = scan(
        text,
        ignore_table_cells=is_v11,
        allow_custom_containers=is_v11,
        allow_fenced_callout_body=is_v11,
    )
    issues: list[Issue] = [
        Issue(f"{path}:{line}", f"malformed manuscript: {message}")
        for line, message in manuscript.malformed
    ]
    if mode == "section-pilot":
        _check_section(label, manuscript, profile, issues)
    elif mode == "appendix":
        if is_v11:
            _check_appendix(label, manuscript, profile, issues)
        else:
            issues.append(Issue(label, f'unsupported mode "{mode}"'))
    elif mode == "chapter":
        if is_v11 and _is_appendix_path(path):
            _check_appendix(label, manuscript, profile, issues)
        else:
            _check_chapter(label, manuscript, profile, issues)
    else:
        issues.append(Issue(label, f'unsupported mode "{mode}"'))

    return CheckResult(label, tuple(issues))
