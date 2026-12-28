"""VI.11j11 (27/12/2026): linhas da nervurada bidirecional do Modelo VI lidas nos FOR*M.GRE do TQS V25 (OBRA-6, só no material privado).

- D-4285: a linha das células sem fôrma só existe na ponta da laje em que há célula dela;
- D-4286: a linha da faixa maciça de borda não deixa toco na ponta que não chega àquela borda;
- D-4287: a linha que atravessa o pilar ganha nó no eixo da viga que passa por ele (P3 com a V208: a carga da laje chega ao pilar pelos dois lados
  da viga; sem isso, 366 kN ficavam fora do nó dele).

Os oráculos são de geometria, à mão, em cada teste."""
from types import SimpleNamespace

import pytest

from estructo.analitico.grelha import _Gerador
from estructo.vigas import processamento as vp
from tools.bench.sortear_nervurada_e_viga_no_pilar import montar, resolver

# em U com a boca à direita; a ponta de baixo acaba em x = 7,9 e a de cima em x = 8,0
EM_U = [(0.0, 0.0), (7.9, 0.0), (7.9, 3.0), (4.0, 3.0), (4.0, 5.0), (8.0, 5.0), (8.0, 8.0), (0.0, 8.0)]


def test_linha_das_celulas_so_na_ponta_que_tem_celula():
    """Reta x = 6: dentro da laje de 0 a 3 e de 5 a 8. As células dela ficam em y = 1,0 e 1,6; o limite da corrida vai de 0,7 a 5,2."""
    g = SimpleNamespace(_macico={"centros": {("y", 6.0): [1.0, 1.6]}})
    lado = lambda t0, t1, c=6.0: _Gerador.do_lado_das_celulas(g, "y", c, t0, t1, 0.7, 5.2, EM_U)    # noqa: E731
    assert lado(0.7, 3.0)
    assert not lado(5.0, 5.2)
    assert lado(5.0, 5.2, c=6.6)                          # linha sem células guardadas (fora do Modelo VI): como antes


def _da_faixa(trechos, todas=True, modelo="VI", **nervura):
    nv = {"faixas_borda": {"y": {7.85: 0.1}}, "intereixo": {"x": 0.61, "y": 0.61}, **nervura}
    return _Gerador.sem_toco_da_faixa_em_outra_ponta(SimpleNamespace(_nerv=nv, _macico={"todas": todas}, ed=SimpleNamespace(modelo_estrutural=modelo)), "y", 7.85, trechos, EM_U)


def test_faixa_de_borda_sem_toco_na_ponta_que_nao_chega_a_borda():
    """A faixa em x = 7,85 é da borda x = 8,0, a que só a ponta de cima (y de 5 a 8) chega."""
    assert _da_faixa([(2.7, 3.0), (5.0, 5.3), (6.0, 8.0)]) == [(5.0, 5.3), (6.0, 8.0)]
    assert _da_faixa([(2.3, 3.0), (5.0, 8.0)]) == [(2.3, 3.0), (5.0, 8.0)]        # 0,70 m, maior que o intereixo: fica
    for fora_da_regra in ({"modelo": "IV"}, {"todas": False}, {"trelicada": True}, {"pontas_uni": ()}):
        assert _da_faixa([(2.7, 3.0), (5.0, 8.0)], **fora_da_regra) == [(2.7, 3.0), (5.0, 8.0)]


def _no_pilar(h, modelo="VI"):
    """Pilar de 0,60 × h no meio da laje de 8 × 8 m, com a V9 (eixo x = 2,8) passando por ele."""
    d = {"laje": 1, "centro": (2.8, 4.0), "altura": 8.0, "b": 0.60, "h": h, "e": 0.0, "capitel": 0.65}
    proj, ed, piso = montar(d)
    ed.modelo_estrutural = modelo
    s = vp.grelha_carregada(proj, ed, piso.id)
    assert s.erros == []
    nos = {n.id: (n.x, n.y) for n in s.nos}
    dentro = lambda q: 2.5 - 1e-3 < q[0] < 3.1 + 1e-3 and abs(q[1] - 4.0) < h / 2    # noqa: E731
    barras = [(nos[b.no_i], nos[b.no_j]) for b in s.barras if b.tipo == "grelha_laje"]
    return sorted((round(p[1], 3), *sorted((round(p[0], 3), round(q[0], 3)))) for p, q in barras
                  if dentro(p) and dentro(q) and abs(p[1] - q[1]) < 1e-6)


def test_linha_ganha_no_no_eixo_da_viga_que_passa_pelo_pilar():
    """Cada linha na direção x que entra no pilar vai da face (2,5) ao eixo da V9 (2,8) e dele à outra face (3,1): duas barras por linha."""
    barras = _no_pilar(1.2)
    linhas = sorted({y for y, _a, _b in barras})
    assert linhas
    for y in linhas:
        assert [q[1:] for q in barras if q[0] == y] == [(2.5, 2.8), (2.8, 3.1)]


def test_no_modelo_iv_a_malha_nao_muda():
    """Laje em U (L8 da sonda) em que a D-4285 tira linhas no Modelo VI: no IV, as mesmas barras de antes."""
    assert _no_pilar(1.2, "IV") == []
    d = {"laje": 8, "centro": (1.46124, 6.0843), "altura": 8, "b": 0.25, "h": 0.2, "e": -0.05132, "capitel": 1.0}
    assert resolver(d, modelo="IV") == pytest.approx(resolver(d, novas=False, modelo="IV"), rel=1e-6)
    assert resolver(d)[2] < resolver(d, novas=False)[2]


@pytest.mark.parametrize("h", [0.8, 1.2, 1.8])
def test_so_entra_o_peso_da_viga_dentro_do_pilar(h):
    """Como na D-3016, a zona do apoio encolhe até o centro do pilar e a viga pesa também ali. Antes o trecho rígido ia até os eixos efetivos, a
    0,3 × 0,60 = 0,18 m de cada face; a V9 pesa 0,20 × 0,60 × 25 = 3 kN/m. Entra 3 × (h − 0,36) kN, e nada mais muda na soma das reações."""
    d = {"laje": 1, "centro": (2.8, 4.0), "altura": 8.0, "b": 0.60, "h": h, "e": 0.0, "capitel": 0.65}
    nova, antiga = resolver(d), resolver(d, novas=False)
    assert nova[2] > antiga[2]                            # mais barras: as de dentro do pilar
    assert nova[0] - antiga[0] == pytest.approx(3.0 * (h - 0.36), abs=1e-3)
