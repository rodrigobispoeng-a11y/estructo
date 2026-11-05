"""Bibliotecas do escritório (C.8): conjuntos de materiais e critérios reaproveitáveis.

Uma biblioteca guarda materiais e as sobrescritas de critério de escopo "escritório" (as de
edifício e pavimento dependem de ids de um projeto e não viajam). Arquivo JSON provisório, lido de
forma estrita como o do projeto. Aplicar a um projeto: material com o mesmo nome é substituído
(o id do projeto se mantém, para não soltar referências), material novo entra com id novo, os
demais ficam; critérios de escritório do projeto passam a ser os da biblioteca para as chaves que ela traz
(também com id novo). `afetados_por_aplicacao` diz o que fica invalidado.
Antes de aplicar, `comparar` lista o que muda.

Versão 2 do formato (C.10.1b, DUVIDAS D-06): biblioteca versão 1 com a flecha limite
(`flecha_denominador`, que valia para vigas e lajes) e sem a de vigas ganha a cópia para vigas na
leitura, com aviso, pela mesma regra do arquivo de projeto (`migrar_flecha_para_vigas`).
"""
from __future__ import annotations

import copy
import json
import math
import os
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from estructo.criterios import POR_CHAVE, afetados
from estructo.modelo import Criterio, Material, Projeto, novo_id
from estructo.modelo.arquivo_provisorio import ArquivoInvalido, _construir, migrar_flecha_para_vigas

FORMATO = "estructo-biblioteca-provisoria"
VERSAO_FORMATO = 2
VERSOES_LIDAS = (1, 2)   # 1: anterior ao C.10.1b (flecha única para vigas e lajes)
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


def _numero(valor) -> bool:
    return isinstance(valor, (int, float)) and not isinstance(valor, bool) and math.isfinite(valor)


def _conferir_material(m: Material, caminho: str) -> None:
    """Tipos dos campos do material (leitura estrita; a faixa normativa fica no `validar`)."""
    for campo in ("nome", "tipo", "agregado", "id"):
        if not isinstance(getattr(m, campo), str):
            raise ArquivoInvalido(f"{caminho}.{campo}: esperado texto")
    for campo in ("resistencia", "peso_especifico"):
        if not _numero(getattr(m, campo)):
            raise ArquivoInvalido(f"{caminho}.{campo}: esperado número")
    if m.modulo is not None and not _numero(m.modulo):
        raise ArquivoInvalido(f"{caminho}.modulo: esperado número ou null")
    if not isinstance(m.origens, dict) or not all(isinstance(k, str) and isinstance(v, str)
                                                  for k, v in m.origens.items()):
        raise ArquivoInvalido(f"{caminho}.origens: esperado objeto de textos")


def _conferir_criterio(c: Criterio, caminho: str) -> None:
    for campo in ("chave", "escopo", "alvo", "autor", "data", "id"):
        if not isinstance(getattr(c, campo), str):
            raise ArquivoInvalido(f"{caminho}.{campo}: esperado texto")
    d = POR_CHAVE.get(c.chave)
    if d is None:
        raise ArquivoInvalido(f"{caminho}.chave: critério desconhecido ({c.chave})")
    if c.escopo != "escritório":
        raise ArquivoInvalido(f"{caminho}: biblioteca só leva critérios de escopo escritório")
    if not _numero(c.valor):
        raise ArquivoInvalido(f"{caminho}.valor: esperado número")
    if not d.valido(c.valor):
        raise ArquivoInvalido(f"{caminho}.valor: {d.rotulo} fora da faixa {d.minimo:g} a {d.maximo:g}")


def _lista(bruto: dict, campo: str) -> list:
    valor = bruto.get(campo, [])
    if not isinstance(valor, list):
        raise ArquivoInvalido(f"biblioteca.{campo}: esperado lista")
    return valor


def abrir(caminho: str | os.PathLike, avisos: list[str] | None = None) -> Biblioteca:
    """Lê a biblioteca. `avisos`, se dado, recebe (append) os avisos de leitura (migração D-06)."""
    try:
        dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    except json.JSONDecodeError as erro:
        raise ArquivoInvalido(f"JSON inválido: {erro}") from erro
    except UnicodeDecodeError as erro:
        raise ArquivoInvalido(f"arquivo não está em UTF-8: {erro}") from erro
    if not isinstance(dados, dict) or dados.get("formato") != FORMATO:
        raise ArquivoInvalido("não é uma biblioteca do Estructo")
    versao = dados.get("versao_formato")
    if isinstance(versao, bool) or versao not in VERSOES_LIDAS:
        raise ArquivoInvalido(f"versão de formato {versao} não suportada")
    original = dados.get("biblioteca")
    if original is None:
        original = {}
    if not isinstance(original, dict):
        raise ArquivoInvalido("biblioteca: esperado objeto")
    bruto = dict(original)
    try:
        bruto["materiais"] = [_construir(Material, m, f"materiais[{i}]") for i, m in enumerate(_lista(bruto, "materiais"))]
        bruto["criterios"] = [_construir(Criterio, c, f"criterios[{i}]") for i, c in enumerate(_lista(bruto, "criterios"))]
        biblioteca = _construir(Biblioteca, bruto, "biblioteca")
    except TypeError as erro:
        raise ArquivoInvalido(str(erro)) from erro
    if not isinstance(biblioteca.nome, str):
        raise ArquivoInvalido("biblioteca.nome: esperado texto")
    for i, m in enumerate(biblioteca.materiais):
        _conferir_material(m, f"materiais[{i}]")
    nomes = [m.nome for m in biblioteca.materiais]
    for i, m in enumerate(biblioteca.materiais):
        if nomes.count(m.nome) > 1:
            raise ArquivoInvalido(f"materiais[{i}].nome: material repetido ({m.nome})")
    vistas = set()
    for i, c in enumerate(biblioteca.criterios):
        _conferir_criterio(c, f"criterios[{i}]")
        if c.chave in vistas:
            raise ArquivoInvalido(f"criterios[{i}].chave: critério repetido ({c.chave})")
        vistas.add(c.chave)
    if versao == 1:   # migração depois da validação: a cópia herda um valor já conferido
        biblioteca.criterios, aviso = migrar_flecha_para_vigas(biblioteca.criterios)
        if aviso and avisos is not None:
            avisos.append(aviso)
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
        acao = "novo" if atual is None else ("igual" if atual.valor == c.valor else "substitui")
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
            novo.id = novo_id()   # entra por acréscimo: id novo, para não colidir com o projeto
            materiais.append(novo)
    chaves = {c.chave for c in biblioteca.criterios}
    criterios = [copy.deepcopy(c) for c in projeto.criterios if not (c.escopo == "escritório" and c.chave in chaves)]
    for c in biblioteca.criterios:
        novo = copy.deepcopy(c)
        novo.id = novo_id()       # idem: o id da biblioteca pode existir no projeto em outro escopo
        criterios.append(novo)
    return materiais, criterios


# HIPÓTESE conservadora: o material (fck/fyk, E, peso específico) entra na rigidez, no peso próprio
# e nas resistências; material novo ou substituído invalida todos os resultados do catálogo.
RESULTADOS_MATERIAL = tuple(afetados(POR_CHAVE))


def afetados_por_aplicacao(projeto: Projeto, biblioteca: Biblioteca) -> list[str]:
    """Resultados invalidados ao aplicar `biblioteca` em `projeto`, sem repetição.

    Só contam os critérios que mudam (acao "novo" ou "substitui"; "igual" não invalida) e os
    materiais novos ou substituídos."""
    diferencas = [d for d in comparar(projeto, biblioteca) if d.acao != "igual"]
    if any(d.tipo == "material" for d in diferencas):
        return list(RESULTADOS_MATERIAL)
    return afetados({d.chave for d in diferencas if d.tipo == "critério"})
