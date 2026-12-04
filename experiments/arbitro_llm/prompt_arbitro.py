from __future__ import annotations

import re

from arbitro_llm.arbitro import Pedido

ROLES = ["cover", "header", "footer", "page_number", "section_title", "section_body", "subject_heading",
         "shared_text", "exercise_start", "exercise_continuation", "alternative", "figure_caption",
         "solution_start", "solution_continuation", "answer_key_heading", "answer_key_subheading", "noise"]

SYSTEM = "Você classifica blocos de texto de provas escolares. Responda apenas com o nome do papel."
FIM = "<|im_end|>"
LIMITE = 280


def truncar(texto: str, n: int = LIMITE) -> str:
    t = re.sub(r"\s+", " ", texto).strip()
    if len(t) <= n:
        return t
    h = n // 2
    return t[:h].rstrip() + " … " + t[-h:].lstrip()


def montar_exemplo(antes, alvo, depois, candidatos):
    cut = lambda x: None if x is None else truncar(x)  # noqa: E731
    return {"ctx_before": [cut(x) for x in antes], "target": truncar(alvo), "ctx_after": [cut(x) for x in depois], "candidates": list(candidatos)}


def montar_usuario(ex: dict) -> str:
    c = lambda x: x if x is not None else "(vazio)"  # noqa: E731
    cb, ca = ex["ctx_before"], ex["ctx_after"]
    linhas = ["Contexto anterior:", f"[-2] {c(cb[0])}", f"[-1] {c(cb[1])}",
              "Bloco alvo:", ex["target"],
              "Contexto seguinte:", f"[+1] {c(ca[0])}", f"[+2] {c(ca[1])}",
              "Candidatos: " + ", ".join(ex["candidates"]),
              "Qual o papel do bloco alvo?"]
    return "\n".join(linhas)


def montar_prompt(ex: dict) -> str:
    return ("<|im_start|>system\n" + SYSTEM + FIM + "\n"
            "<|im_start|>user\n" + montar_usuario(ex) + FIM + "\n"
            "<|im_start|>assistant\n")


def gramatica_gbnf(candidatos) -> str:
    return "root ::= " + " | ".join('"%s"' % c for c in candidatos)


CANDIDATOS: dict[str, tuple[tuple[str, str], ...]] = {
    "exercicio": (("exercise_start", "exercicio"), ("exercise_continuation", "continuacao"), ("section_body", "passo_de_teoria")),
    "solucao": (("solution_start", "solucao"), ("solution_continuation", "continuacao")),
    "secao": (("section_title", "secao"), ("cover", "titulo_do_documento"), ("header", "preambulo"), ("section_body", "continuacao")),
    "titulo_recusado": (("section_title", "secao"), ("cover", "preambulo"), ("header", "preambulo"), ("section_body", "continuacao")),
}


def papeis_do_ponto(ponto: str) -> list[str]:
    return [papel for papel, _ in CANDIDATOS[ponto]]


def rotulo_do_papel(ponto: str, papel: str) -> str | None:
    return next((rotulo for p, rotulo in CANDIDATOS[ponto] if p == papel), None)


def papel_do_rotulo(ponto: str, rotulo: str) -> str | None:
    return next((p for p, r in CANDIDATOS[ponto] if r == rotulo), None)


def _dois(blocos, depois: bool) -> list:
    itens = list(blocos)[-2:] if not depois else list(blocos)[:2]
    faltam = [None] * (2 - len(itens))
    return itens + faltam if depois else faltam + itens


def exemplo_do_pedido(pedido: Pedido) -> dict:
    return montar_exemplo(_dois(pedido.blocos_antes, False), pedido.bloco or pedido.texto, _dois(pedido.blocos_depois, True), papeis_do_ponto(pedido.ponto))


def prompt_do_pedido(pedido: Pedido) -> tuple[str, list[str]]:
    exemplo = exemplo_do_pedido(pedido)
    return montar_prompt(exemplo), exemplo["candidates"]
