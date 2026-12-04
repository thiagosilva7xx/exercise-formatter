from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Callable, Protocol, runtime_checkable

log = logging.getLogger(__name__)

NAO_ENTENDI = "nao_entendi"
TEXTO_MAXIMO = 500

OPCOES_COLUNAS = ("1 coluna", "2 colunas")
OPCOES_FORMULAS = ("automático", "só texto", "imagens")


@dataclass(frozen=True)
class Param:
    """Um parâmetro de uma função do registro do assistente, com tipo e descrição."""
    nome: str
    tipo: str
    descricao: str
    opcoes: tuple[str, ...] = ()
    minimo: int | None = None
    maximo: int | None = None


@dataclass(frozen=True)
class Funcao:
    """Uma função do registro fechado do assistente: nome, descrição, parâmetros e frase de confirmação."""
    nome: str
    descricao: str
    parametros: tuple[Param, ...] = ()
    frase: str = ""


_ARQUIVO = Param("arquivo", "inteiro", "o número do arquivo carregado na lista (1 é o primeiro)", minimo=1, maximo=999)
_IDENTIFICADOR = Param("identificador", "texto", "o número do exercício como aparece na lista (ex.: \"7\")")
_INCLUIR = Param("incluir", "booleano", "verdadeiro para incluir, falso para tirar")

_FUNCOES = (
    Funcao("carregar_arquivo", "Abre uma prova (PDF, Word ou texto) na lista.", (Param("caminho", "texto", "o caminho do arquivo"),),
           "Abrir o arquivo {caminho}"),
    Funcao("remover_arquivo", "Tira um arquivo da lista.", (_ARQUIVO,), "Tirar o arquivo {arquivo} da lista"),
    Funcao("selecionar_tudo", "Marca todos os exercícios, enunciados e soluções.", (), "Marcar todos os exercícios"),
    Funcao("selecionar_nenhum", "Desmarca todos os exercícios.", (), "Desmarcar todos os exercícios"),
    Funcao("selecionar_somente_enunciados", "Marca só os enunciados; soluções e tipo indefinido ficam de fora.", (),
           "Marcar só os enunciados"),
    Funcao("incluir_exercicio", "Marca ou desmarca um exercício de um arquivo.", (_ARQUIVO, _IDENTIFICADOR, _INCLUIR),
           "{incluir:marcar|desmarcar} o exercício {identificador} do arquivo {arquivo}"),
    Funcao("incluir_faixa", "Marca ou desmarca os exercícios de um arquivo do número de a ao número de até (inclusive).",
           (_ARQUIVO, Param("de", "inteiro", "o primeiro número da faixa", minimo=0, maximo=9999),
            Param("ate", "inteiro", "o último número da faixa", minimo=0, maximo=9999), _INCLUIR),
           "{incluir:marcar|desmarcar} os exercícios de {de} a {ate} do arquivo {arquivo}"),
    Funcao("mover_exercicio", "Sobe (passos negativos) ou desce (positivos) um exercício na ordem de saída.",
           (_ARQUIVO, _IDENTIFICADOR, Param("passos", "inteiro", "quantas posições, negativo para subir", minimo=-100, maximo=100)),
           "Mover o exercício {identificador} do arquivo {arquivo} em {passos} posição(ões)"),
    Funcao("incluir_preambulo", "Marca ou desmarca o preâmbulo (o cabeçalho antes do primeiro exercício) de um arquivo.", (_ARQUIVO, _INCLUIR),
           "{incluir:Incluir|Tirar} o preâmbulo do arquivo {arquivo}"),
    Funcao("escolher_modelo", "Escolhe o arquivo Word que serve de modelo de prova.", (Param("caminho", "texto", "o caminho do modelo (.docx)"),),
           "Usar o modelo {caminho}"),
    Funcao("sem_modelo", "Volta ao padrão do programa, sem modelo de prova.", (), "Usar o padrão do programa, sem modelo"),
    Funcao("escolher_colunas", "Define quantas colunas tem a prova gerada.", (Param("opcao", "opcao", "as colunas", opcoes=OPCOES_COLUNAS),),
           "Gerar em {opcao}"),
    Funcao("escolher_formulas", "Define como as fórmulas de um PDF vão para o Word.", (Param("opcao", "opcao", "as fórmulas", opcoes=OPCOES_FORMULAS),),
           "Fórmulas: {opcao}"),
    Funcao("usar_figuras", "Liga ou desliga as figuras recortadas de um PDF.", (_INCLUIR,), "{incluir:Incluir|Tirar} as figuras"),
    Funcao("escolher_formatos", "Define quais arquivos gerar: Word, PDF e JSON.",
           (Param("word", "booleano", "gerar o Word"), Param("pdf", "booleano", "gerar o PDF"), Param("json", "booleano", "gerar o JSON")),
           "Gerar: Word {word:sim|não}, PDF {pdf:sim|não}, JSON {json:sim|não}"),
    Funcao("escolher_pasta_saida", "Define a pasta onde os arquivos gerados são gravados.", (Param("caminho", "texto", "o caminho da pasta"),),
           "Gravar na pasta {caminho}"),
    Funcao("definir_campo", "Preenche um campo do modelo ({professor}, {turma}...).",
           (Param("nome", "texto", "o nome do campo, sem as chaves"), Param("valor", "texto", "o valor")),
           "Preencher o campo {nome} com {valor}"),
    Funcao("gerar_arquivos", "Gera os arquivos pedidos com os exercícios marcados.", (), "Gerar os arquivos"),
)

REGISTRO: dict[str, Funcao] = {funcao.nome: funcao for funcao in _FUNCOES}


@dataclass(frozen=True)
class Chamada:
    """Uma chamada validada: ``funcao`` está em ``REGISTRO`` e ``parametros`` tem exatamente os parâmetros
    dela, no tipo certo."""

    funcao: str
    parametros: dict = field(default_factory=dict)

    @property
    def entendida(self) -> bool:
        return self.funcao != NAO_ENTENDI


NAO_ENTENDIDA = Chamada(NAO_ENTENDI, {})


def _valor_valido(param: Param, valor: object) -> bool:
    if param.tipo == "booleano":
        return isinstance(valor, bool)
    if param.tipo == "inteiro":
        if not isinstance(valor, int) or isinstance(valor, bool):
            return False
        return (param.minimo is None or valor >= param.minimo) and (param.maximo is None or valor <= param.maximo)
    if param.tipo == "opcao":
        return isinstance(valor, str) and valor in param.opcoes
    if param.tipo == "texto":
        return isinstance(valor, str) and bool(valor.strip()) and len(valor) <= TEXTO_MAXIMO and "\x00" not in valor
    return False


def validar(saida: str | dict | None) -> Chamada:
    if isinstance(saida, str):
        try:
            saida = json.loads(saida)
        except ValueError:
            return NAO_ENTENDIDA
    if not isinstance(saida, dict) or set(saida) != {"funcao", "parametros"}:
        return NAO_ENTENDIDA
    nome, parametros = saida["funcao"], saida["parametros"]
    if nome == NAO_ENTENDI:
        return NAO_ENTENDIDA
    if not isinstance(nome, str) or nome not in REGISTRO or not isinstance(parametros, dict):
        return NAO_ENTENDIDA
    funcao = REGISTRO[nome]
    if set(parametros) != {param.nome for param in funcao.parametros}:
        return NAO_ENTENDIDA
    if not all(_valor_valido(param, parametros[param.nome]) for param in funcao.parametros):
        return NAO_ENTENDIDA
    return Chamada(nome, dict(parametros))


def descrever(chamada: Chamada) -> str:
    if not chamada.entendida:
        return "Não entendi o pedido."
    texto = REGISTRO[chamada.funcao].frase
    for nome, valor in chamada.parametros.items():
        marcador = f"{{{nome}:"
        while marcador in texto:
            inicio = texto.index(marcador)
            fim = texto.index("}", inicio)
            sim, _, nao = texto[inicio + len(marcador):fim].partition("|")
            texto = texto[:inicio] + (sim if valor else nao) + texto[fim + 1:]
        texto = texto.replace(f"{{{nome}}}", str(valor))
    return texto


@runtime_checkable
class Interpreter(Protocol):
    """O contrato do intérprete de pedidos: recebe uma frase e devolve a chamada pedida."""
    def interpretar(self, pedido: str) -> str | dict:
        pass


class NullInterpreter:
    """O padrão: não entende nada (``nao_entendi``) e, portanto, não faz nada."""

    def interpretar(self, pedido: str) -> str | dict:
        return {"funcao": NAO_ENTENDI, "parametros": {}}


class FakeInterpreter:
    """Para testes: uma tabela de frases (comparadas sem diferenciar maiúsculas e espaços nas pontas) para a
    saída que o modelo daria."""

    def __init__(self, tabela: dict[str, str | dict]) -> None:
        self.tabela = {frase.strip().casefold(): saida for frase, saida in tabela.items()}

    def interpretar(self, pedido: str) -> str | dict:
        return self.tabela.get(pedido.strip().casefold(), {"funcao": NAO_ENTENDI, "parametros": {}})


@dataclass
class Execucao:
    """O resultado de um pedido do assistente: a chamada, o que ela fez e por que não executou, se não
    executou."""
    chamada: Chamada
    descricao: str
    executada: bool = False
    motivo: str = ""


def interpretar(interprete: Interpreter, pedido: str) -> Chamada:
    try:
        return validar(interprete.interpretar(pedido))
    except Exception:  # noqa: BLE001  (um modelo que falha não derruba a janela)
        log.warning("o intérprete falhou no pedido %r", pedido[:80], exc_info=True)
        return NAO_ENTENDIDA


def executar(chamada: Chamada, controller, confirmar: Callable[[str], bool], historico: list[Execucao] | None = None) -> Execucao:
    execucao = Execucao(chamada, descrever(chamada))
    if not chamada.entendida:
        execucao.motivo = "não entendi"
    elif not confirmar(execucao.descricao):
        execucao.motivo = "o usuário recusou"
    else:
        try:
            _EXECUTORES[chamada.funcao](controller, **chamada.parametros)
            execucao.executada = True
        except Exception as error:  # noqa: BLE001  (o erro vai para o usuário; nada fica pela metade escondido)
            execucao.motivo = f"{type(error).__name__}: {error}"
    log.info("pedido por texto: %s | %s%s", execucao.descricao, "executada" if execucao.executada else "não executada",
             f" ({execucao.motivo})" if execucao.motivo else "")
    if historico is not None:
        historico.append(execucao)
    return execucao


def _linhas(controller, arquivo: int):
    return [row for row in controller.rows() if row.ref[0] == arquivo]


def _achar(controller, arquivo: int, identificador: str):
    for row in _linhas(controller, arquivo):
        if row.identifier == identificador:
            return row.ref
    raise ValueError(f"não há o exercício {identificador} no arquivo {arquivo}")


def _incluir_faixa(controller, arquivo: int, de: int, ate: int, incluir: bool) -> None:
    if de > ate:
        raise ValueError("a faixa começa depois de onde termina")
    achou = False
    for row in _linhas(controller, arquivo):
        if row.identifier.isdigit() and de <= int(row.identifier) <= ate:
            controller.set_included(row.ref, incluir)
            achou = True
    if not achou:
        raise ValueError(f"nenhum exercício de {de} a {ate} no arquivo {arquivo}")


def _mover(controller, arquivo: int, identificador: str, passos: int) -> None:
    ref = _achar(controller, arquivo, identificador)
    for _ in range(abs(passos)):
        if not controller.move(ref, -1 if passos < 0 else 1):
            break


def _incluir_preambulo(controller, arquivo: int, incluir: bool) -> None:
    if not controller.assembly.has_preamble(arquivo):
        raise ValueError(f"o arquivo {arquivo} não tem preâmbulo")
    if controller.assembly.preamble_included(arquivo) != incluir:
        controller.toggle_preamble(arquivo)


def _formatos(controller, word: bool, pdf: bool, json: bool) -> None:  # noqa: A002
    if not (word or pdf or json):
        raise ValueError("escolha pelo menos um formato")
    controller.options.word, controller.options.pdf, controller.options.json = word, pdf, json


_EXECUTORES: dict[str, Callable] = {
    "carregar_arquivo": lambda c, caminho: c.load_file(caminho),
    "remover_arquivo": lambda c, arquivo: c.remove_file(arquivo),
    "selecionar_tudo": lambda c: c.select_all(),
    "selecionar_nenhum": lambda c: c.select_none(),
    "selecionar_somente_enunciados": lambda c: c.select_statements_only(),
    "incluir_exercicio": lambda c, arquivo, identificador, incluir: c.set_included(_achar(c, arquivo, identificador), incluir),
    "incluir_faixa": _incluir_faixa,
    "mover_exercicio": _mover,
    "incluir_preambulo": _incluir_preambulo,
    "escolher_modelo": lambda c, caminho: c.set_model(caminho),
    "sem_modelo": lambda c: c.set_model(None),
    "escolher_colunas": lambda c, opcao: c.set_columns_choice(opcao),
    "escolher_formulas": lambda c, opcao: c.set_math_choice(opcao),
    "usar_figuras": lambda c, incluir: setattr(c.options, "figures", incluir),
    "escolher_formatos": _formatos,
    "escolher_pasta_saida": lambda c, caminho: setattr(c.options, "output_dir", caminho),
    "definir_campo": lambda c, nome, valor: c.set_field(nome, valor),
    "gerar_arquivos": lambda c: c.generate(),
}
