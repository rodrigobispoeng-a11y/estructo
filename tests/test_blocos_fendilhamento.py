"""Q.6d: fendilhamento sob cada pilar (`fendilhamento.calcular`), à mão.

Bloco 3,70 × 1,90 × 0,60 (x de −1,85 a 1,85; y de −0,95 a 0,95), P1 40 × 20 em x = −0,9 e P2 40 × 20 em x = 0,9,
Nd = 1200 kN cada; T = 0,25·Nd·(1 − a/b) (Mörsch; Leonhardt e Mönnig, vol. 2), fyd = 500/1,15 = 434,78 MPa.
- P1 em x: até a face, 2·(−0,9 + 1,85) = 1,90; até o P2 (na mesma faixa), 1,80; 2h = 1,20 → b = 1,20;
  a = 0,40: T = 0,25·1200·(1 − 0,40/1,20) = 200,0 kN; As = 200/434,78·10⁴ = 4,60 cm².
- P1 em y: 2·0,95 = 1,90; 2h = 1,20 → b = 1,20; a = 0,20: T = 0,25·1200·(1 − 0,20/1,20) = 250,0 kN.
- Bloco de 1,00 m de altura (2h = 2,00): P1 em x, b = 1,80 (até o P2): T = 300·(1 − 0,40/1,80) = 233,33 kN.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.fundacoes.blocos import fendilhamento as fd
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo


def _bloco(h):
    est = tuple(Estaca(f"E{i}", x, y, 0.40) for i, (x, y) in
                enumerate([(x, y) for y in (-0.6, 0.6) for x in (-1.5, 0.0, 1.5)], 1))
    return Bloco("B", ((-1.85, -0.95), (1.85, -0.95), (1.85, 0.95), (-1.85, 0.95)), h, est,
                 (PilarNoBloco("P1", -0.9, 0.0, retangulo(0.40, 0.20)), PilarNoBloco("P2", 0.9, 0.0, retangulo(0.40, 0.20))))


CARGA = Carregamento("c", {"P1": Esforcos(N=1200.0), "P2": Esforcos(N=1200.0)})


def _de(res, pilar, eixo):
    return next(r for r in res if r.pilar == pilar and r.eixo == eixo)


def test_fendilhamento_a_mao():
    res = fd.calcular(_bloco(0.60), CARGA)
    x = _de(res, "P1", "x")
    assert (x.a, x.b) == pytest.approx((0.40, 1.20)) and x.T == pytest.approx(200.0)
    assert x.As * 1e4 == pytest.approx(4.60, abs=0.005)
    y = _de(res, "P1", "y")
    assert y.b == pytest.approx(1.20) and y.T == pytest.approx(250.0)


def test_prisma_limitado_pelo_pilar_vizinho():
    x = _de(fd.calcular(_bloco(1.00), CARGA), "P1", "x")
    assert x.b == pytest.approx(1.80) and x.T == pytest.approx(233.33, abs=0.01)


def test_pilar_tracionado_sem_fendilhamento():
    res = fd.calcular(_bloco(0.60), Carregamento("t", {"P1": Esforcos(N=-300.0), "P2": Esforcos(N=1200.0)}))
    assert _de(res, "P1", "x").T == 0.0


# ------------------------------------------------------------------- Q.6g: conferência com a pele (D-652, D-654)
def _bloco_estreito():
    """3,70 × 0,70 × 0,60 (y de −0,35 a 0,35), estacas Ø40 numa linha em y = 0, os mesmos P1 e P2."""
    est = tuple(Estaca(f"E{i}", x, 0.0, 0.40) for i, x in enumerate((-1.5, 0.0, 1.5), 1))
    return Bloco("B", ((-1.85, -0.35), (1.85, -0.35), (1.85, 0.35), (-1.85, 0.35)), 0.60, est,
                 (PilarNoBloco("P1", -0.9, 0.0, retangulo(0.40, 0.20)), PilarNoBloco("P2", 0.9, 0.0, retangulo(0.40, 0.20))))


def test_conferencia_com_a_pele_a_mao():
    """P1 em x: b_x = mín(1,90; 1,80; 1,20) = 1,20, T = 200 kN, As = 4,60 cm². Na outra direção b_y = mín(0,70; 1,20) =
    0,70: o prisma alcança as duas faces de normal ±y (0,35 ≤ 0,35). Zona = mín(1,20; 0,60) − 0,1·1,20 = 0,48 m.
    - pele de 5 cm²/m: 2·5·0,48 = 4,80 cm² ≥ 4,60: coberto, sem estribos;
    - pele de 2 cm²/m: 2·2·0,48 = 1,92 cm²: faltam 4,60 − 1,92 = 2,68 cm² de estribos horizontais.
    P1 em y: b_y = 0,70, T = 300·(1 − 0,20/0,70) = 214,29 kN, As = 4,93 cm²; b_x = 1,20 não alcança as faces de normal
    ±x (0,95 e 2,75 > 0,60): nenhuma face, estribos com o As todo."""
    b = _bloco_estreito()
    fends = fd.calcular(b, CARGA)
    c5 = {(c.fend.pilar, c.fend.eixo): c for c in fd.conferir(b, fends, 5e-4)}
    x = c5[("P1", "x")]
    assert (x.faces, x.zona) == (2, pytest.approx(0.48)) and x.as_pele * 1e4 == pytest.approx(4.80)
    assert x.coberto
    y = c5[("P1", "y")]
    assert y.fend.T == pytest.approx(300 * (1 - 0.20 / 0.70)) and y.faces == 0
    assert y.as_estribos == pytest.approx(y.fend.As) and y.as_estribos * 1e4 == pytest.approx(4.93, abs=0.005)
    c2 = {(c.fend.pilar, c.fend.eixo): c for c in fd.conferir(b, fends, 2e-4)}
    assert c2[("P1", "x")].as_estribos * 1e4 == pytest.approx(4.60 - 1.92, abs=0.005)


def test_central_avisa_quando_a_pele_nao_cobre():
    """No bloco largo de 6 estacas (h = 0,60), os prismas de b = 1,20 m não alcançam nenhuma face (0,95 > 0,60): a pele
    não conta e os estribos levam o As todo. O maior é o de P1 (ou P2) em y, 250/434,78 = 5,75 cm²; a Central dá um
    BLO-20 com ele, ERRO grave e sem armadura detalhada (D-698, como no TQS). Bloco de um pilar: sem conferência (o fendilhamento dele sai da região nodal da treliça)."""
    from estructo.fundacoes.blocos import central
    from estructo.fundacoes.blocos.calculo import calcular_bloco
    from estructo.fundacoes.blocos.cargas import ELU, Combinacao
    elu = Combinacao("ELU1", ELU, (), Carregamento("ELU1", {"P1": Esforcos(N=1200.0), "P2": Esforcos(N=1200.0)}),
                     False)
    from estructo.fundacoes.blocos.criterios import parametros
    r = calcular_bloco(_bloco(0.60), [elu], replace(parametros(), gama_n=1.0))   # oráculo sem γn (D-704)
    (c,) = r.combinacoes
    # a treliça deste bloco largo de dois pilares não fecha (vai para o sólido do Q.7); o fendilhamento não depende dela
    assert len(c.fendilhamento) == 4 and all(f.faces == 0 and not f.coberto for f in c.fendilhamento)
    avs = [a for a in central.avisos_de_bloco("B", "B", None, (0, 0), r) if a.codigo == "BLO-20"]
    from estructo import avisos as av
    assert len(avs) == 1 and avs[0].gravidade == av.ERRO and "faltam 5,75" in avs[0].mensagem
    assert "não é detalhada" in avs[0].mensagem
