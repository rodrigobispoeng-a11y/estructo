"""MET.37e: a chapa de nó (gusset) da treliça de banzos em U deitados, em todos os nós pela macro ou nó a nó pela biblioteca de ligações. Oráculos à mão.

Tesoura de 12 m, banzos paralelos a 10 %, U 200 × 75 × 4,75, com o eixo a 37,5 mm das costas: a face de dentro da alma fica a 37,5 − 4,75 = 32,75 mm do nó."""
import math

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aplicacoes import metalica_desenho as md
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import perfis_metalicos as pf
from tests.test_macros_metalicas_met20d import _completo, _das, _galpao, _tesoura

B, M2, D2 = "U 200 × 75 × 4,75", '2L 2" × 3/16" (9,5 mm)', '2L 2" × 1/4" (9,5 mm)'
BASE = dict(alma=cj.AUTOMATICA, inferior=cj.PARALELO, altura=0.7, banzo_superior=B, banzo_inferior=B, perfil_apoio=cj.IGUAL_AO_BANZO)
A_10 = math.atan(0.10)


@pytest.fixture(scope="module")
def obra():
    p, e = _completo(**BASE, cantoneiras=cj.DUAS_DE_COSTAS)[:2]
    [m] = fb.fabricacao(e, p.criterios).trelicas
    return p, e, m.peca


def _so_uma(**v):
    p, e = _galpao()
    c = _tesoura(e, quantidade=1, **{**BASE, **v})
    return p, e, _das(e, c)


def _no(e, b, *chaves):
    """A ligação da biblioteca nas peças clicadas, com a diferença dela."""
    [x] = gl.candidatas(e, lgm.NO, [b[k].id for k in chaves], {"prender": lgm.SOLDADA})
    return x, lgm.lancar(e, [x])


def _aplicar(e, dif):
    cm.aplicar(e, dif)
    return e.ligacoes_metalicas[-1]


# --- em todos os nós, pela macro ------------------------------------------------------------------------------------------
def test_as_cantoneiras_ficam_de_costas_com_a_chapa_no_meio(obra):
    _p, _e, t = obra
    perfis = {k: b.perfil for k, b in t.barras}
    assert {v for k, v in perfis.items() if k[0] == "D"} == {D2}
    assert {v for k, v in perfis.items() if k[0] == "M"} == {B, M2}
    presilhas = [c for c in t.chapas if (c.chapa.largura, c.chapa.altura) == (85.0, 60.0)]          # MET.37g: duas em cada uma das 7 + 8 barras
    assert len(presilhas) == 2 * 15
    assert len(t.chapas) - len(presilhas) == 2 * 7 + 2 + 2 * 2                       # 7 nós de dentro em cada banzo, os 2 cantos de cima e as 4 do contraventamento
    assert pf.perfil(cj.padroes(cj.TESOURA)["diagonal"]).forma == "L" and cj.padroes(cj.TESOURA)["cantoneiras"] == cj.DUAS_EM_U


def test_outra_espessura_e_a_que_nao_existe():
    _p, _e, b = _so_uma(cantoneiras=cj.DUAS_DE_COSTAS, chapa_de_no="6,3")
    assert b["D1"].perfil == '2L 2" × 1/4" (6,3 mm)'
    with pytest.raises((cm.ComandoRecusado, cj.ConjuntoInvalido), match="Chapas de nó"):
        _so_uma(cantoneiras=cj.DUAS_DE_COSTAS, chapa_de_no="10")


def test_a_chapa_de_no_nao_atravessa_a_alma_e_encosta_nela(obra):
    """Em todo nó a borda da chapa está na face de dentro da alma do banzo: 32,75 mm do eixo, na perpendicular."""
    _p, e, t = obra
    por_id = {b.id: b for _k, b in t.barras}
    banzos = [b for b in por_id.values() if b.funcao.startswith("Banzo")]
    vistas = 0
    for c in t.chapas:
        pontos = np.array([p for face in c.faces for p in face], float) / 1000
        if np.ptp(pontos[:, 1]) > 0.011 or c.chapa.altura == 60.0:                   # a do contraventamento, deitada, e as presilhas
            continue
        vistas += 1
        longe = []
        for b in banzos:
            a, z = np.array(b.inicio), np.array(b.fim)
            d = (z - a) / np.linalg.norm(z - a)
            dentro = [p for p in pontos if -0.03 < (p - a) @ d < np.linalg.norm(z - a) + 0.03]
            fora = np.array([-d[2], 0.0, d[0]]) * (1 if b.funcao == "Banzo" else -1)
            if dentro and abs((np.mean(dentro, axis=0) - a) @ fora) < 0.25:
                longe.append(1000 * max((p - a) @ fora for p in dentro))
        assert longe and max(longe) == pytest.approx(32.75, abs=0.1)
    assert vistas == 16


# --- nó a nó, pela biblioteca ---------------------------------------------------------------------------------------------
def test_banzo_montante_e_diagonal_do_mesmo_no(obra):
    _p, e, b = _so_uma()
    assert pf.perfil(b["D2"].perfil).forma == "2LU"
    x, dif = _no(e, b, "BS1", "M2", "D2")
    assert any("de costas" in a for a in dif.avisos)
    x = _aplicar(e, dif)
    agora = {q.id: q for q in e.barras_metalicas}
    assert agora[b["D2"].id].perfil == D2 and agora[b["M2"].id].perfil == M2 and agora[b["D3"].id].perfil == b["D3"].perfil
    assert x.pecas[0] == b["BS1"].id and len(x.pecas) == 3 and len(e.chapas_metalicas) == 1 and e.chapas_metalicas[0].espessura == 9.5


@pytest.mark.parametrize("chaves", [("BS1", "M2"), ("BS1", "D2"), ("M2", "D2", "BS1"), ("D2", "BS1", "M2")])
def test_uma_barra_so_ou_outra_ordem_de_cliques(chaves):
    _p, e, b = _so_uma()
    x = _aplicar(e, _no(e, b, *chaves)[1])
    assert x.pecas[0] == b["BS1"].id and set(x.pecas) == {b[k].id for k in chaves}


def _face(e, x, banzo, sinal):
    """mm, da chapa ao eixo do banzo, no lado das costas dele."""
    a, z = np.array(banzo.inicio), np.array(banzo.fim)
    d = (z - a) / np.linalg.norm(z - a)
    fora = np.array([-d[2], 0.0, d[0]]) * sinal
    [c] = [c for c in e.chapas_metalicas if c.id in x.criadas.values()]
    return c, [1000 * float((np.array(c.ponto(*q)) - a) @ fora) for q in c.contorno]


def test_na_quebra_do_banzo_a_chapa_se_solda_nas_duas_metades():
    """Clicado um lado do banzo, o outro entra sozinho, e a chapa é simétrica: a tesoura é simétrica ali."""
    _p, e, b = _so_uma()
    meio = [k for k in b if k[0] in "MD" and min(math.dist(q, (6.0, 0.0, b["BI1"].fim[2])) for q in (b[k].inicio, b[k].fim)) < 1e-6]
    assert len(meio) == 3
    x = _aplicar(e, _no(e, b, "BI1", *meio)[1])
    assert set(x.pecas) == {b[k].id for k in ("BI1", "BI2", *meio)}
    [c] = e.chapas_metalicas
    xs = sorted(1000 * (c.ponto(*q)[0] - 6.0) for q in c.contorno)
    assert [-v for v in reversed(xs)] == pytest.approx(xs, abs=0.1)
    soldados = {s.principal for s in e.soldas_metalicas if c.id in s.secundarias}
    assert soldados == {b["BI1"].id, b["BI2"].id}


def test_no_apoio_a_chapa_chega_ao_canto_dos_dois_perfis():
    """Um vértice da chapa está no canto de dentro: a 32,75 mm do eixo do montante e a 32,75 mm do eixo do banzo."""
    _p, e, b = _so_uma()
    x = _aplicar(e, _no(e, b, "BS1", "D1")[1])
    assert set(x.pecas) == {b[k].id for k in ("BS1", "M1", "D1")}
    c, no_banzo = _face(e, x, b["BS1"], 1)
    no_montante = [1000 * (b["M1"].inicio[0] - c.ponto(*q)[0]) for q in c.contorno]
    assert max(no_banzo) == pytest.approx(32.75, abs=0.05) and max(no_montante) == pytest.approx(32.75, abs=0.05)
    assert any(f == pytest.approx(32.75, abs=0.05) and g == pytest.approx(32.75, abs=0.05) for f, g in zip(no_banzo, no_montante))


def test_a_diagonal_para_antes_das_mesas():
    """As mesas vão a 75 − 37,5 = 37,5 mm do nó, e a folga é de 15. A diagonal desce a atan(550/1500) = 20,14° e o banzo sobe a 10 %, 5,71°: θ = 25,85° entre eles. A aba de
    50,8 mm tem meia largura de 25,4: r = (37,5 + 15 + 25,4 · cos θ)/sen θ = 172,8, de 5 em 5 mm, 175."""
    _p, e, b = _so_uma()
    x = _aplicar(e, _no(e, b, "BS1", "D2")[1])
    teta = math.atan(550 / 1500) + A_10
    r = (37.5 + 15 + 25.4 * math.cos(teta)) / math.sin(teta)
    [corte] = [c for c in x.cortes if c[0] == b["D2"].id]
    no = min((b["D2"].inicio, b["D2"].fim), key=lambda q: abs(q[0] - 1.5))
    assert 1000 * math.dist(corte[1], no) == pytest.approx(5 * math.ceil(r / 5)) == pytest.approx(175.0)


def test_apagar_e_desfazer():
    p, e, b = _so_uma()
    antes = {q.id: q.perfil for q in e.barras_metalicas}
    h = cm.Historico(p)
    h.executar(_no(e, b, "BS1", "M2", "D2")[1])
    assert e.chapas_metalicas
    h.desfazer()
    assert not e.chapas_metalicas and {q.id: q.perfil for q in e.barras_metalicas} == antes


def test_os_cliques_na_biblioteca(qtbot):
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    from tests.test_ligar_por_cliques_met36 import enter
    p, e, b = _so_uma()
    h = cm.Historico(p)
    v = JanelaVistaTrabalho(p, e, lambda dif: h.executar(dif) or True)
    qtbot.addWidget(v)
    v.abrir_3d()
    v.usar("no-banzo-u")
    for k in ("BS1", "M2", "D2"):
        v._peca_clicada(b[k].id, False)
    assert "Enter cria" in v.rotulo_instrucao.text()
    enter(v)
    [x] = e.ligacoes_metalicas
    assert not x.problema and len(e.chapas_metalicas) == 1


# --- a folha ----------------------------------------------------------------------------------------------------------------
def test_folha_com_as_chapas(obra):
    p, e, _t = obra
    for d in (d for d in md.documentos(e, p.criterios)[0] if str(d.aplicacao.get("marca", "")).startswith("TS")):
        t = [x.texto for o in d.objetos for x in (o.anotacao, o.primitiva) if x is not None and getattr(x, "texto", "")]
        assert '2 L 2" × 1/4"' in t and any("de costas, com a chapa de nó" in q for q in t) and not any("formando um U, soldadas" in q for q in t)
