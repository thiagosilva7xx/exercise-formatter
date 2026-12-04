"""Intérprete de pedidos (``pipeline/interprete.py``): registro fechado, validador estrito e execução só com confirmação.

Os ~40 pedidos abaixo são de desenvolvimento (para testar o validador e a execução); o conjunto de avaliação de verdade virá depois, escrito por outra fonte.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from exercise_formatter.gui_model import COLUMN_CHOICES, MATH_CHOICES
from exercise_formatter.pipeline.interprete import (
    NAO_ENTENDI,
    OPCOES_COLUNAS,
    OPCOES_FORMULAS,
    REGISTRO,
    Chamada,
    FakeInterpreter,
    NullInterpreter,
    descrever,
    executar,
    interpretar,
    validar,
)


def saida(funcao: str, **parametros) -> str:
    return json.dumps({"funcao": funcao, "parametros": parametros}, ensure_ascii=False)


PEDIDOS = [
    ("abre a prova de matemática", saida("carregar_arquivo", caminho="C:/provas/matematica.pdf"), "Abrir o arquivo C:/provas/matematica.pdf"),
    ("tira o segundo arquivo da lista", saida("remover_arquivo", arquivo=2), "Tirar o arquivo 2 da lista"),
    ("marca tudo", saida("selecionar_tudo"), "Marcar todos os exercícios"),
    ("seleciona todas as questões", saida("selecionar_tudo"), "Marcar todos os exercícios"),
    ("desmarca tudo", saida("selecionar_nenhum"), "Desmarcar todos os exercícios"),
    ("limpa a seleção", saida("selecionar_nenhum"), "Desmarcar todos os exercícios"),
    ("só os enunciados, sem gabarito", saida("selecionar_somente_enunciados"), "Marcar só os enunciados"),
    ("tira as soluções", saida("selecionar_somente_enunciados"), "Marcar só os enunciados"),
    ("inclui a questão 7 do arquivo 1", saida("incluir_exercicio", arquivo=1, identificador="7", incluir=True), "marcar o exercício 7 do arquivo 1"),
    ("tira a questão 3 do primeiro arquivo", saida("incluir_exercicio", arquivo=1, identificador="3", incluir=False), "desmarcar o exercício 3 do arquivo 1"),
    ("quero as questões de 5 a 10", saida("incluir_faixa", arquivo=1, **{"de": 5, "ate": 10}, incluir=True), "marcar os exercícios de 5 a 10 do arquivo 1"),
    ("desmarca da 12 até a 15 do arquivo 2", saida("incluir_faixa", arquivo=2, **{"de": 12, "ate": 15}, incluir=False), "desmarcar os exercícios de 12 a 15 do arquivo 2"),
    ("sobe a questão 4 duas posições", saida("mover_exercicio", arquivo=1, identificador="4", passos=-2), "Mover o exercício 4 do arquivo 1 em -2 posição(ões)"),
    ("desce a 9 uma vez", saida("mover_exercicio", arquivo=1, identificador="9", passos=1), "Mover o exercício 9 do arquivo 1 em 1 posição(ões)"),
    ("inclui o cabeçalho da prova", saida("incluir_preambulo", arquivo=1, incluir=True), "Incluir o preâmbulo do arquivo 1"),
    ("sem o cabeçalho do arquivo 2", saida("incluir_preambulo", arquivo=2, incluir=False), "Tirar o preâmbulo do arquivo 2"),
    ("usa o modelo da escola", saida("escolher_modelo", caminho="C:/modelos/escola.docx"), "Usar o modelo C:/modelos/escola.docx"),
    ("volta ao padrão", saida("sem_modelo"), "Usar o padrão do programa, sem modelo"),
    ("em duas colunas", saida("escolher_colunas", opcao="2 colunas"), "Gerar em 2 colunas"),
    ("só uma coluna", saida("escolher_colunas", opcao="1 coluna"), "Gerar em 1 coluna"),
    ("fórmulas como imagem", saida("escolher_formulas", opcao="imagens"), "Fórmulas: imagens"),
    ("fórmulas só em texto", saida("escolher_formulas", opcao="só texto"), "Fórmulas: só texto"),
    ("sem figuras", saida("usar_figuras", incluir=False), "Tirar as figuras"),
    ("com as figuras", saida("usar_figuras", incluir=True), "Incluir as figuras"),
    ("quero o Word e o PDF", saida("escolher_formatos", word=True, pdf=True, json=False), "Gerar: Word sim, PDF sim, JSON não"),
    ("só o JSON", saida("escolher_formatos", word=False, pdf=False, json=True), "Gerar: Word não, PDF não, JSON sim"),
    ("grava na pasta Provas de junho", saida("escolher_pasta_saida", caminho="C:/Provas de junho"), "Gravar na pasta C:/Provas de junho"),
    ("o professor é Carlos Lima", saida("definir_campo", nome="professor", valor="Carlos Lima"), "Preencher o campo professor com Carlos Lima"),
    ("turma 8B", saida("definir_campo", nome="turma", valor="8B"), "Preencher o campo turma com 8B"),
    ("gera a prova", saida("gerar_arquivos"), "Gerar os arquivos"),
]

SEM_SENTIDO = [
    "mistura as questões ao acaso", "renumera tudo a partir de 20", "corrige a questão 3 para mim", "resume o enunciado da 5",
    "qual é a capital da França?", "bom dia", "traduz a prova para inglês", "apaga o arquivo do computador", "manda por e-mail para a direção",
    "faz uma prova nova de física",
]


def test_there_are_about_forty_example_requests():
    assert len(PEDIDOS) + len(SEM_SENTIDO) == 40


@pytest.mark.parametrize("pedido,resposta,confirmacao", PEDIDOS)
def test_a_right_answer_validates_and_is_described_in_portuguese(pedido, resposta, confirmacao):
    chamada = validar(resposta)

    assert chamada.entendida
    assert descrever(chamada) == confirmacao


@pytest.mark.parametrize("pedido", SEM_SENTIDO)
def test_what_the_program_cannot_do_is_not_understood(pedido):
    fake = FakeInterpreter({frase: resposta for frase, resposta, _ in PEDIDOS})

    chamada = interpretar(fake, pedido)

    assert chamada == Chamada(NAO_ENTENDI, {})
    assert descrever(chamada) == "Não entendi o pedido."


def test_the_fake_interpreter_uses_its_table_ignoring_case_and_edges():
    fake = FakeInterpreter({"Marca tudo": saida("selecionar_tudo")})

    assert interpretar(fake, "  marca TUDO ").funcao == "selecionar_tudo"
    assert interpretar(NullInterpreter(), "marca tudo").funcao == NAO_ENTENDI


def test_every_function_in_the_registry_has_a_valid_example():
    exemplos = {validar(resposta).funcao for _, resposta, _ in PEDIDOS}

    assert exemplos == set(REGISTRO)


def test_the_options_are_the_ones_of_the_window():
    assert OPCOES_COLUNAS == COLUMN_CHOICES
    assert OPCOES_FORMULAS == MATH_CHOICES


INVALIDAS = [
    "isto não é JSON",
    "",
    "[]",
    "null",
    '{"funcao": "selecionar_tudo"}',
    '{"parametros": {}}',
    '{"funcao": "selecionar_tudo", "parametros": {}, "extra": 1}',
    '{"funcao": "apagar_disco", "parametros": {}}',
    '{"funcao": 7, "parametros": {}}',
    '{"funcao": "selecionar_tudo", "parametros": null}',
    '{"funcao": "selecionar_tudo", "parametros": {"a": 1}}',
    '{"funcao": "remover_arquivo", "parametros": {}}',
    '{"funcao": "remover_arquivo", "parametros": {"arquivo": "2"}}',
    '{"funcao": "remover_arquivo", "parametros": {"arquivo": 2.5}}',
    '{"funcao": "remover_arquivo", "parametros": {"arquivo": true}}',
    '{"funcao": "remover_arquivo", "parametros": {"arquivo": 0}}',
    '{"funcao": "remover_arquivo", "parametros": {"arquivo": 100000}}',
    '{"funcao": "incluir_exercicio", "parametros": {"arquivo": 1, "identificador": "3", "incluir": "sim"}}',
    '{"funcao": "incluir_exercicio", "parametros": {"arquivo": 1, "identificador": "", "incluir": true}}',
    '{"funcao": "incluir_exercicio", "parametros": {"arquivo": 1, "identificador": 3, "incluir": true}}',
    '{"funcao": "escolher_colunas", "parametros": {"opcao": "3 colunas"}}',
    '{"funcao": "escolher_formulas", "parametros": {"opcao": "IMAGENS"}}',
    '{"funcao": "mover_exercicio", "parametros": {"arquivo": 1, "identificador": "2", "passos": 1000}}',
    '{"funcao": "definir_campo", "parametros": {"nome": "turma"}}',
    '{"funcao": "carregar_arquivo", "parametros": {"caminho": "' + "a" * 501 + '"}}',
]


@pytest.mark.parametrize("texto", INVALIDAS)
def test_anything_outside_the_schema_is_not_understood(texto):
    assert validar(texto) == Chamada(NAO_ENTENDI, {})


def test_an_already_parsed_dict_is_validated_the_same_way():
    assert validar({"funcao": "selecionar_nenhum", "parametros": {}}).funcao == "selecionar_nenhum"
    assert validar({"funcao": "selecionar_nenhum", "parametros": {"x": 1}}).funcao == NAO_ENTENDI
    assert validar(None).funcao == NAO_ENTENDI


class Fake:
    """Um controlador mínimo: guarda o que a janela chamaria."""

    def __init__(self):
        self.chamadas = []
        self.options = SimpleNamespace(word=True, pdf=False, json=False, figures=True, output_dir=None)
        self.assembly = SimpleNamespace(has_preamble=lambda n: True, preamble_included=lambda n: False)
        self._linhas = [SimpleNamespace(ref=(1, i), identifier=str(i + 1)) for i in range(10)]
        self.incluidos = {}

    def rows(self):
        return self._linhas

    def set_included(self, ref, incluir):
        self.incluidos[ref] = incluir

    def select_all(self):
        self.chamadas.append("select_all")

    def move(self, ref, step):
        self.chamadas.append(("move", ref, step))
        return True

    def toggle_preamble(self, n):
        self.chamadas.append(("toggle_preamble", n))
        return True

    def generate(self):
        self.chamadas.append("generate")


def test_nothing_runs_without_the_users_confirmation():
    controlador, historico, perguntas = Fake(), [], []

    def recusa(texto):
        perguntas.append(texto)
        return False

    execucao = executar(validar(saida("selecionar_tudo")), controlador, recusa, historico)

    assert perguntas == ["Marcar todos os exercícios"]
    assert not execucao.executada and execucao.motivo == "o usuário recusou"
    assert controlador.chamadas == [] and historico == [execucao]


def test_an_not_understood_request_runs_nothing_and_does_not_even_ask():
    controlador, perguntas = Fake(), []
    execucao = executar(validar("lixo"), controlador, lambda t: perguntas.append(t) or True)

    assert perguntas == [] and not execucao.executada and execucao.motivo == "não entendi"
    assert controlador.chamadas == [] and controlador.incluidos == {}


def test_a_confirmed_call_runs_and_is_logged(caplog):
    controlador, historico = Fake(), []
    with caplog.at_level("INFO"):
        a = executar(validar(saida("selecionar_tudo")), controlador, lambda t: True, historico)
        b = executar(validar(saida("incluir_faixa", arquivo=1, **{"de": 3, "ate": 5}, incluir=True)), controlador, lambda t: True, historico)
        c = executar(validar(saida("mover_exercicio", arquivo=1, identificador="4", passos=-2)), controlador, lambda t: True, historico)
        d = executar(validar(saida("incluir_preambulo", arquivo=1, incluir=True)), controlador, lambda t: True, historico)
        e = executar(validar(saida("escolher_formatos", word=True, pdf=True, json=False)), controlador, lambda t: True, historico)

    assert all(x.executada for x in (a, b, c, d, e))
    assert controlador.incluidos == {(1, 2): True, (1, 3): True, (1, 4): True}
    assert controlador.chamadas == ["select_all", ("move", (1, 3), -1), ("move", (1, 3), -1), ("toggle_preamble", 1)]
    assert (controlador.options.word, controlador.options.pdf, controlador.options.json) == (True, True, False)
    assert len(historico) == 5 and "pedido por texto: Marcar todos os exercícios | executada" in caplog.text


def test_an_error_in_the_action_is_reported_and_not_raised():
    execucao = executar(validar(saida("incluir_exercicio", arquivo=1, identificador="99", incluir=True)), Fake(), lambda t: True)

    assert not execucao.executada and "99" in execucao.motivo
    execucao = executar(validar(saida("escolher_formatos", word=False, pdf=False, json=False)), Fake(), lambda t: True)
    assert not execucao.executada


def test_a_broken_interpreter_is_not_understood():
    class Quebrado:
        def interpretar(self, pedido):
            raise RuntimeError("sem modelo")

    assert interpretar(Quebrado(), "marca tudo").funcao == NAO_ENTENDI
