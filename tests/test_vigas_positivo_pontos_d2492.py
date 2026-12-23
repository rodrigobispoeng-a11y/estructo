"""D-2492 (VI.11c3e): o Md positivo do vão é o maior da envoltória lido nos 13 pontos entre os eixos dos apoios, como o
«M.[+] Max» do RELGER do TQS V26 (a «Abcis.» do RELGER é sempre um dos 13 pontos: 208, 250 e 291 cm num vão de 5 m da
obra-padrão = 5, 6 e 7 × 500/12). Na Piso 2 V5 vão 5 da obra-padrão o pico da envoltória (viga que apoia em s = 2,805 m)
fica entre os pontos 6 e 7: Estructo 34,10 kN·m no pico, TQS 2,4 tf·m no ponto 7 (As 1,77 cm²).

Conta à mão: vão de 5 m entre eixos (apoios de 20 cm, eixos em 0 e 5 m), diagrama de ELU linear por trechos
(0; 0), (2,7; 30), (5; 0) kN·m (carga concentrada em 2,7 m). Os 13 pontos ficam em i·5/12 m; os vizinhos do pico:
    ponto 6, s = 2,5:    30·2,5/2,7          = 27,7778 kN·m;
    ponto 7, s = 2,9167: 30·(5 − 2,9167)/2,3 = 27,1739 kN·m.
Com o critério em 13: Md = 27,7778 em s = 2,5; em 0 (antes): o pico, 30 kN·m em s = 2,7.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga


def _positivo(pontos: int):
    ap = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 4.9, 5.1))
    ent = VigaEntrada("V5", "V5", 0.15, 0.50, 5.0, ap, (VaoViga(1, 0.1, 4.9, ap[0], ap[1]),))
    xs, ms = (0.0, 2.7, 5.0), (0.0, 30.0, 0.0)
    esf = EsforcoViga("V5", DIGITADO, (DiagramaViga("ELU1", ELU, xs, ms, tuple(0.0 for _ in xs)),))
    par = replace(dm.ParametrosViga(fck=30.0, fyk=500.0), positivo_pontos_leitura=pontos)
    return next(s for s in dm.dimensionar_viga(ent, esf, par).flexao if s.rotulo == "Vão 1")


def test_contas_a_mao():
    assert 30.0 * 2.5 / 2.7 == pytest.approx(27.7778, abs=1e-4)
    assert 30.0 * (5.0 - 35.0 / 12.0) / 2.3 == pytest.approx(27.1739, abs=1e-4)


def test_positivo_nos_13_pontos():
    sec = _positivo(13)
    assert sec.s == pytest.approx(2.5)
    assert sec.md == pytest.approx(27.7778, abs=1e-3)


def test_ponta_com_salto_de_momento_le_o_lado_de_dentro():
    """VI.11d2s6 (EST-OP-TRANS-5, Piso 2, V5 no P20, que nasce na viga): o momento salta no eixo do pilar. RELDTFPS, em
    tf·cm: o vão da esquerda acaba em 311 e o da direita começa em 269; cada vão fica com o seu."""
    ap = (ApoioViga("P9", PILAR, -0.1, 0.1), ApoioViga("P20", PILAR, 2.9, 3.1), ApoioViga("P10", PILAR, 5.9, 6.1))
    ent = VigaEntrada("V5", "V5", 0.15, 0.50, 6.0, ap,
                      (VaoViga(1, 0.1, 2.9, ap[0], ap[1]), VaoViga(2, 3.1, 5.9, ap[1], ap[2])))
    xs, ms = (0.0, 3.0, 3.0, 6.0), (0.0, 31.1, 26.9, 0.0)
    esf = EsforcoViga("V5", DIGITADO, (DiagramaViga("ELU1", ELU, xs, ms, tuple(0.0 for _ in xs)),))
    par = replace(dm.ParametrosViga(fck=30.0, fyk=500.0), positivo_pontos_leitura=13)
    md = {s.rotulo: (s.s, s.md) for s in dm.dimensionar_viga(ent, esf, par).flexao if s.rotulo.startswith("Vão")}
    assert md["Vão 1"] == (pytest.approx(3.0), pytest.approx(31.1, abs=1e-3))
    assert md["Vão 2"] == (pytest.approx(3.0), pytest.approx(26.9, abs=1e-3))


def test_sem_o_criterio_o_pico():
    sec = _positivo(0)
    assert sec.s == pytest.approx(2.7)
    assert sec.md == pytest.approx(30.0, abs=1e-6)


def test_criterio_padrao():
    from estructo.criterios.catalogo.vigas import CRITERIOS
    por_chave = {c.chave: c for c in CRITERIOS}
    assert por_chave["vigas_positivo_pontos_leitura"].padrao == 13         # ligado com o d′ mínimo do positivo (D-2495)
