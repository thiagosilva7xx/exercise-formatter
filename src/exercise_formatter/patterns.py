import re

_MARKER_END = r"(?:[ \t]+|[ \t]*$)"

EXERCISE_PATTERNS: list[re.Pattern[str]] = [
    re.compile(rf"^[ \t]*(?P<id>\d+)\.{_MARKER_END}", re.MULTILINE),
    re.compile(r"^[ \t]*(?P<id>\d+)\)[ \t]+(?=\S)", re.MULTILINE),
    re.compile(rf"^[ \t]*(?P<id>\d+)[ \t]*-{_MARKER_END}", re.MULTILINE),
    re.compile(
        r"^[ \t]*Quest[aã]o[ \t]+(?P<id>\d+)\b[:\-.]?[ \t]*",
        re.MULTILINE | re.IGNORECASE,
    ),
    re.compile(
        r"^[ \t]*Exerc[íi]cio[ \t]+(?P<id>\d+)\b[:\-.]?[ \t]*",
        re.MULTILINE | re.IGNORECASE,
    ),
]

ALTERNATIVE_PATTERN: re.Pattern[str] = re.compile(
    r"^[ \t\xa0]*\(?(?P<label>[A-F])\)[ \t\xa0]+", re.MULTILINE | re.IGNORECASE
)

ALTERNATIVE_OR_LONE_PATTERN: re.Pattern[str] = re.compile(
    r"^[ \t\xa0]*\(?(?P<label>[A-F])\)(?:[ \t\xa0]+|[ \t\xa0]*$)", re.MULTILINE | re.IGNORECASE
)


WEAK_EXERCISE_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"^[ 	]*Q(?P<id>\d+)[.):]?[ 	]+(?=[^\s=])", re.MULTILINE),
    re.compile(r"^[ 	]*\((?P<id>\d+)\)[ 	]+(?=[^\s=])", re.MULTILINE),
]


SECTION_TITLE_WORDS = frozenset(
    {"gabarito", "gabaritos", "resposta", "respostas", "resolucao", "resolucoes", "solucao", "solucoes", "comentado", "comentada",
     "exercicios", "questoes", "enunciado", "enunciados"}
)
