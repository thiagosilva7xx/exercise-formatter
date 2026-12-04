"""Testes diretos dos regex de ``patterns.py``.

Os testes de nível mais alto (``test_exercise_segmenter.py``) cobrem o
efeito de ponta a ponta; estes cobrem cada padrão isoladamente, caso a
caso, inclusive os negativos — o que importa para um regex de marcador é
tanto o que ele reconhece quanto o que ele **não** reconhece.
"""

from exercise_formatter.patterns import ALTERNATIVE_PATTERN, EXERCISE_PATTERNS


def _match(text: str):

    for pattern in EXERCISE_PATTERNS:
        found = pattern.match(text)
        if found:
            return found
    return None




def test_exercicio_with_accent_and_dot_matches():
    found = _match("Exercício 1.")
    assert found is not None
    assert found.group("id") == "1"


def test_exercicio_with_dot_and_trailing_text_matches_and_stops_before_it():
    text = 'Exercício 2. (Apostila "Criptografia" – Ex. 5 – p. 18 – link) I'
    found = _match(text)
    assert found is not None
    assert found.group("id") == "2"
    assert text[found.end() :] == '(Apostila "Criptografia" – Ex. 5 – p. 18 – link) I'


def test_exercicio_without_accent_uppercase_with_colon_matches():
    found = _match("EXERCICIO 3:")
    assert found is not None
    assert found.group("id") == "3"


def test_exercicio_with_hyphen_matches():
    found = _match("Exercício 4 - enunciado a seguir")
    assert found is not None
    assert found.group("id") == "4"


def test_exercicio_alone_at_end_of_line_matches():
    found = _match("Exercício 5")
    assert found is not None
    assert found.group("id") == "5"


def test_exercicio_lowercase_matches():
    found = _match("exercício 6.")
    assert found is not None
    assert found.group("id") == "6"




def test_exercicio_without_a_number_does_not_match():
    assert _match("Exercício resolvido") is None


def test_plural_exercicios_without_a_number_does_not_match():
    assert _match("exercícios abaixo") is None


def test_exercicio_not_at_the_start_of_the_line_does_not_match():

    assert _match("Veja o Exercício 1 abaixo") is None


def test_plural_exercicios_with_a_number_does_not_match():

    assert _match("Exercícios 1 e 2 são sobre o mesmo assunto.") is None




def test_existing_patterns_still_match_their_own_cases():
    assert _match("1. Pergunta?").group("id") == "1"
    assert _match("1) Pergunta?").group("id") == "1"
    assert _match("01 - Pergunta?").group("id") == "01"
    assert _match("Questão 1: Pergunta?").group("id") == "1"


def test_alternative_pattern_is_unaffected():
    assert ALTERNATIVE_PATTERN.match("a) resposta").group("label").upper() == "A"
