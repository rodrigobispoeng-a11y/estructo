"""PRE.13i (D-3700 e D-3701): no pré-moldado o cobrimento do consolo é o do estribo, com o tirante por baixo dele no cálculo, na prancha e no 3D, e o
laço do consolo recua as barras do pilar também no cálculo."""
import copy

import pytest

from estructo.aplicacoes import consolos_do_modelo as cm
from estructo.aplicacoes import ligacoes_do_pilar as lp
from estructo.aplicacoes import peca_pre_moldada_armadura as pa
from estructo.colisao import colocacao as co
from estructo.colisao import consolo_no_pilar as cnp
from estructo.colisao import propostas as pr
from estructo.concreto import consolo as cc
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.pilares import peca_unica as pu
from estructo.pilares import processamento as pp
from tests.test_consolo_global_p12e1c2 import pre_moldado_continuo
from tests.test_consolo_no_pilar_3d_pre13f import _peca
from tests.test_ligacoes_do_pilar_pre13b import _criterio

BASE = dict(b=0.40, comprimento=0.40, h_ponta=0.20, h_misula=0.20, a=0.21, pilar=0.40, cobrimento=0.025, fck=40.0, fg=200.0, fq=0.0, hq=0.0, almofada=None)
GRAMPOS_50 = {"b": 0.50, "h": 0.50, "grampos": ((3, 45.0, 134),)}


def _ocorrencias(doc) -> list:
    c = co.do_documento(doc)
    itens = pr.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos)).itens
    return [i[0] if isinstance(i, tuple) else i.ocorrencia for i in itens]


def test_altura_util_a_mao():
    """Consolo 40 × 40/20 × 40, a = 21 cm, c = 2,5 cm, C40, Fd = 336 kN, Hd = 55,44 kN, fyd = 434,78 MPa. Estribos: 0,15 % · 40 · 40 = 2,4 cm² em 3 de 2
    ramos, 0,40 cm² por ramo: ø8. Tirante ø16 por baixo deles: d = 40 − 2,5 − 0,8 − 0,8 = 35,9 cm; a/d = 0,5850, curto:
    As = (0,1 + 0,5850) · 7,728 + 1,275 = 6,569 cm². Com o cobrimento até o tirante, d = 36,7 cm e As = 6,470 cm²."""
    no_tirante, no_estribo = cc.calcular(cc.DadosConsolo(**BASE)), cc.calcular(cc.DadosConsolo(**BASE, cobrimento_no_estribo=True))
    assert (no_estribo.n_transv, no_estribo.phi_transv, no_estribo.phi) == (3, 8.0, 16.0)
    assert (no_tirante.d, no_estribo.d) == (pytest.approx(0.367), pytest.approx(0.359))
    assert no_tirante.as_tir == pytest.approx(6.470, abs=0.01) and no_estribo.as_tir == pytest.approx(6.569, abs=0.01)
    assert no_estribo.tau_wd == pytest.approx(336.0 / (0.40 * 0.359) / 1000.0, abs=1e-6)          # a biela também


@pytest.mark.parametrize("consolos, campos", [
    (((0, 0.40, 200.0),), {}),
    (((0, 0.40, 200.0), (180, 0.40, 200.0)), {}),
    (((0, 0.40, 200.0), (90, 0.40, 200.0, 0.02)), {}),
    (((0, 0.40, 200.0), (180, 0.40, 200.0), (90, 0.40, 200.0, 0.02), (270, 0.40, 200.0, 0.02)), {}),
    (((0, 0.40, 80.0), (180, 0.40, 80.0), (90, 0.40, 80.0, 0.02), (270, 0.40, 80.0, 0.02)), GRAMPOS_50),
], ids=["um", "opostos", "vizinhos", "quatro", "quatro no pilar de 50"])
def test_sem_erro_grave_com_um_dois_e_quatro_consolos(consolos, campos):
    """Nada se atravessa nem sai do concreto, e toda barra tem o cobrimento nominal. Sobra o espaço pequeno entre tirantes, que é aviso médio."""
    ocorrencias = _ocorrencias(_peca(consolos, **campos))
    assert not [o for o in ocorrencias if getattr(o, "severidade", "grave") == "grave"]


def test_criterio_desligado_volta_ao_cobrimento_do_tirante():
    p, e = pre_moldado_continuo((0.0, 8.0), 8.0, ((0, 0), (1, 180)))
    ligado = cm.calcular(p, e, {})[0]
    q = copy.deepcopy(p)
    q.criterios = _criterio(e, "pre_moldados_consolo_cobrimento_no_estribo", False)
    desligado = cm.calcular(q, e, {})[0]
    r, s = ligado.resultado, desligado.resultado
    assert ligado.dados.cobrimento_no_estribo and not desligado.dados.cobrimento_no_estribo
    assert r.d == pytest.approx(0.40 - r.dados.cobrimento - r.phi_transv / 1000.0 - r.phi / 2000.0)
    assert s.d == pytest.approx(0.40 - s.dados.cobrimento - s.phi / 2000.0)


def test_a_calculadora_avulsa_nao_muda():
    """Ela serve também ao consolo moldado no local: o cobrimento informado segue sendo o do tirante (D-2253)."""
    assert not cc.DadosConsolo().cobrimento_no_estribo


def test_o_laco_recua_as_barras_do_pilar_no_calculo(monkeypatch):
    """O laço ø10 do consolo passa por fora das barras do pilar: a peça inteira é conferida com as barras recuadas por ele, e não pelo estribo mais
    fino. Sem consolo, é o estribo adotado que recua."""
    p, e = pre_moldado_continuo((0.0, 8.0), 8.0, ((0, 0), (1, 180)))
    r = pp.processar(p, e)
    ligacoes = lp.do_modelo(p, e, {})
    pilar = e.pilares[0]
    peca = next(x for x in pc.pecas(e, p.criterios) if x.elemento_id == pilar.id)
    usados = []
    original = pu.verificar_fases
    monkeypatch.setattr(pu, "verificar_fases", lambda arranjo, dados, estribo: usados.append(estribo) or original(arranjo, dados, estribo))
    com = pa.armar_dimensionado(e, pilar, peca, r.esforcos, p.criterios, ligacoes=ligacoes[pilar.id])
    laco = max(x.phi_cost for _i, _n, x in ligacoes[pilar.id].consolos)
    assert laco == 10.0 and com.armada.estribo_mm < laco and min(usados) >= laco
    usados.clear()
    sem = pa.armar_dimensionado(e, pilar, peca, r.esforcos, p.criterios)
    assert usados[-1] == sem.armada.estribo_mm


def test_laco_nao_sobe_alem_do_tirante():
    """Os laços andam para se cruzar, mas ficam abaixo do tirante e com o cobrimento da mísula."""
    doc = _peca([(g, 0.40, 200.0, 0.02 if g in (90, 270) else 0.0) for g in (0, 90, 180, 270)])
    consolos = doc.aplicacao["modelo_3d"]["consolos"]["x"]
    barras, concreto, _c = cnp.colocar(consolos, [])
    serve = cnp.fora_da_misula(concreto)
    donos = {c["nome"] for c in consolos if "par" not in c}
    assert len(donos) == 2                                     # os opostos dividem o tirante e a costura (D-3702)
    for nome in donos:
        dele = [b for b in barras if b.elemento == nome]
        tirante = max(b.pontos[-1][2] for b in dele if b.marca == 1)
        lacos = [b for b in dele if b.uso == "estribo" and abs(b.pontos[0][2] - b.pontos[2][2]) < 1e-9]
        assert len(lacos) == 3 and all(b.pontos[0][2] < tirante and serve(b) for b in lacos)


def test_consolo_de_pilar_moldado_no_local_nao_muda():
    """O critério é da peça pré-moldada: no pilar moldado no local do mesmo edifício o cobrimento segue até o tirante."""
    p, e = pre_moldado_continuo((0.0, 8.0), 8.0, ((0, 0), (1, 180)))
    assert all(x.dados.cobrimento_no_estribo for x in cm.calcular(p, e, {}))
    for q in e.pilares:
        q.moldada_no_local = True
    consolos = cm.calcular(p, e, {})
    assert consolos
    for x in consolos:
        d = x.dados
        assert not d.cobrimento_no_estribo
        assert x.resultado.d == pytest.approx(d.h_ponta + d.h_misula - d.cobrimento - d.desce - x.resultado.phi / 2000.0)
