"""Um ano com ponto sozinho na linha não é marcador de exercício.

Na quebra de linha de uma data ("Acesso em 26 ago. / 2019.") o "2019." fica sozinho e abria um exercício falso, que ficava com as alternativas
do item de verdade. Um exercício numerado tem texto depois do marcador, e o "N." sozinho continua valendo para os números pequenos.
"""

from exercise_formatter.parsing.exercise_segmenter import segment_exercises


def _ids(text):
    return [block.identifier for block in segment_exercises(text)]


def test_a_year_alone_on_its_line_after_an_abbreviated_date_is_not_a_marker():
    text = "1. Leia o texto.\nDisponível em: <http://x>. Acesso em 26 ago. \n2019. \nDe acordo com o fragmento, a taxa é\na) 1\nb) 2\n2. Outra questão.\n"
    assert _ids(text) == ["1", "2"]


def test_a_numbered_item_with_the_year_value_and_text_after_it_is_still_a_marker():
    assert _ids("1. Primeira.\n2019. Um item com esse número e texto.\n") == ["1", "2019"]


def test_a_small_number_alone_on_its_line_still_opens_an_exercise():
    assert _ids("01.\nTexto da primeira.\n02.\nTexto da segunda.\n") == ["01", "02"]


def test_numbers_outside_the_year_range_alone_on_the_line_are_kept():
    assert _ids("1. Primeira.\n3150.\n") == ["1", "3150"]
