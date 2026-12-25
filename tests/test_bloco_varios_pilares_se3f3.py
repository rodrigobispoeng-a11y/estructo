"""SE.3f3: bloco sobre estacas flexível com vários pilares, um nó de ligação por pilar.

Oráculos: a viga biapoiada em molas com duas cargas, à mão, e o equilíbrio. O pórtico com todas as barras da malha e das estacas, resolvido de uma vez,
está em `test_bloco_flexivel_portico_se3c` (caso «dois»)."""
import numpy as np
import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import molas_blocos as mbl
from estructo.fundacoes.interacao import bloco_flexivel as bf
from estructo.fundacoes.interacao import discretizada as dz
from estructo.fundacoes.interacao import modelo_conjunto as mc
from estructo.fundacoes.interacao.profundas import Fuste, MolaNo
from tests.test_bloco_flexivel_portico_se3c import modelo
from tests.test_bloco_flexivel_se3c import _pilar
from tests.test_modelo_conjunto_se7 import resolver
from tests.test_portico_molas_reacoes_se3e import PESO, carregado

K, VAO, X, B, H, E = 1.0e5, 4.0, 1.0, 0.40, 0.40, 2.7e7
FORCAS = {"PP": [(0.0, 900.0), (0.0, 300.0)], "Variável": [(0.0, 150.0), (0.0, 50.0)]}


def viga(nos):
    """Bloco de 4,00 m como viga, com uma estaca em cada ponta e dois pilares a 1,00 m delas."""
    fuste = Fuste((MolaNo(0.0, K, K, 0.0), MolaNo(1.0, 0.0, K)), 1e9, 1e6)
    estacas = tuple((x, 0.0, 0.05) for x in (-VAO / 2, VAO / 2))
    m = bf._malha(((-VAO / 2, -B / 2), (1.0, 0.0)), (VAO, B), H, E, nos, tuple(tuple(_pilar(x, a=0.004)) for x in (-X, X)), estacas, 0.0)
    return dz.Subestrutura([dz.Estaca(x, 0.0, fuste, False) for x, _y, _d in estacas], nos[0], 0.0, m)


def no_plano(s, forcas):
    """Os deslocamentos com `forcas` [(Fz, My)] nos nós; o bloco de estacas alinhadas só se sustenta no plano delas."""
    gls = [6 * i + g for i in range(len(s.nos)) for g in (0, 2, 4)]
    u = np.zeros(6 * len(s.nos))
    u[gls] = np.linalg.solve(s.k[np.ix_(gls, gls)], [v for fz, my in forcas for v in (0.0, fz, my)])
    return u


def test_viga_com_duas_cargas_a_mao():
    """1 kN em cada pilar, a x = 1,00 m dos apoios do vão de 4,00 m: w = 1/k + x²·(3·L − 4·x)/(6·E·I) e giro de 1·x·(L − 2·x)/(2·E·I)."""
    ei = E * B * H ** 3 / 12.0
    x = VAO / 2 - X
    s = viga(((-X, 0.0, 0.0), (X, 0.0, 0.0)))
    assert s.k.shape == (12, 12) and s.k == pytest.approx(s.k.T)
    u = no_plano(s, [(-1.0, 0.0), (-1.0, 0.0)])
    assert -u[[2, 8]] == pytest.approx([1.0 / K + x ** 2 * (3.0 * VAO - 4.0 * x) / (6.0 * ei)] * 2, rel=0.01)
    assert u[[4, 10]] == pytest.approx([x * (VAO - 2.0 * x) / (2.0 * ei), -x * (VAO - 2.0 * x) / (2.0 * ei)], rel=0.01)
    assert [K * e.recalque[0] for e in s.esforcos(u)] == pytest.approx([1.0, 1.0], rel=1e-6)


def test_uma_carga_so_e_o_teorema_de_betti():
    """1 kN só no primeiro: 3/4 e 1/4 nas estacas; o segundo desce com ele o que o primeiro desceria com a carga no segundo."""
    s = viga(((-X, 0.0, 0.0), (X, 0.0, 0.0)))
    a, b = no_plano(s, [(-1.0, 0.0), (0.0, 0.0)]), no_plano(s, [(0.0, 0.0), (-1.0, 0.0)])
    assert [K * e.recalque[0] for e in s.esforcos(a)] == pytest.approx([0.75, 0.25], rel=1e-6)
    assert a[8] == pytest.approx(b[2], rel=1e-9) and a[2] < a[8] < 0.0


def test_peso_espalhado():
    """O peso de 1 kN espalhado na viga solta: meio em cada estaca, e os pilares descem mais que as cabeças."""
    s = viga(((-X, 0.0, 0.0), (X, 0.0, 0.0)))
    u = np.append(no_plano(s, [(s._peso[2], s._peso[4]), (s._peso[8], s._peso[10])]), 1.0)
    w = [e.recalque[0] for e in s.esforcos(u)]
    assert w == pytest.approx([0.5 / K] * 2, rel=1e-3) and -u[2] == pytest.approx(-u[8]) and -u[2] > w[0]


def dois(escolha="flexível"):
    return modelo(escolha, altura=0.40, forcas=FORCAS, dois=True)


def test_um_apoio_por_pilar_no_portico():
    ed, projeto, m = dois()
    s, res, *_ = resolver(FORCAS)(projeto, ed)
    [(indices, _pav, b)] = mbl.apoios_discretizados(ed, s)
    assert len(s.vinculos) == len(indices) == 2 and not any(x.tipo == "elo_rigido" for x in s.barras)
    assert [s.vinculos[i].origem[0].elemento_id for i in indices] == b.pilares
    assert s.vinculos[indices[0]].entre_nos and not s.vinculos[indices[1]].entre_nos
    [e] = m.elementos
    assert any("com um nó por pilar" in a for a in e.avisos) and not any("trechos rígidos" in a for a in e.avisos)
    acoes = cm.acoes_na_fundacao(s, res, [c for c in m.combinacoes if c.nome == "CAR1"])["CAR1"]
    assert sum(a.N for a in acoes.values()) == pytest.approx(1400.0) and acoes[b.pilares[0]].N > acoes[b.pilares[1]].N
    assert sum(x.nk_max for x in e.estacas) == pytest.approx(1400.0 + PESO * 0.40 / 0.60, rel=1e-5)
    assert mbl.cargas_usadas(s)[b.id] == pytest.approx((1400.0 + PESO * 0.40 / 0.60) / 5, rel=1e-5)


def test_recalque_de_cada_pilar():
    """O pilar mais carregado afunda mais no bloco que flete que no rígido; e a malha, no ponto sob ele, desce o mesmo que ele."""
    ed, projeto, m = dois()
    _ed, _p, rigido = dois("rígido")
    [b] = ed.pavimentos[0].blocos
    pontos = [p[2:4] for p in m.lugares[b.id].pilares]
    w = [m.recalque_em(b.id, p, "CAR1") for p in pontos]
    [ident] = rigido.lugares
    do_rigido = [rigido.recalque_em(ident, p, "CAR1") for p in pontos]
    assert w[0] > do_rigido[0] and w[0] > w[1]
    sub = m._fundacoes[mbl.MINIMO][b.id][0].subestrutura
    plano, desce = sub.malha.nos[:, :2], -sub.deslocamentos_da_malha(m.deslocamentos(b.id, "CAR1"))[:, 2]
    primeiro = 2 + len(b.estacas)                                           # depois dos pilares e das cabeças
    for p, wp in zip(pontos, w):
        perto = np.argsort(np.hypot(*(plano[primeiro:] - p).T))[:4] + primeiro
        a = np.column_stack((np.ones(4), plano[perto] - p))                 # o plano pelos quatro nós, lido no eixo do pilar
        assert np.linalg.lstsq(a, desce[perto], rcond=None)[0][0] == pytest.approx(wp, rel=0.001)


def _dois_no_bloco(pos, **k):
    from tests.test_bloco_flexivel_portico_se3c import criterio_flexivel
    from tests.test_portico_molas_dos_blocos_p12e6 import _edificio
    ed, _p, projeto = _edificio(pos, modelo=3, dois=True, **k)
    criterio_flexivel(projeto, ed)
    return ed, projeto


def test_ordem_dos_pilares_no_bloco():
    """Os pilares do bloco na ordem inversa: as mesmas cargas nas estacas."""
    from tests.test_bloco_flexivel_portico_se3c import CINCO
    normais = []
    for inverte in (False, True):
        ed, projeto = _dois_no_bloco(CINCO)
        [b] = ed.pavimentos[0].blocos
        b.pilares = b.pilares[::-1] if inverte else b.pilares
        normais.append([x.nk_max for x in mc.calcular(projeto, ed, resolver(FORCAS)).elementos[0].estacas])
    assert normais[0] == pytest.approx(normais[1], rel=1e-9) and normais[0][0] > normais[0][1]


def test_estacas_sobrepostas_ficam_no_apoio_unico():
    """Estacas ø40 a 0,30 m: a conta delas não sai, e o bloco não pode ficar com um apoio, e uma mola horizontal inteira, por pilar."""
    ed, projeto = _dois_no_bloco([(-1.0, 0.0), (1.0, 0.0), (1.3, 0.0)])
    s = carregado(projeto, ed, {"PP": [(0.0, 500.0), (0.0, 500.0)]})
    assert len(s.vinculos) == 1 and not s.vinculos[0].acopladas


def test_pilares_no_mesmo_ponto():
    ed, projeto = _dois_no_bloco([(-1.0, 0.0), (1.0, 0.0), (0.0, 0.6)])
    ed.pilares[1].x, ed.pavimentos[1].vigas = 0.0, []
    s = carregado(projeto, ed, {"PP": [(0.0, 500.0)]})
    assert len(s.vinculos) == 1 and not any(d.codigo == "K6-VINCULO-DUPLO" for d in s.diagnosticos)


def test_pilar_que_nasce_em_laje_fica_na_base_dos_criterios():
    from tests.test_bloco_flexivel_portico_se3c import CINCO
    ed, projeto = _dois_no_bloco(CINCO)
    ed.pilares[1].nasce_em = "Laje"
    s = carregado(projeto, ed, {"PP": [(0.0, 500.0), (0.0, 500.0)]})
    assert not any(v.acopladas or v.entre_nos for v in s.vinculos)


def test_com_o_apoio_unico_desligado():
    """Flexível: a malha liga os pilares do mesmo jeito. Rígido: um apoio dos critérios por pilar, com o aviso."""
    from tests.test_bloco_flexivel_portico_se3c import CINCO
    from tests.test_portico_molas_dos_blocos_p12e6 import _avisos
    from tests.test_portico_molas_reacoes_se3e import criterio
    for flexivel in (True, False):
        ed, projeto = _dois_no_bloco(CINCO)
        criterio(projeto, ed, "portico_bloco_no_unico", 0.0)
        if not flexivel:
            projeto.criterios = [c for c in projeto.criterios if c.chave != "portico_bloco_das_estacas"]
        s = carregado(projeto, ed, {"PP": [(0.0, 500.0), (0.0, 500.0)]})
        assert len(s.vinculos) == 2 and all(bool(v.acopladas) == flexivel for v in s.vinculos)
        assert flexivel or "sem um apoio só" in _avisos(s)[0]


@pytest.mark.parametrize("muda", ["mola", "contorno", "sondagem"])
def test_sem_malha_volta_ao_apoio_unico(muda):
    from tests.test_portico_molas_dos_blocos_p12e6 import QUATRO, _edificio
    from tests.test_bloco_flexivel_portico_se3c import criterio_flexivel
    ed, _p, projeto = _edificio(QUATRO, modelo=3, dois=True, sondagem=muda != "sondagem")
    criterio_flexivel(projeto, ed)
    b = ed.pavimentos[0].blocos[0]
    if muda == "mola":
        b.mola_vertical = 1.0e6
    elif muda == "contorno":
        b.contorno = [(-1.4, -1.0), (1.4, -1.0), (1.0, 1.0), (-1.0, 1.0)]
    s = carregado(projeto, ed, {"PP": [(0.0, 500.0), (0.0, 500.0)]})
    assert len(s.vinculos) == 1 and sum(x.tipo == "elo_rigido" for x in s.barras) == 2


def test_uma_mola_para_os_dois_modelos():
    """Molas mínimas e máximas diferentes: os dois vínculos trocam juntos, e o pórtico do mínimo desce mais."""
    from tests.test_portico_molas_reacoes_se3e import criterio
    ed, projeto, _m = dois()
    criterio(projeto, ed, "portico_molas_vertical_minimo", 0.5)
    m = mc.calcular(projeto, ed, resolver(FORCAS))
    [b] = ed.pavimentos[0].blocos
    menos, mais = (m.recalque_em(b.id, (0.0, 0.0), "CAR1", x) for x in (mbl.MINIMO, mbl.MAXIMO))
    assert menos > 1.3 * mais
