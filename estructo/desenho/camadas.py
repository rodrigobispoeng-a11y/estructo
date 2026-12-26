"""Tabelas de conversão de camadas para exportação CAD (D.2, PLANEJAMENTO 13.5). Sem Qt.

Lê o `LAYERST.DAT` do TQS: texto CSV, uma regra por linha, `NOME,nível_TQS,campo3,cor`.
- NOME: camada final no CAD; vários níveis podem ir para a mesma camada.
- nível_TQS: número da camada no TQS.
- campo3: guardado como veio; hipótese "tipo de linha" sem uso: desde 08/11/2026 o LAYERST.DAT só serve para importar o arquivo único de conversão (DUVIDAS D-05).
- cor: índice de cor do AutoCAD (ACI, 1 a 255).

Há uma tabela por tipo de desenho e ela é escolhida pelo tipo, nunca aplicada de forma global:
os números de nível se repetem com significados diferentes (6 = PILHACH nas formas, FERRO nas
armaduras). A de armaduras vale para a prancha de plotagem (níveis 1–14), não para o desenho de
elemento (200–255): `docs/desenho/PADRAO-DESENHO-ARMACAO.md` seção 3.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

TIPOS_DESENHO = ("formas", "armaduras")
_NOME_VALIDO = re.compile(r"^[A-Za-z0-9_$\-]+$")   # caracteres aceitos em nome de camada DXF sem aspas


class ArquivoCamadasInvalido(ValueError):
    pass


@dataclass(frozen=True)
class RegraCamada:
    nome: str
    nivel: int
    campo3: int
    cor: int
    linha: int = 0        # linha do arquivo de origem (para mensagens)


@dataclass
class TabelaCamadas:
    tipo: str
    regras: list[RegraCamada] = field(default_factory=list)
    origem: str = ""      # caminho do arquivo importado

    def camada(self, nivel: int) -> str | None:
        """Camada CAD do nível TQS; None se a tabela não tem regra para ele."""
        for r in self.regras:
            if r.nivel == nivel:
                return r.nome
        return None

    def cor(self, nivel: int) -> int | None:
        for r in self.regras:
            if r.nivel == nivel:
                return r.cor
        return None

    def por_destino(self) -> dict[str, list[int]]:
        """Camada CAD → níveis TQS que vão para ela, na ordem do arquivo."""
        destinos: dict[str, list[int]] = {}
        for r in self.regras:
            destinos.setdefault(r.nome, []).append(r.nivel)
        return destinos

    def para_texto(self) -> str:
        return "".join(f"{r.nome},{r.nivel},{r.campo3},{r.cor}\r\n" for r in self.regras)


def ler_texto(texto: str, tipo: str, origem: str = "") -> TabelaCamadas:
    """Leitura estrita: linha vazia é ignorada; qualquer outra linha fora do formato é erro com o
    número da linha. Nível repetido na mesma tabela é erro (a conversão ficaria ambígua)."""
    if tipo not in TIPOS_DESENHO:
        raise ValueError(f"tipo de desenho desconhecido: {tipo}")
    regras: list[RegraCamada] = []
    vistos: dict[int, int] = {}
    for numero, bruta in enumerate(texto.lstrip("﻿").splitlines(), start=1):
        linha = bruta.strip()
        if not linha:
            continue
        partes = [p.strip() for p in linha.split(",")]
        if len(partes) != 4:
            raise ArquivoCamadasInvalido(f"linha {numero}: esperado NOME,nível,campo3,cor ({len(partes)} campos)")
        nome, *numeros = partes
        if not nome or not _NOME_VALIDO.match(nome):
            raise ArquivoCamadasInvalido(f"linha {numero}: nome de camada inválido '{nome}'")
        try:
            nivel, campo3, cor = (int(x) for x in numeros)
        except ValueError:
            raise ArquivoCamadasInvalido(f"linha {numero}: nível, campo3 e cor devem ser inteiros") from None
        if nivel < 0:
            raise ArquivoCamadasInvalido(f"linha {numero}: nível negativo")
        if not 1 <= cor <= 255:
            raise ArquivoCamadasInvalido(f"linha {numero}: cor {cor} fora do ACI (1 a 255)")
        if nivel in vistos:
            raise ArquivoCamadasInvalido(f"linha {numero}: nível {nivel} já definido na linha {vistos[nivel]}")
        vistos[nivel] = numero
        regras.append(RegraCamada(nome, nivel, campo3, cor, numero))
    if not regras:
        raise ArquivoCamadasInvalido("arquivo sem regras")
    return TabelaCamadas(tipo, regras, origem)


def ler_arquivo(caminho: str | Path, tipo: str) -> TabelaCamadas:
    dados = Path(caminho).read_bytes()
    try:
        texto = dados.decode("utf-8")
    except UnicodeDecodeError:
        texto = dados.decode("cp1252")   # arquivos do TQS no Windows
    return ler_texto(texto, tipo, str(caminho))


def converter(tabelas: dict[str, TabelaCamadas], tipo: str, nivel: int) -> str | None:
    """Camada final de um nível no desenho do tipo dado. Sem tabela para o tipo: None."""
    if tipo not in TIPOS_DESENHO:
        raise ValueError(f"tipo de desenho desconhecido: {tipo}")
    tabela = tabelas.get(tipo)
    return tabela.camada(nivel) if tabela else None
