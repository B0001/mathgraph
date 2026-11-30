"""Pull the claim structure out of a LaTeX source.

A paper already contains a dependency graph; it is just written in a markup
language rather than stored as one. `\\label` and `\\ref` are the edges, and
theorem environments are the nodes. Recovering that costs almost nothing and
gives the alignment layer something to hang off.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict

THEOREM_LIKE = {
    "theorem", "thm", "lemma", "lem", "proposition", "prop", "corollary",
    "cor", "definition", "defn", "def", "conjecture", "conj", "claim",
    "fact", "remark", "rem", "example", "ex", "observation", "obs",
    "assumption", "hypothesis", "axiom", "notation", "question", "problem",
}

NEWTHM_RE = re.compile(r"\\newtheorem\*?\{(?P<env>[^}]+)\}(?:\[[^\]]*\])?\{(?P<title>[^}]+)\}")
LABEL_RE = re.compile(r"\\label\{([^}]+)\}")
REF_RE = re.compile(r"\\(?:auto|c|C|eq|name|v)?ref\*?\{([^}]+)\}")
CITE_RE = re.compile(r"\\cite[a-zA-Z]*\*?(?:\[[^\]]*\])*\{([^}]+)\}")
SECTION_RE = re.compile(r"\\(?:sub){0,2}section\*?\{([^}]*)\}")
# leanblueprint markup: an explicit, human-authored alignment already present
# in some sources. Treated as ground truth when available, never as a guess.
USES_RE = re.compile(r"\\uses\{([^}]*)\}")
LEAN_RE = re.compile(r"\\lean\{([^}]*)\}")
# \proves{X}: the proof's own statement of what it proves; beats adjacency.
PROVES_RE = re.compile(r"\\proves\{([^}]*)\}")
LEANOK_RE = re.compile(r"\\leanok\b")
# \mathlibok: the author certifies the statement is already in mathlib, so it
# counts as formalized just as \leanok does.
MATHLIBOK_RE = re.compile(r"\\mathlibok\b")
# Macros whose arguments are not statement prose (GitHub issue numbers, proof
# targets, links, footnotes): dropped together with their arguments, where the
# generic rule below would drop only the name and leak the argument into text.
# name -> number of mandatory {...} arguments (\footnote[n] also takes [..]).
DROP_WITH_ARGS = {"discussion": 1, "proves": 1, "notready": 0, "url": 1,
                  "href": 2, "footnote": 1}
_DROP_RE = re.compile(r"\\(" + "|".join(DROP_WITH_ARGS) + r")(?![a-zA-Z@])\*?")


@dataclass
class Block:
    id: str
    env: str
    kind: str                     # theorem | definition | proof | other
    title: str = ""
    label: str = ""               # the label that names the block (its id), or ""
    labels: list = field(default_factory=list)  # every \label this block owns, innermost wins
    text: str = ""
    refs: list = field(default_factory=list)
    cites: list = field(default_factory=list)
    section: str = ""
    line: int = 0
    proof_of: str = ""
    proof_of_source: str = ""     # proves | title | adjacent: how proof_of was found
    math: list = field(default_factory=list)   # raw math segments, verbatim
    uses: list = field(default_factory=list)
    declared_lean: list = field(default_factory=list)
    lean_ok: bool = False
    in_mathlib: bool = False      # \mathlibok
    file: str = ""                # set by read_project; `line` is within it

    def to_json(self) -> dict:
        return asdict(self)


def _strip_comments(src: str) -> str:
    out = []
    for line in src.splitlines():
        i, esc = 0, False
        cut = len(line)
        while i < len(line):
            c = line[i]
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == "%":
                cut = i
                break
            i += 1
        out.append(line[:cut])
    return "\n".join(out)


MATH_PATTERNS = [
    re.compile(r"\\\[(.*?)\\\]", re.S),
    re.compile(r"\$\$(.*?)\$\$", re.S),
    re.compile(r"\$([^$]*)\$"),
    re.compile(r"\\begin\{(?:equation|align|gather|multline)\*?\}(.*?)"
               r"\\end\{(?:equation|align|gather|multline)\*?\}", re.S),
]


# Labels inside these name an equation or a nested statement, never the block
# that contains them, so they cannot be its id.
MATH_ENVS = {"equation", "align", "alignat", "gather", "multline", "flalign",
             "eqnarray", "subequations", "split", "aligned", "gathered", "cases"}


def _match_end(src: str, env: str, pos: int):
    """The `\\end{env}` closing a `\\begin{env}` that ends at `pos`, counting
    nested `\\begin{env}`s (starred or not) so an inner proof does not close
    the outer one. None if unbalanced."""
    tok = re.compile(r"\\(begin|end)\{" + re.escape(env) + r"\*?\}")
    depth = 1
    for t in tok.finditer(src, pos):
        depth += 1 if t.group(1) == "begin" else -1
        if depth == 0:
            return t
    return None


def _mask_nested(body: str, envs: set) -> str:
    """`body` with every nested environment named in `envs` blanked out."""
    out, keep, i = [], 0, 0
    beg = re.compile(r"\\begin\{([^}]+?)\*?\}")
    while (m := beg.search(body, i)):
        if m.group(1) not in envs:
            i = m.end()
            continue
        out.append(body[keep:m.start()])
        e = _match_end(body, m.group(1), m.end())
        if not e:
            return " ".join(out)
        keep = i = e.end()
    out.append(body[keep:])
    return " ".join(out)


def extract_math(text: str) -> list[str]:
    out = []
    for pat in MATH_PATTERNS:
        out.extend(m.strip() for m in pat.findall(text) if m.strip())
    return out


def _flatten_math(text: str) -> str:
    """Replace math with a placeholder token in the prose view; the raw
    segments are kept separately on the block for formula-aware consumers."""
    for pat in MATH_PATTERNS:
        text = pat.sub(" MATH ", text)
    return text


def _skip_group(text: str, i: int, open_: str, close: str) -> int:
    """Index just past the balanced `open_`...`close` group starting at `i`
    (after whitespace), or `i` unchanged if there is none there."""
    j = i
    while j < len(text) and text[j] in " \t\n":
        j += 1
    if j >= len(text) or text[j] != open_:
        return i
    depth = 0
    while j < len(text):
        c = text[j]
        if c == "\\":
            j += 2
            continue
        depth += (c == open_) - (c == close)
        j += 1
        if depth == 0:
            return j
    return len(text)            # unbalanced: drop to the end rather than leak


def _drop_macros(text: str) -> str:
    out, pos = [], 0
    for m in _DROP_RE.finditer(text):
        if m.start() < pos:     # inside an argument already dropped
            continue
        out.append(text[pos:m.start()])
        j = m.end()
        if m.group(1) == "footnote":
            j = _skip_group(text, j, "[", "]")
        for _ in range(DROP_WITH_ARGS[m.group(1)]):
            j = _skip_group(text, j, "{", "}")
        out.append(" ")
        pos = j
    out.append(text[pos:])
    return "".join(out)


def _clean(text: str) -> str:
    text = _drop_macros(text)
    text = _flatten_math(text)
    text = LABEL_RE.sub(" ", text)
    text = CITE_RE.sub(" ", text)
    text = REF_RE.sub(" REF ", text)
    text = USES_RE.sub(" ", text)
    text = LEAN_RE.sub(" ", text)
    text = re.sub(r"\\(?:emph|textit|textbf|texttt|mathrm|text)\{([^}]*)\}", r"\1", text)
    text = re.sub(r"\\[a-zA-Z@]+\*?", " ", text)
    text = re.sub(r"[{}~\\]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def parse(src: str, envs: dict | None = None, start: int = 0) -> list[Block]:
    """Blocks of one source. `envs` adds \\newtheorem environments declared in
    another file of the same paper; unlabelled ids count on from `start`."""
    src = _strip_comments(src)

    envs = dict(envs or {})
    for m in NEWTHM_RE.finditer(src):
        envs[m.group("env").strip()] = m.group("title").strip()
    known = set(envs) | THEOREM_LIKE | {"proof"}

    line_of = [0] * (len(src) + 1)
    ln = 1
    for i, ch in enumerate(src):
        line_of[i] = ln
        if ch == "\n":
            ln += 1
    line_of[len(src)] = ln

    # section context
    sections = [(m.start(), _clean(m.group(1))) for m in SECTION_RE.finditer(src)]

    def section_at(pos: int) -> str:
        cur = ""
        for p, name in sections:
            if p <= pos:
                cur = name
            else:
                break
        return cur

    blocks: list[Block] = []
    pat = re.compile(r"\\begin\{(" + "|".join(sorted(map(re.escape, known), key=len, reverse=True)) + r")\*?\}")
    n = start
    last_theorem: str | None = None

    spans: list[tuple[int, int]] = []

    for m in pat.finditer(src):
        env = m.group(1)
        e = _match_end(src, env, m.end())
        if not e:
            continue
        body = src[m.end(): e.start()]

        title, raw_title = "", ""
        b = body.lstrip()
        if b.startswith("["):
            depth, j = 0, 0
            for j, ch in enumerate(b):
                depth += (ch == "[") - (ch == "]")
                if depth == 0:
                    break
            raw_title = b[1:j]
            title = _clean(raw_title)
            body = b[j + 1:]

        own = _mask_nested(body, known | MATH_ENVS)
        labels = LABEL_RE.findall(own)
        n += 1
        if env == "proof":
            kind = "proof"
        elif env.lower().startswith(("def", "notation")) or envs.get(env, "").lower().startswith(("definition", "notation")):
            kind = "definition"
        else:
            kind = "theorem"

        bid = labels[0] if labels else f"{env}:{n}"
        blk = Block(
            id=bid, env=env, kind=kind, title=title,
            label=labels[0] if labels else "",
            text=_clean(body),
            refs=sorted(set(r.strip() for grp in REF_RE.findall(raw_title + " " + body)
                            for r in grp.split(",") if r.strip())),
            cites=sorted(set(c.strip() for grp in CITE_RE.findall(body)
                             for c in grp.split(","))),
            section=section_at(m.start()),
            line=line_of[m.start()],
            math=extract_math(body),
            uses=sorted({u.strip() for grp in USES_RE.findall(body)
                         for u in grp.split(",") if u.strip()}),
            declared_lean=sorted({u.strip() for grp in LEAN_RE.findall(body)
                                  for u in grp.split(",") if u.strip()}),
            lean_ok=bool(LEANOK_RE.search(body)),
            in_mathlib=bool(MATHLIBOK_RE.search(body)),
        )
        if kind == "proof":
            # deferred proofs are common: an explicit \proves{X}, then a
            # single ref in "[Proof of \Cref{X}]", and only then adjacency
            proves = [t.strip() for grp in PROVES_RE.findall(own)
                      for t in grp.split(",") if t.strip()]
            in_title = sorted({r.strip() for grp in REF_RE.findall(raw_title)
                               for r in grp.split(",") if r.strip()})
            if proves:
                blk.proof_of, blk.proof_of_source = proves[0], "proves"
            elif len(in_title) == 1:
                blk.proof_of, blk.proof_of_source = in_title[0], "title"
            elif last_theorem:
                blk.proof_of, blk.proof_of_source = last_theorem, "adjacent"
        if kind in ("theorem", "definition"):
            last_theorem = bid
        blocks.append(blk)
        spans.append((m.start(), e.end()))

    # every \label belongs to the innermost block around it; blocks start in
    # order, so the last enclosing one is the innermost
    for lm in LABEL_RE.finditer(src):
        owner = None
        for k, (a, z) in enumerate(spans):
            if a > lm.start():
                break
            if lm.start() < z:
                owner = k
        if owner is not None and lm.group(1) not in blocks[owner].labels:
            blocks[owner].labels.append(lm.group(1))

    # a \proves or title target is a label; name the block that owns it when
    # that block is in this source (a secondary label is not the block's id).
    # Targets in another file stay as written; graph.build_graph resolves them.
    # FLT has a \proves{} naming its statement's \lean declaration rather than
    # its label, so a \lean name is the fallback.
    owner_of = {}
    for b in blocks:
        for lab in b.labels:
            owner_of.setdefault(lab, b.id)
    for b in blocks:
        if b.kind != "proof":
            for decl in b.declared_lean:
                owner_of.setdefault(decl, b.id)
    for b in blocks:
        if b.proof_of_source in ("proves", "title"):
            b.proof_of = owner_of.get(b.proof_of, b.proof_of)

    return blocks


def read_project(paths: list[str]) -> list[Block]:
    """A multi-file paper in the order given (arXiv sources are usually a main
    file plus \\input sections). A \\newtheorem in any file applies in all of
    them, and unlabelled ids count across files, so `proof:5` names one proof.
    Each file is still parsed on its own: the order given is usually a shell
    glob, not the \\input order, so no section, open proof or unclosed
    environment may run on into the next file."""
    srcs = []
    for p in paths:
        with open(p, "r", encoding="utf-8", errors="replace") as fh:
            srcs.append((p, fh.read()))
    envs = {m.group("env").strip(): m.group("title").strip()
            for _, s in srcs for m in NEWTHM_RE.finditer(_strip_comments(s))}
    out: list[Block] = []
    for p, s in srcs:
        for b in parse(s, envs, start=len(out)):
            b.file = p
            out.append(b)
    return out
