"""PRE.13h (D-3627): o tirante do consolo que passa sob o da face vizinha perde altura útil, e o cálculo, a prancha e o 3D usam a mesma altura."""
import copy
import math
from dataclasses import replace

import pytest

from estructo.aplicacoes import consolos_do_modelo as cm
from estructo.aplicacoes import detalhar as dt
from estructo.colisao import colocacao as co
from estructo.colisao import propostas as pr
from estructo.concreto import consolo as cc
from estructo.modelo import consolos as cs
from estructo.modelo import elementos as el
from estructo.modelo.ids import novo_id
from estructo.pilares import processamento as pp
from tests.test_consolo_global_p12e1c2 import pre_moldado_continuo


def canto(rebaixo_y: float = 0.61, carga_y: float = 100.0):
    """O P1 no canto, 40 × 40, com o C1 para o +x e o C3 para o +y; a viga de cada direção tem 8 m, e a do y leva `carga_y` (kN) no meio."""
    p, e = pre_moldado_continuo((0.0, 8.0), 8.0, ((0, 0), (1, 180)))
    pav, p1 = e.pavimentos[1], e.pilares[0]
    p3, v = copy.deepcopy(p1), copy.deepcopy(pav.vigas[0])
    p3.id, p3.nome, p3.y = novo_id(), "P3", 8.0
    e.pilares.append(p3)
    v.id, v.nome, v.pontos, v.dfs = novo_id(), "V2", [(0.0, 0.0), (0.0, 8.0)], v.dfs + rebaixo_y - 0.61
    pav.vigas.append(v)
    for nome, pilar, graus in (("C3", p1, 90), ("C4", p3, -90)):
        pav.consolos.append(cs.Consolo(nome, familia_id=e.familias_consolo[0].id, hospedeiro_id=pilar.id, rebaixo=rebaixo_y,
                                       direcao=math.radians(graus)))
    pav.cargas_pontuais.append(el.CargaPontual(pontos=[(0.0, 4.0)], permanente=[0.0, 0.0, carga_y, 0.0, 0.0]))
    return p, e


@pytest.fixture(scope="module")
def calculados():
    p, e = canto()
    return p, e, {x.consolo.nome: x for x in cm.calcular(p, e, {})}


def test_altura_util_a_mao():
    """Consolo 40 × 40/20 × 40, a = 21 cm, c = 2,5 cm, C40, Fd = 1,2 · 1,4 · 200 = 336 kN, Hd = 0,165 · 336 = 55,44 kN, fyd = 435 MPa (500/1,15 = 434,78).
    Com o tirante ø16 2 cm mais baixo: d = 40 − 2,5 − 2 − 0,8 = 34,7 cm; a/d = 0,6052, curto: As = (0,1 + 0,6052) · 336/43,478 + 55,44/43,478 =
    5,450 + 1,275 = 6,725 cm². Sem descer, d = 36,7: (0,1 + 0,5722) · 7,728 + 1,275 = 6,470 cm²."""
    base = dict(b=0.40, comprimento=0.40, h_ponta=0.20, h_misula=0.20, a=0.21, pilar=0.40, cobrimento=0.025, fck=40.0, fg=200.0, fq=0.0, hq=0.0,
                almofada=None)
    normal, desce = cc.calcular(cc.DadosConsolo(**base)), cc.calcular(cc.DadosConsolo(**base, desce=0.02))
    assert (normal.phi, desce.phi) == (16.0, 16.0)
    assert (normal.d, desce.d) == (pytest.approx(0.367), pytest.approx(0.347))
    assert normal.as_tir == pytest.approx(6.470, abs=0.01) and desce.as_tir == pytest.approx(6.725, abs=0.01)
    assert desce.tau_wd == pytest.approx(336.0 / (0.40 * 0.347) / 1000.0, abs=1e-6)              # a biela também


def _pede(de_cima, de_baixo) -> float:
    """m, a descida que as nervuras dos dois tirantes pedem, com 1 mm livre: os eixos já diferem pelo raio de cada um."""
    return (1.15 * (de_cima.phi + de_baixo.phi) / 2 + 1.0 + (de_cima.phi - de_baixo.phi) / 2) / 1000.0


def test_o_menos_carregado_passa_por_baixo(calculados):
    _p, _e, r = calculados
    c1, c3 = r["C1"], r["C3"]
    assert c3.reacao > c1.reacao and not c1.motivo and [r[k].dados.desce for k in ("C2", "C3", "C4")] == [0.0, 0.0, 0.0]
    assert c1.dados.desce == pytest.approx(math.ceil(100 * _pede(c3.resultado, c1.resultado)) / 100) and c1.dados.desce == 0.02
    assert c1.resultado.d == pytest.approx(0.40 - c1.dados.cobrimento - 0.02 - c1.resultado.phi / 2000.0)
    assert c1.resultado.d < cc.calcular(replace(c1.dados, desce=0.0)).d


def test_consolo_mais_baixo_so_desce_o_que_falta():
    """Com o C3 10 cm abaixo, os tirantes nem se encontram. Com 1 cm, o C3 é o de baixo, mesmo mais carregado, e só desce mais 1 cm."""
    p, e = canto(rebaixo_y=0.71)
    assert {x.dados.desce for x in cm.calcular(p, e, {})} == {0.0}
    p, e = canto(rebaixo_y=0.62)
    r = {x.consolo.nome: x for x in cm.calcular(p, e, {})}
    assert r["C1"].dados.desce == 0.0
    assert r["C3"].dados.desce == pytest.approx(math.ceil(100 * _pede(r["C1"].resultado, r["C3"].resultado) - 1) / 100)


def test_consolos_opostos_ficam_na_mesma_camada():
    p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, ((0, 0), (1, 180), (1, 0), (2, 180)))
    assert {x.dados.desce for x in cm.calcular(p, e, {})} == {0.0}


def test_a_prancha_diz_onde_fica(calculados):
    """O C1 não sai igual ao C2, e o N1 dele leva a distância do eixo ao topo: 2,5 + 2 + φ/2."""
    p, e, r = calculados
    docs, avisos = dt.gerar(p, e, ("consolos",))
    textos = {d.nome: [o.anotacao.texto for o in d.objetos if o.anotacao is not None and o.anotacao.texto] for d in docs}
    assert not avisos and "C1" in textos and any(n in textos for n in ("C2", "C2=C4", "C2=C3=C4", "C3=C4"))
    eixo = f"{2.5 + 2 + r['C1'].resultado.phi / 20:.1f}".replace(".", ",")
    assert f"(eixo a {eixo} cm do topo," in textos["C1"]
    assert not any("do topo" in t for n, lista in textos.items() if n != "C1" for t in lista)


def test_o_3d_fica_na_altura_do_calculo(calculados):
    p, e, r = calculados
    docs, _a = dt.gerar(p, e, ("pilares",), pilares=pp.processar(p, e))
    doc = next(d for d in docs if "P1" in d.nome)
    c = co.do_documento(doc, pilar=e.pilares[0].id)
    topo = {n: 4.60 - 0.61 for n in ("C1", "C3")}                              # do pé do cálice, 60 cm abaixo do nível 0
    for n in ("C1", "C3"):
        [z] = {round(b.pontos[-1][2], 4) for b in c.barras if b.elemento == n and b.marca == 1}
        assert z == pytest.approx(topo[n] - 0.40 + r[n].resultado.d, abs=1e-3)
    itens = pr.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos)).itens
    ocorrencias = [i[0] if isinstance(i, tuple) else i.ocorrencia for i in itens]
    assert all(hasattr(o, "classe") for o in ocorrencias)                       # nenhum nó congestionado
    assert not [o for o in ocorrencias if o.classe in ("C1", "C5")]
    # o estribo do C1 cabe no cobrimento, porque o tirante dele desceu; o do C3 continua acima do tirante (D-2253)
    assert {o.ids[0].partition(" ")[0] for o in ocorrencias if o.classe == "C3" and o.severidade == "grave"} == {"C3"}


def test_sem_lugar_nao_dimensiona(monkeypatch, calculados):
    monkeypatch.setattr(cm, "DESCE_MAX", 1)
    p, e, _r = calculados
    r = {x.consolo.nome: x for x in cm.calcular(p, e, {})}
    assert "não passa sob" in r["C1"].motivo and not r["C3"].motivo
