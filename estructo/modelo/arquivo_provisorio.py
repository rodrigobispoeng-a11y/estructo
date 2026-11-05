"""Salvar e abrir projeto em JSON **provisório** (C.1).

O formato definitivo sai do ADR de persistência do G01. Este arquivo se identifica como
provisório, tem versão de formato e é lido de forma estrita: campo desconhecido ou versão
diferente é erro explícito, nunca adivinhação. Campo ausente assume o padrão da classe
(ex.: `Edificio.modelo_estrutural` em arquivos anteriores ao C.9.1 abre como Modelo IV;
`Edificio.titulo`, `descricao`, `criado_em`, `modificado_em` e `Projeto.numero`, anteriores ao
C.9.3, abrem vazios, isto é, data desconhecida; os campos do C.9.5, classe de consequência,
ATP e vida útil, abrem com CC3, sem ATP e 50 anos). Valor
fora da lista permitida (norma, tipo de pavimento, modelo estrutural) é lido como está e apontado
por `validar` com o caminho do campo, deixando o projeto incompleto.
"""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, fields
from pathlib import Path
from typing import Any

from estructo.modelo import (
    Corpo, Criterio, Edificio, Incendio, Junta, Material, Obra, Pavimento, Projeto, RegiaoDurabilidade, Secao,
)

FORMATO = "estructo-projeto-provisorio"
VERSAO_FORMATO = 1
AVISO = "Formato provisório até o ADR de persistência (G01). Pode mudar sem conversão automática."
EXTENSAO = ".estructo.json"


class ArquivoInvalido(ValueError):
    pass


def para_dicionario(projeto: Projeto) -> dict[str, Any]:
    return {"formato": FORMATO, "versao_formato": VERSAO_FORMATO, "aviso": AVISO,
            "incompleto": projeto.incompleto(), "projeto": asdict(projeto)}


def _construir(classe, dados: dict[str, Any], caminho: str):
    if not isinstance(dados, dict):
        raise ArquivoInvalido(f"{caminho}: esperado objeto")
    conhecidos = {f.name for f in fields(classe)}
    desconhecidos = set(dados) - conhecidos
    if desconhecidos:
        raise ArquivoInvalido(f"{caminho}: campos desconhecidos {sorted(desconhecidos)}")
    return classe(**dados)


def de_dicionario(dados: dict[str, Any]) -> Projeto:
    if not isinstance(dados, dict) or dados.get("formato") != FORMATO:
        raise ArquivoInvalido("não é um arquivo de projeto do Estructo")
    if dados.get("versao_formato") != VERSAO_FORMATO:
        raise ArquivoInvalido(f"versão de formato {dados.get('versao_formato')} não suportada "
                              f"(esta versão lê {VERSAO_FORMATO})")
    original = dados.get("projeto")
    if original is None:
        original = {}
    if not isinstance(original, dict):
        raise ArquivoInvalido("projeto: esperado objeto")
    bruto = dict(original)
    try:
        bruto["obra"] = _construir(Obra, bruto.get("obra", {}), "obra")
        bruto["edificios"] = [
            _construir(Edificio, {
                **e,
                "pavimentos": [_construir(Pavimento, p, f"edificios[{i}].pavimentos[{k}]")
                               for k, p in enumerate(e.get("pavimentos", []))],
                "corpos": [_construir(Corpo, c, f"edificios[{i}].corpos[{k}]")
                           for k, c in enumerate(e.get("corpos", []))],
                "juntas": [_construir(Junta, j, f"edificios[{i}].juntas[{k}]")
                           for k, j in enumerate(e.get("juntas", []))]},
                f"edificios[{i}]")
            for i, e in enumerate(bruto.get("edificios", []))]
        bruto["materiais"] = [_construir(Material, m, f"materiais[{i}]") for i, m in enumerate(bruto.get("materiais", []))]
        bruto["secoes"] = [_construir(Secao, s, f"secoes[{i}]") for i, s in enumerate(bruto.get("secoes", []))]
        if "regioes" in bruto:
            bruto["regioes"] = [_construir(RegiaoDurabilidade, r, f"regioes[{i}]") for i, r in enumerate(bruto["regioes"])]
        if "incendio" in bruto:
            bruto["incendio"] = _construir(Incendio, bruto["incendio"], "incendio")
        bruto["criterios"] = [_construir(Criterio, c, f"criterios[{i}]") for i, c in enumerate(bruto.get("criterios", []))]
        return _construir(Projeto, bruto, "projeto")
    except TypeError as erro:  # tipo errado dentro de um campo
        raise ArquivoInvalido(str(erro)) from erro


def salvar(projeto: Projeto, caminho: str | os.PathLike) -> Path:
    """Grava de forma atômica (arquivo temporário + troca), para não corromper o original."""
    destino = Path(caminho)
    texto = json.dumps(para_dicionario(projeto), ensure_ascii=False, indent=2, allow_nan=False)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=destino.parent, suffix=".tmp",
                                     delete=False) as temporario:
        temporario.write(texto)
        nome_temporario = temporario.name
    os.replace(nome_temporario, destino)
    return destino


def abrir(caminho: str | os.PathLike) -> Projeto:
    try:
        dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    except json.JSONDecodeError as erro:
        raise ArquivoInvalido(f"JSON inválido: {erro}") from erro
    except UnicodeDecodeError as erro:
        raise ArquivoInvalido(f"arquivo não está em UTF-8: {erro}") from erro
    return de_dicionario(dados)
