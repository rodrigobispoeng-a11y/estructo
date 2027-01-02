"""As marcas pela função no lugar das do arquivo do Tekla (AS.2y, D-4583): PM.1 é o primeiro conjunto de pilar e pm1, o perfil dele. Sem Qt.

Maiúscula com ponto é conjunto, o que se monta; minúscula sem ponto é peça simples, o que se corta. A peça que vai sozinha para a obra é as duas coisas: TÇ.1 na
montagem e tç1 na fabricação. A correspondência com a marca do arquivo fica gravada, e na revisão dele cada peça continua com o código que tinha.
"""
from __future__ import annotations

import re
from dataclasses import replace

import numpy as np

from estructo.aco import numeracao as nu
from estructo.modelo import pecas_detalhadas as pd

PILAR, VIGA, TESOURA, TERCA, LONGARINA, VERTICAL, DA_COBERTURA, AGULHA, CORRENTE, MAO_FRANCESA, CANTONEIRA, CHAPA, CHUMBADOR, ESCADA, OUTRA = \
    "PM", "VM", "TS", "TÇ", "LG", "CV", "CC", "AG", "CR", "MF", "CL", "CH", "CB", "ES", "PC"
ORDEM = (PILAR, VIGA, TESOURA, TERCA, LONGARINA, VERTICAL, DA_COBERTURA, AGULHA, CORRENTE, MAO_FRANCESA, CANTONEIRA, CHAPA, CHUMBADOR, ESCADA, OUTRA)
PELO_NOME = ((r"corrente r[ií]gida|agulha", AGULHA), (r"corrente", CORRENTE), (r"m[ãa]o.francesa", MAO_FRANCESA), (r"ter[çc]a", TERCA), (r"longarina", LONGARINA),
             (r"treli[çc]a|tesoura", TESOURA), (r"meio banzo|viga", VIGA), (r"pilar", PILAR), (r"cantoneira", CANTONEIRA), (r"chapa|nervura", CHAPA))
DE_PE = 0.35                     # seno: o contraventamento mais em pé que isto (20°) é vertical
NA_PAREDE = 0.05                 # seno: em planta, paralelo às vigas, longarinas e terças (3°): mesmo deitado, é o do plano de uma parede
CONJUNTOS, PECAS, DO_ARQUIVO = "conjuntos", "pecas", "arquivo"


def funcao(p: pd.PecaDetalhada, direcoes=()) -> str:
    """O prefixo do conjunto; `direcoes`: as do edifício em planta (`_direcoes`). Vazio no que não leva marca, como a porca e a arruela."""
    from estructo.aco import tipo_da_peca
    tipo = p.partes[0].tipo if p.partes else ""
    if tipo == pd.CHUMBADOR:
        return CHUMBADOR
    if tipo not in (pd.PERFIL, pd.CHAPA):
        return ""
    if re.match(r"contravent", p.nome, re.IGNORECASE):
        return DA_COBERTURA if _na_cobertura(p, direcoes) else VERTICAL
    for padrao, prefixo in PELO_NOME:
        if re.match(padrao, p.nome, re.IGNORECASE):
            return prefixo
    if tipo == pd.CHAPA:
        return CHAPA
    return {pd.PILAR: PILAR, pd.VIGA: VIGA, pd.ESCADA: ESCADA, tipo_da_peca.TRELICA: TESOURA}.get(tipo_da_peca.nome(p), OUTRA)


def _eixo(p: pd.PecaDetalhada) -> np.ndarray | None:
    """A direção da primeira peça dele no edifício."""
    from estructo.aco.pecas_exatas import eixo_do_perfil
    faces = [np.asarray(f, float) for f in p.partes[0].faces if len(f)] if p.partes else []
    return p.lugares[0].R @ eixo_do_perfil(faces) if faces and p.lugares else None


def _direcoes(pecas) -> list[np.ndarray]:
    """As direções em planta das vigas, das longarinas e das terças."""
    return em_planta(e for p in pecas if p.partes and p.partes[0].tipo == pd.PERFIL and funcao(p) in (VIGA, LONGARINA, TERCA) and (e := _eixo(p)) is not None)


def em_planta(eixos) -> list[np.ndarray]:
    """As direções diferentes dos eixos em planta; o em pé não conta."""
    saida: list[np.ndarray] = []
    for e in eixos:
        if (n := float(np.hypot(*e[:2]))) > 0.5:
            d = e[:2] / n
            if all(abs(d[0] * q[1] - d[1] * q[0]) > NA_PAREDE / 2 for q in saida):
                saida.append(d)
    return saida


def _na_cobertura(p: pd.PecaDetalhada, direcoes) -> bool:
    e = _eixo(p)
    return e is not None and atravessado(e, direcoes)


def atravessado(e, direcoes) -> bool:
    """O contraventamento do plano da cobertura: deitado e, em planta, atravessado. O das paredes, mesmo pouco inclinado, é paralelo a elas."""
    if abs(float(e[2])) >= DE_PE:
        return False
    d = e[:2] / np.hypot(*e[:2])
    return all(abs(float(d[0] * q[1] - d[1] * q[0])) > NA_PAREDE for q in direcoes)


def _ordem(codigo: str) -> tuple:
    letras, n, _ = nu.ordem_da_marca(codigo)
    letras = letras.rstrip(".").upper()
    return ORDEM.index(letras) if letras in ORDEM else len(ORDEM), n, codigo


class _Numeros:
    """O próximo número livre de cada prefixo. Número já usado não volta, nem o da peça que saiu na revisão."""

    def __init__(self, usados) -> None:
        self.usados = set(usados)

    def dar(self, prefixo: str, preferido: int = 0) -> str:
        codigo = f"{prefixo}{preferido}"
        if not preferido or codigo in self.usados:
            codigo = f"{prefixo}{1 + max((n for letras, n, _m in map(nu.ordem_da_marca, self.usados) if letras == prefixo), default=0)}"
        self.usados.add(codigo)
        return codigo


def dar(d: pd.DetalhamentoMetalico, antes: pd.DetalhamentoMetalico | None = None, reservadas=()) -> None:
    """Troca as marcas de `d`, já separadas, pelas da função. `antes`: a revisão anterior, com os códigos dela."""
    velhos = antes.codigos if antes is not None else {}
    conjuntos, pecas = dict(velhos.get(CONJUNTOS, {})), dict(velhos.get(PECAS, {}))
    numeros = _Numeros({*conjuntos.values(), *pecas.values(), *reservadas})
    direcoes = _direcoes(d.pecas)
    em_ordem = sorted(((f, p) for p in d.pecas if p.marca and (f := funcao(p, direcoes))), key=lambda x: (ORDEM.index(x[0]), x[1].nome, x[1].partes[0].nome))
    for f, p in em_ordem:
        if p.marca not in conjuntos:
            conjuntos[p.marca] = numeros.dar(f + ".")
    for principal in (True, False):                          # a principal, primeiro: pm1 é o perfil do PM.1
        for f, p in em_ordem:
            for x in p.partes[:1] if principal else p.partes[1:]:
                if x.marca and x.marca not in pecas:
                    pecas[x.marca] = numeros.dar((CHAPA if x.tipo == pd.CHAPA else f).lower(), nu.ordem_da_marca(conjuntos[p.marca])[1] if principal else 0)
    for p in d.pecas:
        p.marca = conjuntos.get(p.marca, p.marca)
        for x in p.partes:
            x.marca = pecas.get(x.marca, x.marca)
    d.aposentadas = sorted({*(conjuntos.get(m) or pecas.get(m, m) for m in d.aposentadas)})
    d.codigos = {CONJUNTOS: conjuntos, PECAS: pecas, DO_ARQUIVO: {"prefixo": d.prefixo}}
    d.prefixo = ""
    d.pecas.sort(key=lambda p: (pd.ELEMENTOS.index(p.elemento), _ordem(p.marca)))


def como_no_arquivo(d: pd.DetalhamentoMetalico) -> pd.DetalhamentoMetalico:
    """O detalhamento com as marcas do arquivo de volta, para comparar com a revisão dele."""
    conjuntos, pecas = ({c: m for m, c in d.codigos.get(k, {}).items()} for k in (CONJUNTOS, PECAS))
    return replace(d, prefixo=d.codigos.get(DO_ARQUIVO, {}).get("prefixo", ""), aposentadas=[conjuntos.get(m) or pecas.get(m, m) for m in d.aposentadas],
                   pecas=[replace(p, marca=conjuntos.get(p.marca, p.marca), partes=[replace(x, marca=pecas.get(x.marca, x.marca)) for x in p.partes]) for p in d.pecas])


__all__ = ["como_no_arquivo", "dar", "funcao"]
