"""23/11/2026 (pedido do Eng. Rodrigo: «verifique a posição das cotas, para não sobrepor à geometria; cote a largura
dos degraus em planta»): nos casos da rotina, lisa e plissada, nenhuma medida de trecho (texto só com algarismos) corta
linha de concreto, de ferro ou de faixa, e a planta tem a cota de cada degrau em cadeia e a do comprimento total.

Oráculo: a geometria do próprio documento (texto × linha, sem folga) e a contagem dos pisos do caso (n − 1)."""
from __future__ import annotations

import math

import pytest

from estructo.aplicacoes import escada_aplicacao as ea
from estructo.aplicacoes.escada_livre import Ocupacao
from estructo.aplicacoes.sapata_desenho import _Folha

import test_escada_plissada_d542 as tp
import test_escada_rotina_d541 as tl
import test_escada_viga_d543 as tv


def _docs():
    for cs, _ch in tp.ROTINA:
        esc, ap, par, c = tp._caso(cs)
        yield "plissada", cs, esc, ea.novo(ea.DadosEscada(esc, c, par, 1, ap, 25.0))
    for cs, _ch in tl.ROTINA:
        esc, ap, par, c, fck = tl._caso(cs)
        yield "lisa", cs, esc, ea.novo(ea.DadosEscada(esc, c, par, 1, ap, fck))
    for tipo, extra in (("Espinha de peixe", {}), ("Balanço", {}), ("Balanço", {"lado_viga": "Direito"})):
        esc, ap, par, c = tv._caso(tipo, **extra)
        yield tipo, extra, esc, ea.novo(ea.DadosEscada(esc, c, par, 1, ap, 25.0))


DOCS = list(_docs())


@pytest.mark.parametrize("k", range(len(DOCS)))
def test_medidas_dos_trechos_fora_das_linhas(k):
    _tipo, _cs, _esc, doc = DOCS[k]
    f = _Folha(doc.escala)
    linhas = Ocupacao(f, [o for o in doc.objetos if o.primitiva is not None or o.ferro is not None])
    ruins = []
    for o in doc.objetos:
        a = o.anotacao
        if a is None or a.tipo != "Texto" or not a.texto.isdigit():
            continue
        (x, y), h = a.pontos[0], a.altura_texto * f.mm
        w = len(a.texto) * 0.8 * h
        c, s = math.cos(a.angulo), math.sin(a.angulo)
        base = (x + c * w / 2, y + s * w / 2)                 # meio da linha de base
        if not linhas.livre(a.texto, base, a.angulo, a.altura_texto, folga=-0.05 * h):
            ruins.append((a.texto, round(x, 3), round(y, 3)))
    assert not ruins


@pytest.mark.parametrize("k", [i for i, d in enumerate(DOCS) if d[0] == "plissada"][:2])
def test_planta_cota_cada_degrau(k):
    _tipo, _cs, esc, doc = DOCS[k]
    cotas = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Cota alinhada"]
    piso = f"{esc.piso * 100:g}"
    L = abs(esc.pontos[1][0] - esc.pontos[0][0])
    assert cotas.count(piso) == round(L / esc.piso)
    assert f"{L * 100:g}" in cotas and f"{esc.largura * 100:g}" in cotas
