"""MET.37f: as chapas de nó no alinhamento das abas do banzo em U, com as cantoneiras afastadas. Oráculos à mão.

Tesoura de 12 m, banzos paralelos a 10 %, U 200 × 75 × 4,75 com o eixo a 37,5 mm das costas: as abas vão a 75 − 37,5 = 37,5 mm do nó, e a face de dentro delas
fica a 100 − 4,75 = 95,25 mm do plano da treliça."""
import math

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aplicacoes import metalica_desenho as md
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from tests.test_chapa_de_no_no_banzo_u_met37e import A_10, BASE, _aplicar, _so_uma
from tests.test_macros_metalicas_met20d import _completo

ABAS = {"prender": lgm.SOLDADA, "no_banzo": lgm.NAS_ABAS, "espessura": 4.75, "medidas": 5.0}


def _no(e, b, *chaves, **v):
    [x] = gl.candidatas(e, lgm.NO, [b[k].id for k in chaves], {**ABAS, **v})
    return lgm.lancar(e, [x])


def _do_plano(c) -> float:
    """mm, do plano da treliça (y = 0) ao meio da chapa."""
    return 1000 * c.origem[1]


@pytest.mark.parametrize("espessura", [4.75, 9.5])
def test_duas_chapas_com_a_face_de_dentro_no_plano_da_aba(espessura):
    _p, e, b = _so_uma()
    perfis = {q.id: q.perfil for q in e.barras_metalicas}
    x = _aplicar(e, _no(e, b, "BS1", "M2", "D2", espessura=espessura))
    assert sorted(map(_do_plano, e.chapas_metalicas)) == pytest.approx([-95.25 - espessura / 2, 95.25 + espessura / 2], abs=0.01)
    assert {q.id: q.perfil for q in e.barras_metalicas} == perfis                    # as cantoneiras continuam afastadas, em U
    assert x.pecas[0] == b["BS1"].id and not x.problema


def test_a_chapa_comeca_na_ponta_da_aba_em_solda_de_topo():
    _p, e, b = _so_uma()
    x = _aplicar(e, _no(e, b, "BS1", "M2", "D2"))
    a, z = np.array(b["BS1"].inicio), np.array(b["BS1"].fim)
    d = (z - a) / np.linalg.norm(z - a)
    dentro = np.array([d[2], 0.0, -d[0]])
    for c in e.chapas_metalicas:
        assert min(1000 * float((np.array(c.ponto(*q)) - a) @ dentro) for q in c.contorno) == pytest.approx(37.5, abs=0.05)
    no_banzo = [s for s in e.soldas_metalicas if s.principal == b["BS1"].id]
    nas_barras = [s for s in e.soldas_metalicas if s.principal != b["BS1"].id]
    assert [s.tipo for s in no_banzo] == [ps.TOTAL] * 2 and [s.tipo for s in nas_barras] == [ps.FILETE] * 2
    assert all(set(s.secundarias) == {b["M2"].id, b["D2"].id} for s in nas_barras) and len(x.criadas) == 6


def test_a_diagonal_para_a_15_mm_da_ponta_das_abas():
    """θ = atan(550/1500) + atan(0,10) = 25,85°; r = (37,5 + 15 + 25,4 · cos θ)/sen θ = 172,8, de 5 em 5 mm, 175."""
    _p, e, b = _so_uma()
    x = _aplicar(e, _no(e, b, "BS1", "D2"))
    teta = math.atan(550 / 1500) + A_10
    r = (37.5 + 15 + 25.4 * math.cos(teta)) / math.sin(teta)
    [corte] = [c for c in x.cortes if c[0] == b["D2"].id]
    no = min((b["D2"].inicio, b["D2"].fim), key=lambda q: abs(q[0] - 1.5))
    assert 1000 * math.dist(corte[1], no) == pytest.approx(5 * math.ceil(r / 5)) == pytest.approx(175.0)


def test_no_apoio_as_chapas_encostam_nas_abas_dos_dois_perfis():
    """Um vértice fica no canto das abas: a 37,5 mm do eixo do banzo e a 37,5 mm do eixo do montante."""
    _p, e, b = _so_uma()
    x = _aplicar(e, _no(e, b, "BS1", "D1"))
    assert set(x.pecas) == {b[k].id for k in ("BS1", "M1", "D1")} and len(e.chapas_metalicas) == 2
    a, z = np.array(b["BS1"].inicio), np.array(b["BS1"].fim)
    d = (z - a) / np.linalg.norm(z - a)
    for c in e.chapas_metalicas:
        pontos = [(1000 * float((np.array(c.ponto(*q)) - a) @ (d[2], 0.0, -d[0])), 1000 * (c.ponto(*q)[0] - b["M1"].inicio[0])) for q in c.contorno]
        assert min(p for p, _q in pontos) == pytest.approx(37.5, abs=0.05) and min(q for _p, q in pontos) == pytest.approx(37.5, abs=0.1)


def test_na_quebra_do_banzo_as_chapas_sao_simetricas():
    _p, e, b = _so_uma()
    meio = [k for k in b if k[0] in "MD" and min(math.dist(q, (6.0, 0.0, b["BI1"].fim[2])) for q in (b[k].inicio, b[k].fim)) < 1e-6]
    x = _aplicar(e, _no(e, b, "BI1", *meio))
    assert set(x.pecas) == {b[k].id for k in ("BI1", "BI2", *meio)} and len(e.chapas_metalicas) == 2
    for c in e.chapas_metalicas:
        xs = sorted(1000 * (c.ponto(*q)[0] - 6.0) for q in c.contorno)
        assert [-v for v in reversed(xs)] == pytest.approx(xs, abs=0.1)


def test_as_que_nao_cabem_dizem_por_que():
    _p, e, b = _so_uma(cantoneiras=cj.DUAS_DE_COSTAS)
    with pytest.raises(cm.ComandoRecusado, match="afastadas, em U"):
        _no(e, b, "BS1", "M2", "D2")
    _p, e, b = _so_uma()
    _aplicar(e, _no(e, b, "BS1", "D2"))
    outro = "BI1"
    [x] = gl.candidatas(e, lgm.NO, [b[k].id for k in (outro, "D2")], {"prender": lgm.SOLDADA})
    with pytest.raises(cm.ComandoRecusado, match="na outra ponta"):                  # a de costas tiraria a cantoneira das chapas de lá
        lgm.lancar(e, [x])


def test_os_cliques_na_biblioteca(qtbot):
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    from tests.test_ligar_por_cliques_met36 import enter
    p, e, b = _so_uma()
    h = cm.Historico(p)
    v = JanelaVistaTrabalho(p, e, lambda dif: h.executar(dif) or True)
    qtbot.addWidget(v)
    v.abrir_3d()
    v.usar("no-banzo-u-abas")
    for k in ("BS1", "M2", "D2"):
        v._peca_clicada(b[k].id, False)
    enter(v)
    [x] = e.ligacoes_metalicas
    assert not x.problema and len(e.chapas_metalicas) == 2 and {c.espessura for c in e.chapas_metalicas} == {4.75}
    h.desfazer()
    assert not e.chapas_metalicas


# --- em todos os nós, pela macro da tesoura ---------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def obra():
    p, e = _completo(**BASE, cantoneiras=cj.DUAS_NAS_ABAS)[:2]
    [m] = fb.fabricacao(e, p.criterios).trelicas
    return p, e, m.peca


def test_a_tesoura_com_as_chapas_em_todos_os_nos(obra):
    _p, e, t = obra
    assert all(pf.perfil(b.perfil).forma == "2LU" for k, b in t.barras if b.funcao == "Diagonal")
    # 7 nós de dentro em cada banzo e os 2 cantos de cima, com duas chapas cada; e as 4 do contraventamento
    assert len(t.chapas) == 2 * (2 * 7 + 2) + 2 * 2
    assert sum(abs(c.chapa.t - 4.75) < 0.01 for c in t.chapas) == 32                       # como a aba de 4,75
    assert set(cj.com_chapas_nas_abas(e).values()) == {4.75}


def test_folha(obra):
    p, e, _t = obra
    for d in (d for d in md.documentos(e, p.criterios)[0] if str(d.aplicacao.get("marca", "")).startswith("TS")):
        t = [x.texto for o in d.objetos for x in (o.anotacao, o.primitiva) if x is not None and getattr(x, "texto", "")]
        assert any("no alinhamento das abas" in q for q in t) and not any("de costas" in q for q in t) and any(q.endswith("× 4,75") and q[0].isdigit() for q in t)


def test_as_cantoneiras_saem_tracejadas_atras_das_chapas(obra):
    """Pedido do Eng. Rodrigo, 01/01/2027. A barra entra 80 mm na chapa (1,5 × 50,8 = 76,2, de 5 em 5): atrás dela ficam duas bordas de 80 mm e a ponta de 50,8. Em 1:25, com
    traço de 2,0 mm e vão de 1,0, cada borda (3,2 mm) tem 2,2 de traço e a ponta (2,03), 2,0: 6,4 mm, ou 160 mm na peça. São 7 montantes e 8 diagonais, 30 pontas."""
    from estructo.aplicacoes.metalica_folha import N_OCULTA
    p, e, _t = obra
    d = next(d for d in md.documentos(e, p.criterios)[0] if str(d.aplicacao.get("marca", "")).startswith("TS"))
    tracos = {tuple(sorted((round(x, 4), round(y, 4)) for x, y in o.primitiva.pontos)) for o in d.objetos if o.primitiva is not None and o.nivel == N_OCULTA
              and all(-0.1 < x < 12.1 and -0.1 < y < 1.5 for x, y in o.primitiva.pontos)}          # na elevação, fora da vista de cima e dos cortes
    assert 1000 * sum(math.dist(a, b) for a, b in tracos) == pytest.approx(30 * 160.0, rel=0.05)
