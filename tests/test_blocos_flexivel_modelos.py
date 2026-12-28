"""Q.7c: grelha (R3) e placa (R4) sobre molas × sólido (R5) no bloco flexível (`comparacao.quadro_flexivel`).

Oráculos independentes:
- limite rígido à mão (Nokkentved, estacas verticais iguais e bloco indeformável): bloco de 2,00 m sobre 4 estacas a
  2,40 m, pilar fora do centro (0,30; 0,20) com N = 2000, Mx = 150 e My = −200 kN·m, sem peso próprio. Momentos no
  centro das estacas: My' = My + N·0,30 = 400; Mx' = Mx − N·0,20 = −250 (a convenção de `reacoes`: Mx positivo
  comprime as estacas de y negativo); Σx² = Σy² = 4·1,2² = 5,76.
  Ri = N/4 + My'·xi/Σx² − Mx'·yi/Σy² → E1 (−1,2; −1,2) = 500 − 83,33 − 52,08 = 364,58; E2 (1,2; −1,2) = 531,25;
  E3 (1,2; 1,2) = 635,42; E4 (−1,2; 1,2) = 468,75. Os três modelos têm de dar isso a 0,5 %.
- equilíbrio à mão no bloco flexível de dois pilares: ΣR = ΣN + γg·25·3,70·1,90·0,60 e ΣR·x = Σ N·x + My em cada
  modelo (R3, R4 e R5), com as reações em x = −1,5; 0; 1,5.
"""
from __future__ import annotations

import pytest

from estructo import unidades as un
from estructo.fundacoes.blocos import comparacao as cp
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo


def _ret(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def test_limite_rigido_nokkentved_a_mao():
    est = tuple(Estaca(f"E{i}", x, y, 0.40, rigidez_axial=2e5)
                for i, (x, y) in enumerate([(-1.2, -1.2), (1.2, -1.2), (1.2, 1.2), (-1.2, 1.2)], 1))
    b = Bloco("R", _ret(-1.6, -1.6, 1.6, 1.6), 2.0, est, (PilarNoBloco("P1", 0.3, 0.2, retangulo(0.4, 0.4)),),
              fck=30.0)
    c = Carregamento("c", {"P1": Esforcos(N=2000.0, Mx=150.0, My=-200.0)}, False, 1.0)
    q = cp.quadro_flexivel(b, c, passo=0.5)
    mao = (364.58, 531.25, 635.42, 468.75)
    for nome in ("R3", "R4", "R5"):
        assert q.colunas[nome] == pytest.approx(mao, rel=5e-3), nome


@pytest.fixture(scope="module")
def dois():
    est = tuple(Estaca(f"E{i}", x, y, 0.40, rigidez_axial=1e6)
                for i, (x, y) in enumerate([(x, y) for y in (-0.6, 0.6) for x in (-1.5, 0.0, 1.5)], 1))
    b = Bloco("D", _ret(-1.85, -0.95, 1.85, 0.95), 0.60, est,
              (PilarNoBloco("P1", -0.9, 0.0, retangulo(0.40, 0.20)), PilarNoBloco("P2", 0.9, 0.0, retangulo(0.40, 0.20))),
              fck=30.0)
    c = Carregamento("c", {"P1": Esforcos(N=1200.0), "P2": Esforcos(N=1200.0, My=80.0)}, True, 1.4)
    return b, c, cp.quadro_flexivel(b, c, passo=0.10)


def test_equilibrio_a_mao_nos_tres_modelos(dois):
    b, c, q = dois
    xs = [e.x for e in b.estacas]
    peso = 1.4 * 25.0 * 3.70 * 1.90 * 0.60
    for nome in ("R3", "R4", "R5"):
        R = q.colunas[nome]
        assert sum(R) == pytest.approx(2400.0 + peso, rel=1e-6), nome
        # momento em torno de y no centro (peso centrado): Σ R·x = N1·(−0,9) + N2·0,9 + My
        assert sum(r * x for r, x in zip(R, xs)) == pytest.approx(-1080.0 + 1080.0 + 80.0, abs=0.5), nome


def test_diferencas_pela_definicao(dois):
    _b, _c, q = dois
    r5 = q.colunas["R5"]
    for nome in ("R3", "R4"):
        difs = [abs(a - z) for a, z in zip(q.colunas[nome], r5)]
        k = max(range(len(difs)), key=difs.__getitem__)
        assert q.diferencas[nome] == pytest.approx((difs[k] / max(r5), q.estacas[k]))


def test_aba_grelha_e_placa_na_janela(dois, qtbot):
    """A aba «Grelha e placa» do visualizador do sólido mostra as colunas do quadro, com Δ = (R − R5)/máx R5."""
    from estructo_ui.blocos.campo_tensoes import JanelaBlocoFlexivel
    b, c, q = dois
    j = JanelaBlocoFlexivel(b, c, passo=0.10)
    qtbot.addWidget(j)
    j.comparar_modelos()
    t = j.tab_modelos
    assert t.rowCount() == len(b.estacas)
    for k in range(t.rowCount()):
        r5, r3 = (un.para_interna(un.ler_numero(t.item(k, c).text()), "forca", un.unidade_de_apresentacao("forca"))
                  for c in (1, 2))                               # a tabela fica na unidade da tela
        assert r5 == pytest.approx(j.resultado.solido.reacoes[b.estacas[k].id][2], abs=0.6)   # o sólido da janela
        assert r3 == pytest.approx(q.colunas["R3"][k], abs=0.6)
    assert "R3: máx." in j.nota_modelos.text()


def test_aba_armaduras_b3_b2_solido(dois, qtbot):
    """Q.5g2: a aba «Armaduras B3, B2 e sólido» mostra as três linhas do `comparacao.quadro_armaduras` da combinação."""
    from estructo_ui.blocos.campo_tensoes import JanelaBlocoFlexivel
    b, c, _q = dois
    j = JanelaBlocoFlexivel(b, c, passo=0.10)
    qtbot.addWidget(j)
    j.comparar_armaduras()
    t = j.tab_armaduras
    assert [t.item(k, 0).text().split(" —")[0] for k in range(t.rowCount())] == ["B3", "B2", "B4"]
    b4 = j.quadro_armaduras[2]
    assert b4.as_x is not None and t.item(2, 1).text() == f"{b4.as_x:.2f}".replace(".", ",")
