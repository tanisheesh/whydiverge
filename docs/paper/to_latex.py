"""Write the LaTeX source of the paper from ``draft.md``.

uv run --no-project --with pypandoc-binary python docs/paper/to_latex.py OUTPUT_FOLDER
"""

import re
import sys
from pathlib import Path

import pypandoc  # type: ignore[import-not-found]  # only needed to convert the paper

HERE = Path(__file__).parent
BLOB = "https://github.com/tanisheesh/whydiverge/blob/main/docs/"
CELL = r">{\raggedright\arraybackslash}p{%s\linewidth}"
COLUMNS = {
    2: "l" + CELL % 0.8,
    3: "lll",
    4: CELL % 0.22 * 4,
    5: CELL % 0.23 + CELL % 0.16 * 4,
    6: CELL % 0.2 + CELL % 0.13 * 5,
}
PREAMBLE = r"""\documentclass[11pt]{article}
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage{lmodern}
\usepackage[a4paper,margin=1in]{geometry}
\usepackage{amsmath,amssymb}
\usepackage{array,booktabs,calc,longtable}
\usepackage{microtype}
\usepackage{xurl}
\usepackage[hidelinks]{hyperref}
\providecommand{\tightlist}{\setlength{\itemsep}{2pt}\setlength{\parskip}{0pt}}
\emergencystretch=3em
\setlength{\LTpre}{6pt}
\setlength{\LTpost}{10pt}
"""

AUTHOR = (
    "\\author{Tanish Poddar\\\\ \\small Independent researcher\\\\ "
    "\\small \\href{mailto:hi@tanisheesh.in}{hi@tanisheesh.in}, "
    "ORCID \\href{https://orcid.org/0009-0008-3809-4192}{0009-0008-3809-4192}}"
)
NOTE = (
    "\\noindent Preprint. Code and data: \\url{https://github.com/tanisheesh/whydiverge}, "
    "archived at \\url{https://doi.org/10.5281/zenodo.25622638}.\n"
)


def convert(markdown: str) -> str:
    """Pandoc's LaTeX for a piece of Markdown."""
    text: str = pypandoc.convert_text(
        markdown,
        "latex",
        format="gfm+tex_math_dollars+smart+raw_attribute-raw_html",
        extra_args=["--wrap=preserve", "--shift-heading-level-by=-1"],
    )
    # Section numbers are part of the headings, and references to them are plain text.
    text = re.sub(r"\\((?:sub)*section)\{", r"\\\1*{", text)
    text = re.sub(r"\\label\{[^}]*\}", "", text)
    # Tables with text need columns of a fixed width.
    text = re.sub(
        r"\\begin\{longtable\}\[\]\{@\{\}(l+)@\{\}\}",
        lambda m: r"\small\begin{longtable}[]{@{}" + COLUMNS[len(m[1])] + "@{}}",
        text,
    )
    # Long names may break after an underscore, a dot or a slash.
    text = re.sub(
        r"\\texttt\{([^{}]*)\}",
        lambda m: r"\texttt{" + re.sub(r"(\\_|/|\.)(?=\w)", r"\1\\allowbreak{}", m[1]) + "}",
        text,
    )
    return text.replace(r"\def\LTcaptype{none} % do not increment counter", "")


def build(source: str) -> str:
    """The whole LaTeX document."""
    body = source.split("\n---\n\n<div", 1)[0]
    body = re.sub(r"\]\(\.\./([^)]+)\)", rf"]({BLOB}\1)", body)
    head, rest = body.split("**Abstract.**", 1)
    abstract, rest = rest.split("\n---\n", 1)
    text, references = rest.split("## References\n", 1)
    title = head.splitlines()[0].removeprefix("# ")

    text = re.sub(r"(?<=[\w)`]) \[(\d+)\](?!\()", r"`~\\cite{r\1}`{=latex}", text)
    text = re.sub(r"(?<=of )\[(\d+)\](?!\()", r"`\\cite{r\1}`{=latex}", text)
    items = re.findall(r"^\d+\. (.+)$", references, flags=re.MULTILINE)
    entries = "\n".join(f"\\bibitem{{r{n}}} {convert(item)}" for n, item in enumerate(items, 1))
    return "\n".join(
        [
            PREAMBLE,
            f"\\title{{{title}}}",
            AUTHOR,
            "\\date{December 2026}",
            "\\begin{document}\n\\maketitle",
            f"\\begin{{abstract}}\n{convert(abstract)}\\end{{abstract}}\n",
            NOTE,
            convert(text),
            f"\\begin{{thebibliography}}{{99}}\n{entries}\n\\end{{thebibliography}}",
            "\\end{document}\n",
        ]
    )


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    source = (HERE / "draft.md").read_text(encoding="utf-8")
    (folder / "main.tex").write_text(build(source), encoding="utf-8", newline="\n")
