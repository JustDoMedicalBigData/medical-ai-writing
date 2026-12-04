#!/usr/bin/env python3
"""Deterministic LaTeX manuscript consistency audit.

This tool is intentionally regex-based and dependency-free. It does not try to
parse LaTeX semantically; it catches the classes of errors that repeatedly break
medical-AI manuscripts: undefined references, missing citations, inconsistent
abbreviations/units, unescaped percent signs, dimension notation, duplicate
labels, missing figures, and leftover TODO markers.

Usage:
    python tools/latex_audit.py --root paper/
    python tools/latex_audit.py --root paper/ --json
    python tools/latex_audit.py --root paper/ --report wiki/outputs/latex-audit.md
    python tools/latex_audit.py --root manuscript.tex --fail-on warning
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Iterable, Optional

SEVERITY_ORDER = {"error": 0, "warning": 1, "info": 2}

DEFAULT_ACRONYM_WHITELIST = {
    "AI", "API", "BRATS", "CNN", "CPU", "CT", "CV", "CVPR", "DDM", "DDPM",
    "DL", "EMA", "FID", "FLAIR", "GAN", "GB", "GNN", "GPU", "GPT", "HU",
    "ICLR", "ICML", "IEEE", "ISBI", "IXI", "LLM", "LoRA", "LPIPS", "LSTM",
    "MB", "MICCAI", "ML", "MLP", "MRI", "NLP", "NeurIPS", "NVIDIA", "OOD", "PD",
    "PET", "PSNR", "RGB", "RL", "RNN", "ROI", "SOTA", "SNR", "SSIM",
    "T1", "T2", "T1CE", "TMI", "VAE",
}

# Protocol IDs, ablation IDs, hardware model numbers (A9, RQ1, A40, K4, L1).
# These are identifiers, not natural-language acronyms, so the abbreviation
# checks must not demand a parenthetical expansion for them.
IDENTIFIER_ACRONYM_RE = re.compile(r"^[A-Z]{1,3}\d+$")

STOPWORD_ACRONYMS = {
    "A", "AN", "AND", "ARE", "AS", "AT", "BE", "BUT", "BY", "CAN", "DO",
    "FOR", "FROM", "IF", "IN", "IS", "IT", "NO", "NOT", "OF", "ON", "OR",
    "OUR", "SO", "THAT", "THE", "THIS", "TO", "UP", "US", "USE", "WE",
    "WITH", "YOU", "ALL", "ANY", "HAS", "HAVE", "HIS", "HER", "ITS", "MAY",
    "NEW", "ONE", "OUT", "SEE", "TWO", "VIA", "WAS", "WHO", "WHY", "FIG",
    "TABLE", "SECTION", "ALG", "EQ", "II", "III", "IV", "VI", "VII",
    "VIII", "IX", "XI", "XII", "XIII", "XIV", "XV", "TODO", "FIXME",
    "XXX", "UNCONFIRMED",
}

LABEL_RE = re.compile(r"\\label\s*\{([^}]*)\}")
REF_RE = re.compile(
    r"\\(?:ref|eqref|autoref|cref|Cref|pageref|nameref)\s*\{([^}]*)\}"
)
CITE_RE = re.compile(
    r"\\(?:cite[a-zA-Z]*|nocite)\s*(?:\[[^\]]*\]\s*){0,2}\{([^}]*)\}"
)
GRAPHICS_RE = re.compile(r"\\includegraphics\s*(?:\[[^\]]*\]\s*)?\{([^}]*)\}")
INPUT_RE = re.compile(r"\\(?:input|include)\s*\{([^}]*)\}")
ENV_RE = re.compile(r"\\(begin|end)\s*\{([^}]*)\}")
FLOAT_RE = re.compile(
    r"\\begin\{(figure\*?|table\*?|algorithm\*?)\}(.*?)\\end\{\1\}", re.S
)
MATH_ENV_RE = re.compile(
    r"\\begin\{(equation|align|eqnarray|gather|multline)\*?\}(.*?)\\end\{\1\*?\}",
    re.S,
)
MATH_RE = re.compile(
    r"\$\$.*?\$\$|\$[^$]*\$|\\\[.*?\\\]|\\\(.*?\\\)|" + MATH_ENV_RE.pattern,
    re.S,
)
ACRONYM_RE = re.compile(r"\b[A-Z][A-Z0-9]{1,7}\b")
ACRONYM_DEF_RE = re.compile(
    r"([A-Z][A-Za-z0-9-]*(?:\s+(?:[A-Z][A-Za-z0-9-]*|[a-z]{2,})){0,5})"
    r"\s*\(([A-Z][A-Z0-9]{1,7})\)"
)
BIB_ENTRY_RE = re.compile(r"@\s*(\w+)\s*\{\s*([^,\s]+)\s*,")
URL_RE = re.compile(r"(?:https?://|www\.)\S+")
COMMAND_TOKEN_RE = re.compile(r"\\[a-zA-Z@]+\*?")
MACRO_DEF_RE = re.compile(
    r"\\(?:newcommand|renewcommand|providecommand)\s*\{?\s*\\([A-Za-z@]+)"
)
DEF_RE = re.compile(r"\\def\s*\\([A-Za-z@]+)")
UNIT_RE = re.compile(
    r"(?<![\w.])(\d+(?:\.\d+)?)\s*"
    r"(dB|db|DB|mm|cm|ms|s|sec|seconds?|GB|Gb|MB|Mb|kHz|MHz|Hz|px|voxels?)\b"
)
DIMENSION_RE = re.compile(r"\\mathbb\{R\}\s*\^\s*\{([^}]*)\}")
SYMBOL_STYLE_RE = re.compile(
    r"\\(mathbf|boldsymbol|bm|mathcal|mathbb|mathrm|mathit|mathsf|mathtt|hat|tilde|bar|vec)"
    r"\s*\{\s*([A-Za-z])\s*\}"
)

VARIANT_GROUPS: dict[str, list[str]] = {
    "MRI": ["MRI", r"M\.R\.I\.", "Mri"],
    "CT": ["CT", r"C\.T\.", "Ct"],
    "FLAIR": ["FLAIR", "Flair"],
    "PSNR": ["PSNR", "Psnr", "psnr"],
    "SSIM": ["SSIM", "Ssim", "ssim"],
    "FID": ["FID", "Fid", "fid"],
    "GAN": ["GAN", "Gan"],
    "DDM": ["DDM", "Ddm"],
    "DDPM": ["DDPM", "Ddpm"],
    "I2SB": ["I2SB", "I²SB", "I2Sb"],
    "T1w": ["T1w", "T1-w", r"T1-weighted", r"T1 weighted"],
    "T2w": ["T2w", "T2-w", r"T2-weighted", r"T2 weighted"],
    "PDw": ["PDw", "PD-w", r"PD-weighted", r"PD weighted"],
    "dB": ["dB", "db", "DB"],
}

UNIT_VARIANT_GROUPS: dict[str, list[str]] = {
    "time": [r"\d\s*s\b", r"\d\s*sec\b", r"\d\s*seconds?\b"],
    "memory": [r"\d\s*GB\b", r"\d\s*Gb\b", r"\d\s*MB\b", r"\d\s*Mb\b"],
    "percent": [r"\d\s*\\%", r"\d\s*percent\b", r"\d\s*per cent\b"],
    "decibel": [r"\d\s*dB\b", r"\d\s*db\b", r"\d\s*DB\b"],
}


@dataclass
class Finding:
    code: str
    severity: str
    category: str
    file: str
    line: int
    message: str
    evidence: str = ""
    suggestion: str = ""


@dataclass
class Doc:
    path: Path
    rel: str
    raw: str
    text: str
    lines: list[str] = field(init=False)

    def __post_init__(self) -> None:
        self.lines = self.text.splitlines()


def _is_escaped(text: str, index: int) -> bool:
    backslashes = 0
    cursor = index - 1
    while cursor >= 0 and text[cursor] == "\\":
        backslashes += 1
        cursor -= 1
    return backslashes % 2 == 1


def strip_comments(raw: str) -> str:
    """Blank LaTeX comments but preserve offsets and line numbers."""
    chars = list(raw)
    cursor = 0
    length = len(raw)
    while cursor < length:
        if raw.startswith("\\begin{comment}", cursor):
            end = raw.find("\\end{comment}", cursor)
            if end == -1:
                stop = length
            else:
                stop = end + len("\\end{comment}")
            for index in range(cursor, stop):
                if chars[index] != "\n":
                    chars[index] = " "
            cursor = stop
            continue
        if raw[cursor] == "%" and not _is_escaped(raw, cursor):
            stop = raw.find("\n", cursor)
            if stop == -1:
                stop = length
            for index in range(cursor, stop):
                chars[index] = " "
            cursor = stop
            continue
        cursor += 1
    return "".join(chars)


def line_of(text: str, position: int) -> int:
    return text.count("\n", 0, position) + 1


def _blank_spans(text: str, spans: Iterable[tuple[int, int]]) -> str:
    chars = list(text)
    for start, stop in spans:
        for index in range(start, min(stop, len(chars))):
            if chars[index] != "\n":
                chars[index] = " "
    return "".join(chars)


def _split_keys(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _snippet(text: str, start: int, stop: int, limit: int = 180) -> str:
    raw = " ".join(text[start:stop].split())
    return raw if len(raw) <= limit else raw[: limit - 3] + "..."


def load_docs(root: Path, ignore: Iterable[str] = ()) -> list[Doc]:
    root = root.resolve()
    if root.is_dir():
        candidates = sorted(root.rglob("*.tex"))
        base = root
    else:
        candidates = [root]
        base = root.parent
    docs: list[Doc] = []
    for path in candidates:
        rel_path = path.relative_to(base) if path.is_relative_to(base) else Path(path.name)
        if any(part.startswith(".") for part in rel_path.parts):
            continue
        rel = str(rel_path)
        if any(fnmatch.fnmatch(rel, pattern) for pattern in ignore):
            continue
        raw = path.read_text(encoding="utf-8", errors="replace")
        docs.append(Doc(path=path, rel=rel, raw=raw, text=strip_comments(raw)))
    return docs


def load_bib(root: Path) -> tuple[dict[str, tuple[str, int]], list[str]]:
    root = root.resolve()
    base = root if root.is_dir() else root.parent
    entries: dict[str, tuple[str, int]] = {}
    order: list[str] = []
    for path in sorted(base.rglob("*.bib")):
        rel_path = path.relative_to(base) if path.is_relative_to(base) else Path(path.name)
        if any(part.startswith(".") for part in rel_path.parts):
            continue
        rel = str(rel_path)
        text = path.read_text(encoding="utf-8", errors="replace")
        for match in BIB_ENTRY_RE.finditer(text):
            kind = match.group(1).lower()
            if kind in {"string", "comment", "preamble"}:
                continue
            key = match.group(2).strip()
            if key and key not in entries:
                entries[key] = (rel, line_of(text, match.start()))
                order.append(key)
    return entries, order


def _prose_view(doc: Doc) -> str:
    spans: list[tuple[int, int]] = []
    for regex in (CITE_RE, MATH_RE, URL_RE, REF_RE, LABEL_RE, GRAPHICS_RE, INPUT_RE):
        spans.extend((match.start(), match.end()) for match in regex.finditer(doc.text))
    spans.extend((match.start(), match.end()) for match in COMMAND_TOKEN_RE.finditer(doc.text))
    return _blank_spans(doc.text, spans)


def _graphics_candidates(doc: Doc, target: str, root: Path) -> list[Path]:
    target = target.strip()
    if not target:
        return []
    paths = [doc.path.parent / target, root / target, root / "figures" / target]
    suffixes = [""] if Path(target).suffix else ["", ".pdf", ".png", ".jpg", ".jpeg", ".eps"]
    candidates: list[Path] = []
    for base in paths:
        for suffix in suffixes:
            candidates.append(Path(str(base) + suffix))
    return candidates


def _input_candidates(doc: Doc, target: str, root: Path) -> list[Path]:
    target = target.strip()
    if not target:
        return []
    suffixes = [""] if Path(target).suffix else ["", ".tex"]
    candidates: list[Path] = []
    for base in (doc.path.parent / target, root / target):
        for suffix in suffixes:
            candidates.append(Path(str(base) + suffix))
    return candidates


def _normalize_phrase(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().lower())


def _resolve_existing(candidates: Iterable[Path]) -> Optional[Path]:
    for candidate in candidates:
        if candidate.exists():
            return candidate.resolve()
    return None


def _filter_reachable(docs: list[Doc], entry: Path, root: Path) -> list[Doc]:
    """Keep only docs reachable from the entry file via \\input / \\include."""
    by_path = {doc.path.resolve(): doc for doc in docs}
    entry_path = entry if entry.is_absolute() else root / entry
    if not entry_path.exists():
        return docs
    start = by_path.get(entry_path.resolve())
    if start is None:
        return docs
    reachable: dict[Path, Doc] = {start.path.resolve(): start}
    queue = [start]
    while queue:
        doc = queue.pop()
        for match in INPUT_RE.finditer(doc.text):
            target = match.group(1).strip()
            resolved = _resolve_existing(_input_candidates(doc, target, root))
            if resolved is None or resolved in reachable:
                continue
            child = by_path.get(resolved)
            if child is not None:
                reachable[resolved] = child
                queue.append(child)
    return [doc for doc in docs if doc.path.resolve() in reachable]


def audit(root: Path, acronym_whitelist: Optional[set[str]] = None,
          ignore: Iterable[str] = (), main_file: Optional[Path] = None) -> dict:
    whitelist = set(DEFAULT_ACRONYM_WHITELIST)
    if acronym_whitelist:
        whitelist |= {item.upper() for item in acronym_whitelist}
    root = root.resolve()
    docs = load_docs(root, ignore)
    if main_file is not None:
        docs = _filter_reachable(docs, main_file, root)
    findings: list[Finding] = []

    def add(code: str, severity: str, category: str, doc: Optional[Doc], line: int,
            message: str, evidence: str = "", suggestion: str = "",
            file: Optional[str] = None) -> None:
        filename = file or (doc.rel if doc is not None else "")
        findings.append(Finding(code, severity, category, filename, line,
                                message, evidence, suggestion))

    if not docs:
        return {
            "root": str(root),
            "file_count": 0,
            "summary": {"errors": 0, "warnings": 0, "infos": 0},
            "findings": [],
            "warning": "No .tex files found.",
        }

    bib_entries, bib_order = load_bib(root)
    labels: dict[str, list[tuple[Doc, int]]] = defaultdict(list)
    refs: list[tuple[Doc, int, str, str]] = []
    cites: list[tuple[Doc, int, str]] = []
    eq_labels: set[str] = set()
    macro_defs: dict[str, list[tuple[Doc, int]]] = defaultdict(list)

    for doc in docs:
        for match in LABEL_RE.finditer(doc.text):
            key = match.group(1).strip()
            if not key:
                add("LBL001", "error", "labels", doc, line_of(doc.text, match.start()),
                    "Empty \\label{} key.", _snippet(doc.text, match.start(), match.end()),
                    "Remove the label or give it a unique key.")
                continue
            labels[key].append((doc, line_of(doc.text, match.start())))
        for match in REF_RE.finditer(doc.text):
            line = line_of(doc.text, match.start())
            command = match.group(0).split("{", 1)[0].strip()
            for key in _split_keys(match.group(1)):
                refs.append((doc, line, key, command))
        for match in CITE_RE.finditer(doc.text):
            line = line_of(doc.text, match.start())
            keys = _split_keys(match.group(1))
            if not keys:
                add("CITE003", "warning", "citations", doc, line,
                    "Empty citation key.", _snippet(doc.text, match.start(), match.end()),
                    "Remove the command or provide a citation key.")
            for key in keys:
                if key != "*":
                    cites.append((doc, line, key))
        for match in MATH_ENV_RE.finditer(doc.text):
            for label_match in LABEL_RE.finditer(match.group(2)):
                eq_labels.add(label_match.group(1).strip())
        for match in MACRO_DEF_RE.finditer(doc.text):
            macro_defs[match.group(1)].append((doc, line_of(doc.text, match.start())))
        for match in DEF_RE.finditer(doc.text):
            macro_defs[match.group(1)].append((doc, line_of(doc.text, match.start())))

    # Duplicate / undefined / unused labels and refs.
    for key, locations in labels.items():
        if len(locations) > 1:
            first = locations[0]
            add("LBL002", "error", "labels", first[0], first[1],
                f"Duplicate label `{key}` ({len(locations)} definitions).",
                ", ".join(f"{doc.rel}:{line}" for doc, line in locations),
                "Keep one definition and update all references.")
    for doc, line, key, command in refs:
        if key not in labels:
            add("REF001", "error", "references", doc, line,
                f"Undefined reference `{key}` from `{command}`.",
                suggestion="Define the label or fix the reference key.")
        elif command == "\\eqref" and key not in eq_labels:
            add("REF002", "warning", "references", doc, line,
                f"`\\eqref{{{key}}}` does not point to a numbered equation.",
                suggestion="Use \\ref or move the label into an equation environment.")
    referenced = {key for _, _, key, _ in refs}
    for key, locations in labels.items():
        if key in referenced:
            continue
        if key.startswith(("fig:", "tab:", "eq:", "alg:")):
            doc, line = locations[0]
            add("REF003", "warning", "references", doc, line,
                f"Label `{key}` is never referenced.",
                suggestion="Reference the float/equation or remove the label.")

    # Citations.
    nocite_all = any(key == "*" for _, _, key in cites)
    cited_keys = {key for _, _, key in cites if key != "*"}
    if bib_entries:
        for doc, line, key in cites:
            if key != "*" and key not in bib_entries:
                add("CITE001", "error", "citations", doc, line,
                    f"Citation key `{key}` is missing from the .bib files.",
                    suggestion="Add the BibTeX entry or fix the key.")
        if not nocite_all:
            for key in bib_order:
                if key not in cited_keys:
                    rel, line = bib_entries[key]
                    add("CITE002", "info", "citations", None, line,
                        f"BibTeX entry `{key}` is never cited.",
                        evidence=f"{rel}:{line}",
                        suggestion="Cite it or remove it from the bibliography.",
                        file=rel)
    elif cites:
        doc, line, _ = cites[0]
        add("CITE004", "warning", "citations", doc, line,
            "Citations were found but no .bib file was located.",
            suggestion="Point --root at the manuscript directory or add the .bib file.")

    # Inputs, graphics, environments, floats.
    for doc in docs:
        for match in INPUT_RE.finditer(doc.text):
            target = match.group(1).strip()
            if target and not any(path.exists() for path in _input_candidates(doc, target, root)):
                add("FILE001", "error", "files", doc, line_of(doc.text, match.start()),
                    f"\\input/\\include target `{target}` was not found.",
                    suggestion="Fix the path or add the missing file.")
        for match in GRAPHICS_RE.finditer(doc.text):
            target = match.group(1).strip()
            if target and not any(path.exists() for path in _graphics_candidates(doc, target, root)):
                add("FILE002", "error", "files", doc, line_of(doc.text, match.start()),
                    f"\\includegraphics target `{target}` was not found.",
                    suggestion="Check the figure path/extension.")

        stack: list[tuple[str, int]] = []
        for match in ENV_RE.finditer(doc.text):
            action, name = match.group(1), match.group(2).strip()
            line = line_of(doc.text, match.start())
            if action == "begin":
                stack.append((name, line))
            else:
                if not stack:
                    add("ENV001", "error", "structure", doc, line,
                        f"\\end{{{name}}} without a matching \\begin.")
                elif stack[-1][0] == name:
                    stack.pop()
                else:
                    open_names = [open_name for open_name, _ in stack]
                    if name in open_names:
                        index = len(stack) - 1 - open_names[::-1].index(name)
                        for open_name, open_line in stack[index + 1:]:
                            add("ENV003", "error", "structure", doc, open_line,
                                f"Unclosed environment `{open_name}` before \\end{{{name}}}.")
                        stack = stack[:index]
                    else:
                        open_name, open_line = stack[-1]
                        add("ENV002", "error", "structure", doc, line,
                            f"Environment mismatch: expected \\end{{{open_name}}}, found \\end{{{name}}}.",
                            evidence=f"opened at {doc.rel}:{open_line}")
        for name, line in stack:
            add("ENV003", "error", "structure", doc, line,
                f"Unclosed environment `{name}`.")

        for match in FLOAT_RE.finditer(doc.text):
            env, body = match.group(1), match.group(2)
            line = line_of(doc.text, match.start())
            has_label = LABEL_RE.search(body) is not None
            has_caption = re.search(r"\\caption\s*(?:\[[^\]]*\]\s*)?\{", body) is not None
            if not has_caption:
                add("FLOAT001", "warning", "floats", doc, line,
                    f"`{env}` environment has no \\caption.",
                    suggestion="Add a caption or remove the float.")
            if not has_label:
                add("FLOAT002", "warning", "floats", doc, line,
                    f"`{env}` environment has no \\label.",
                    suggestion="Add a label and reference the float in the text.")

    # Leftover markers.
    for doc in docs:
        for pattern, code, severity, message, suggestion in [
            (r"\[UNCONFIRMED\]", "TODO001", "error",
             "[UNCONFIRMED] marker remains in the manuscript.",
             "Resolve the citation/claim or remove the marker before submission."),
            (r"\bTODO\b", "TODO002", "warning", "TODO marker remains.",
             "Resolve or convert to an explicit action item."),
            (r"\bFIXME\b", "TODO003", "warning", "FIXME marker remains.",
             "Resolve before submission."),
            (r"\\todo\s*\{", "TODO004", "warning", "\\todo{} marker remains.",
             "Resolve before submission."),
        ]:
            for match in re.finditer(pattern, doc.text):
                add(code, severity, "todos", doc, line_of(doc.text, match.start()),
                    message, _snippet(doc.text, match.start(), match.end()),
                    suggestion)

    # Abbreviations, variants, units.
    all_prose: list[tuple[Doc, str]] = [(doc, _prose_view(doc)) for doc in docs]
    acronym_occurrences: dict[str, list[tuple[Doc, int, int]]] = defaultdict(list)
    definitions: dict[str, list[tuple[Doc, int, str]]] = defaultdict(list)
    definition_positions: dict[str, set[tuple[str, int]]] = defaultdict(set)
    for doc, prose in all_prose:
        for match in ACRONYM_RE.finditer(prose):
            token = match.group(0)
            if (
                token in STOPWORD_ACRONYMS
                or token in whitelist
                or IDENTIFIER_ACRONYM_RE.match(token)
            ):
                continue
            acronym_occurrences[token].append((doc, match.start(), line_of(prose, match.start())))
        for match in ACRONYM_DEF_RE.finditer(prose):
            full, acronym = match.group(1), match.group(2)
            if (
                acronym in whitelist
                or acronym in STOPWORD_ACRONYMS
                or IDENTIFIER_ACRONYM_RE.match(acronym)
            ):
                continue
            definitions[acronym].append((doc, line_of(prose, match.start()), full))
            definition_positions[acronym].add((doc.rel, line_of(prose, match.start())))
    for acronym, occurrences in acronym_occurrences.items():
        defs = definitions.get(acronym, [])
        first_doc, first_pos, first_line = occurrences[0]
        if not defs:
            add("ABBR001", "warning", "abbreviations", first_doc, first_line,
                f"Acronym `{acronym}` is used but never defined.",
                evidence=f"{len(occurrences)} occurrence(s), first at {first_doc.rel}:{first_line}",
                suggestion=f"Define it as `Full Name ({acronym})` at first use.")
            continue
        first_def = min(defs, key=lambda item: (item[0].rel, item[1]))
        if (first_doc.rel, first_line) != (first_def[0].rel, first_def[1]):
            if (first_doc.rel, first_line) < (first_def[0].rel, first_def[1]):
                add("ABBR002", "warning", "abbreviations", first_doc, first_line,
                    f"Acronym `{acronym}` is used before its definition.",
                    evidence=f"defined at {first_def[0].rel}:{first_def[1]}",
                    suggestion="Move the definition to the first use.")
        expansions = {_normalize_phrase(full) for _, _, full in defs}
        if len(expansions) > 1:
            add("ABBR003", "warning", "abbreviations", first_def[0], first_def[1],
                f"Acronym `{acronym}` has {len(expansions)} different expansions.",
                evidence="; ".join(sorted(expansions)),
                suggestion="Keep one expansion.")
        elif len(occurrences) <= len(defs):
            add("ABBR004", "info", "abbreviations", first_def[0], first_def[1],
                f"Acronym `{acronym}` is defined but never used elsewhere.",
                suggestion="Remove the definition or use the acronym.")

    for canonical, variants in VARIANT_GROUPS.items():
        counts: list[tuple[str, int]] = []
        for variant in variants:
            pattern = re.compile(rf"(?<![\w-]){variant}(?![\w-])")
            count = sum(len(pattern.findall(prose)) for _, prose in all_prose)
            if count:
                counts.append((variant, count))
        if len(counts) > 1:
            doc = docs[0]
            add("TERM001", "warning", "terminology", doc, 1,
                f"Inconsistent variants for `{canonical}`.",
                evidence="; ".join(f"{variant}: {count}" for variant, count in counts),
                suggestion="Pick one spelling and use it consistently.")

    for doc in docs:
        for line_number, line_text in enumerate(doc.raw.splitlines(), start=1):
            if "\\url" in line_text or "\\href" in line_text:
                continue
            first_percent = next(
                (index for index, char in enumerate(line_text)
                 if char == "%" and not _is_escaped(line_text, index)),
                None,
            )
            if first_percent is None:
                continue
            for match in re.finditer(r"(?<=\d)\s*%", line_text):
                percent_index = line_text.find("%", match.start())
                if percent_index == first_percent:
                    add("UNIT001", "error", "units", doc, line_number,
                        "Unescaped `%` after a number starts a LaTeX comment; use `\\%`.",
                        _snippet(line_text, max(0, percent_index - 30), percent_index + 1),
                        "Escape the percent sign.")
                    break
    for name, patterns in UNIT_VARIANT_GROUPS.items():
        counts: list[tuple[str, int]] = []
        first_location: Optional[tuple[Doc, int]] = None
        for pattern in patterns:
            regex = re.compile(pattern)
            count = 0
            for doc in docs:
                for match in regex.finditer(doc.text):
                    count += 1
                    if first_location is None:
                        first_location = (doc, line_of(doc.text, match.start()))
            if count:
                counts.append((pattern, count))
        if len(counts) > 1 and first_location is not None:
            location_doc, location_line = first_location
            add("UNIT002", "warning", "units", location_doc, location_line,
                f"Inconsistent unit forms for `{name}`.",
                evidence="; ".join(f"{pattern}: {count}" for pattern, count in counts),
                suggestion="Standardize the unit notation.")

    # Math notation.
    symbol_styles: dict[str, set[str]] = defaultdict(set)
    style_locations: dict[tuple[str, str], list[tuple[Doc, int]]] = defaultdict(list)
    for doc in docs:
        for match in MATH_RE.finditer(doc.text):
            snippet = match.group(0)
            line = line_of(doc.text, match.start())
            for dim in DIMENSION_RE.finditer(snippet):
                inner = dim.group(1)
                if "\\times" not in inner and re.search(r"[A-Za-z0-9]\s*x\s*[A-Za-z0-9]", inner):
                    add("MATH001", "warning", "math", doc, line,
                        "Dimension expression uses `x` instead of `\\times`.",
                        evidence=_snippet(inner, 0, len(inner)),
                        suggestion="Write `H \\times W`.")
            for style_match in SYMBOL_STYLE_RE.finditer(snippet):
                style, base = style_match.group(1), style_match.group(2)
                symbol_styles[base].add(style)
                style_locations[(base, style)].append((doc, line))
    for base, styles in symbol_styles.items():
        bold = styles & {"mathbf", "boldsymbol", "bm"}
        if len(bold) > 1:
            locations = [loc for style in bold for loc in style_locations[(base, style)]]
            doc, line = locations[0]
            add("MATH002", "warning", "math", doc, line,
                f"Symbol `{base}` uses multiple bold styles: {', '.join(sorted(bold))}.",
                evidence="; ".join(f"{style}: {len(style_locations[(base, style)])}" for style in sorted(bold)),
                suggestion="Pick one bold macro for vectors/matrices.")
        accents = styles & {"hat", "tilde", "bar", "vec"}
        if len(accents) > 1:
            locations = [loc for style in accents for loc in style_locations[(base, style)]]
            doc, line = locations[0]
            add("MATH003", "warning", "math", doc, line,
                f"Symbol `{base}` uses multiple accents: {', '.join(sorted(accents))}.",
                evidence="; ".join(f"{style}: {len(style_locations[(base, style)])}" for style in sorted(accents)),
                suggestion="Use one accent consistently or rename the symbols.")

    # Macro definitions.
    all_text = "\n".join(doc.text for doc in docs)
    for name, locations in macro_defs.items():
        if len(locations) > 1:
            doc, line = locations[0]
            add("MACRO001", "warning", "macros", doc, line,
                f"Macro `\\{name}` is defined {len(locations)} times.",
                evidence=", ".join(f"{d.rel}:{l}" for d, l in locations),
                suggestion="Keep one definition.")
        uses = len(re.findall(rf"\\{re.escape(name)}\b", all_text))
        if uses <= len(locations) and len(locations) == 1:
            doc, line = locations[0]
            add("MACRO002", "info", "macros", doc, line,
                f"Macro `\\{name}` is defined but never used.",
                suggestion="Remove it or use it.")

    findings.sort(key=lambda item: (
        SEVERITY_ORDER.get(item.severity, 9), item.category, item.file, item.line, item.code
    ))
    counts = Counter(item.severity for item in findings)
    return {
        "root": str(root),
        "file_count": len(docs),
        "summary": {
            "errors": counts.get("error", 0),
            "warnings": counts.get("warning", 0),
            "infos": counts.get("info", 0),
        },
        "findings": [asdict(item) for item in findings],
    }


def to_markdown(result: dict) -> str:
    summary = result["summary"]
    lines = [
        "# LaTeX Audit Report",
        "",
        f"- Root: `{result['root']}`",
        f"- Files: {result['file_count']}",
        f"- Findings: **{summary['errors']} errors**, "
        f"**{summary['warnings']} warnings**, **{summary['infos']} info**",
        "",
    ]
    if result.get("warning"):
        lines.extend([f"> {result['warning']}", ""])
    for severity, title in [("error", "Errors"), ("warning", "Warnings"), ("info", "Info")]:
        items = [item for item in result["findings"] if item["severity"] == severity]
        if not items:
            continue
        lines.append(f"## {title}")
        lines.append("")
        for item in items:
            lines.append(f"- **[{item['code']}]** `{item['file']}:{item['line']}` — {item['message']}")
            if item.get("evidence"):
                lines.append(f"  - evidence: `{item['evidence']}`")
            if item.get("suggestion"):
                lines.append(f"  - fix: {item['suggestion']}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Deterministic LaTeX manuscript consistency audit."
    )
    parser.add_argument("--root", default="paper", help="LaTeX file or directory (default: paper/)")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    parser.add_argument("--report", help="Write a Markdown report to this path")
    parser.add_argument(
        "--fail-on", choices=["error", "warning", "info", "none"], default="error",
        help="Exit non-zero when findings at or above this severity exist (default: error)",
    )
    parser.add_argument(
        "--acronym-whitelist", default="",
        help="Comma-separated extra acronyms that do not need definitions",
    )
    parser.add_argument(
        "--ignore", action="append", default=[],
        help="Glob pattern (relative path) to ignore; repeatable",
    )
    parser.add_argument(
        "--main",
        help="Entry .tex file; only audit files reachable via \\input/\\include",
    )
    args = parser.parse_args(argv)

    whitelist = {
        item.strip().upper()
        for item in args.acronym_whitelist.split(",")
        if item.strip()
    }
    result = audit(
        Path(args.root), whitelist, ignore=args.ignore,
        main_file=Path(args.main) if args.main else None,
    )
    markdown = to_markdown(result)

    if args.report:
        report_path = Path(args.report)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(markdown, encoding="utf-8")

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(markdown, end="")

    threshold = {"error": 0, "warning": 1, "info": 2, "none": 99}[args.fail_on]
    worst = min(
        (SEVERITY_ORDER.get(item["severity"], 9) for item in result["findings"]),
        default=99,
    )
    return 1 if worst <= threshold and threshold != 99 else 0


if __name__ == "__main__":
    sys.exit(main())
