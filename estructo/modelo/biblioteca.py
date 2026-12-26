"""Bibliotecas do escritório (C.8): conjuntos de materiais e critérios reaproveitáveis.

Uma biblioteca guarda materiais e as sobrescritas de critério de escopo "escritório" (as de
edifício e pavimento dependem de ids de um projeto e não viajam). Arquivo JSON provisório, lido de
forma estrita como o do projeto. Aplicar a um projeto: material com o mesmo nome é substituído
(o id do projeto se mantém, para não soltar referências), material novo entra, os demais ficam;
critérios de escritório do projeto passam a ser os da biblioteca para as chaves que ela traz.
Antes de aplicar, `comparar` lista o que muda.
"""
from __future__ import annotations

import copy
import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from estructo.criterios import POR_CHAVE, iguais
from estructo.modelo import ERRO, Criterio, Material, Projeto, novo_id, validar
from estructo.modelo.arquivo_provisorio import ArquivoInvalido, _construir

FORMATO = "estructo-biblioteca-provisoria"
VERSAO_FORMATO = 1
EXTENSAO = ".estructo-biblioteca.json"
CAMPOS_MATERIAL = ("tipo", "resistencia", "agregado", "modulo", "peso_especifico")


@dataclass
class Biblioteca:
    nome: str = ""
    materiais: list[Material] = field(default_factory=list)
    criterios: list[Criterio] = field(default_factory=list)


def do_projeto(projeto: Projeto, nome: str) -> Biblioteca:
    return Biblioteca(nome, copy.deepcopy(projeto.materiais),
                      [copy.deepcopy(c) for c in projeto.criterios if c.escopo == "escritório"])


def salvar(biblioteca: Biblioteca, caminho: str | os.PathLike) -> Path:
    destino = Path(caminho)
    dados = {"formato": FORMATO, "versao_formato": VERSAO_FORMATO, "biblioteca": asdict(biblioteca)}
    texto = json.dumps(dados, ensure_ascii=False, indent=2, allow_nan=False)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=destino.parent, suffix=".tmp",
                                     delete=False) as temporario:
        temporario.write(texto)
        nome_temporario = temporario.name
    os.replace(nome_temporario, destino)
    return destino


def abrir(caminho: str | os.PathLike) -> Biblioteca:
    try:
        dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    except json.JSONDecodeError as erro:
        raise ArquivoInvalido(f"JSON inválido: {erro}") from erro
    if not isinstance(dados, dict) or dados.get("formato") != FORMATO:
        raise ArquivoInvalido("não é uma biblioteca do Estructo")
    if dados.get("versao_formato") != VERSAO_FORMATO:
        raise ArquivoInvalido(f"versão de formato {dados.get('versao_formato')} não suportada")
    bruto = dict(dados.get("biblioteca") or {})
    try:
        bruto["materiais"] = [_construir(Material, m, f"materiais[{i}]") for i, m in enumerate(bruto.get("materiais", []))]
        bruto["criterios"] = [_construir(Criterio, c, f"criterios[{i}]") for i, c in enumerate(bruto.get("criterios", []))]
        for c in bruto["criterios"]:           # P.8a: critério do tipo lista volta como tupla
            if isinstance(c.valor, list):
                c.valor = tuple(c.valor)
        biblioteca = _construir(Biblioteca, bruto, "biblioteca")
    except TypeError as erro:
        raise ArquivoInvalido(str(erro)) from erro
    for i, c in enumerate(biblioteca.criterios):
        if c.escopo != "escritório":
            raise ArquivoInvalido(f"criterios[{i}]: biblioteca só leva critérios de escopo escritório")
    return biblioteca


@dataclass(frozen=True)
class Diferenca:
    tipo: str        # "material" ou "critério"
    nome: str
    acao: str        # "novo", "substitui" ou "igual"
    antes: Any       # Material, valor do critério (float) ou None
    depois: Any
    chave: str = ""  # chave do critério; padrão do catálogo quando antes é None


def comparar(projeto: Projeto, biblioteca: Biblioteca) -> list[Diferenca]:
    resultado = []
    por_nome = {m.nome: m for m in projeto.materiais}
    for m in biblioteca.materiais:
        atual = por_nome.get(m.nome)
        if atual is None:
            acao = "novo"
        elif all(getattr(atual, c) == getattr(m, c) for c in CAMPOS_MATERIAL):
            acao = "igual"
        else:
            acao = "substitui"
        resultado.append(Diferenca("material", m.nome, acao, atual, m))
    escritorio = {c.chave: c for c in projeto.criterios if c.escopo == "escritório"}
    for c in biblioteca.criterios:
        d = POR_CHAVE.get(c.chave)
        atual = escritorio.get(c.chave)
        if atual is None:
            acao = "novo"
        else:   # P.8a: compara pelo tipo do critério (lista lida do JSON contra tupla do projeto)
            mesmo = iguais(d, atual.valor, c.valor) if d is not None else atual.valor == c.valor
            acao = "igual" if mesmo else "substitui"
        resultado.append(Diferenca("critério", d.rotulo if d else c.chave, acao,
                                   atual.valor if atual else None, c.valor, c.chave))
    return resultado


def aplicar(projeto: Projeto, biblioteca: Biblioteca) -> tuple[list[Material], list[Criterio]]:
    """Listas novas de materiais e critérios do projeto; o projeto não é alterado aqui."""
    materiais = copy.deepcopy(projeto.materiais)
    indice = {m.nome: i for i, m in enumerate(materiais)}
    for m in biblioteca.materiais:
        novo = copy.deepcopy(m)
        if m.nome in indice:
            novo.id = materiais[indice[m.nome]].id
            materiais[indice[m.nome]] = novo
        else:
            novo.id = novo_id()   # id da biblioteca pode já existir no projeto (revisão C.6–C.8)
            materiais.append(novo)
    chaves = {c.chave for c in biblioteca.criterios}
    criterios = [copy.deepcopy(c) for c in projeto.criterios if not (c.escopo == "escritório" and c.chave in chaves)]
    for c in biblioteca.criterios:
        novo = copy.deepcopy(c)
        novo.id = novo_id()
        criterios.append(novo)
    return materiais, criterios


def problemas(biblioteca: Biblioteca) -> list[str]:
    """Erros dos materiais e critérios da biblioteca (faixa, chave desconhecida, nome repetido...).
    Biblioteca com erro não se aplica."""
    teste = Projeto(materiais=biblioteca.materiais, criterios=biblioteca.criterios)
    return [p.mensagem for p in validar(teste)
            if p.severidade == ERRO and p.caminho.startswith(("materiais", "criterios"))]
