"""PRE.23q (27/12/2026, D-3624 e D-4100): em «Ferros em 3D», a alça grossa na viga I de alma de 12 cm e o cobrimento dos estribos na aba baixa do L e do T
invertidos e no dente mais largo que a alma. Oráculos: contas à mão e o verificador de colisões."""
import math

import pytest
from test_viga_peca_armadura_pre16c import DENTES, _edificio, _sem_forma

from estructo.aplicacoes import detalhar
from estructo.colisao import barra3d as b3
from estructo.colisao import colocacao as co
from estructo.colisao import propostas as pr
from estructo.colisao import realista as rl

ENV = 1.15 / 2000.0                                                     # m por mm de bitola, o raio com as nervuras


def _viga(forma, b, h, vao, dente):
    p, e = _edificio((0.0, vao), b, h, secao_peca=forma, **({} if dente else {k: 0.0 for k in DENTES}))
    _sem_forma(p)
    doc, = detalhar.gerar(p, e, ("vigas",))[0]
    return doc.aplicacao["modelo_3d"], co.do_documento(doc)


def _graves(c):
    itens = [i[0] if isinstance(i, tuple) else i.ocorrencia for i in pr.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos)).itens]
    return [i.mensagem for i in itens if i.severidade == "grave"]


@pytest.mark.parametrize("b,h,vao,dente,phi", [(0.30, 0.60, 10.0, False, 16.0), (0.35, 0.70, 12.0, False, 20.0), (0.35, 0.70, 12.0, True, 20.0),
                                               (0.40, 0.80, 8.0, True, 16.0), (0.50, 0.90, 7.0, True, 16.0), (0.50, 1.00, 12.0, False, 25.0)])
def test_alca_grossa_na_alma_fina(b, h, vao, dente, phi):
    d, c = _viga("I", b, h, vao, dente)
    alcas = [x for x in c.barras if x.id.startswith("ALÇA")]
    assert {x.bitola for x in alcas} == {phi} and len(alcas) == 2 and not _graves(c)
    for x, lugar in zip(alcas, (d["alca"]["lugar"], d["comprimento"] - d["alca"]["lugar"])):
        assert abs((x.pontos[4][0] + x.pontos[5][0]) / 2 - lugar) <= 0.04 + 1e-9


def test_a_barra_do_meio_da_passagem_a_alca():
    """35 × 70 com ø20: do eixo da alma à face de dentro do estribo ø5, 6 − 2,5 − 0,5 = 3,0 cm. A barra de pele ø6,3 encosta nele: sobram 3,0 − 0,315 − 0,362 = 2,32 cm
    se só as bitolas se tocam e 3,0 − 0,04 − 0,725 = 2,24 se as nervuras também. A alça e meia barra do meio pedem 2,0 + 0,575 + 0,14 de folga = 2,715:
    a barra sai de 4,0 a 4,8 mm, para um lado em cada alça, sem mudar de altura."""
    d, c = _viga("I", 0.35, 0.70, 12.0, False)
    meio = next(x for x in c.barras if x.papel == "longitudinal" and x.bitola == 10.0 and x.pontos[1][2] > 0.6 and abs(x.pontos[1][1] - 0.175) < 0.02)
    a, z = meio.pontos[1], meio.pontos[2]
    assert a[2] == z[2] and a[1] + z[1] == pytest.approx(0.35, abs=1e-6)

    def fora(x):
        return a[1] + (z[1] - a[1]) * (x - a[0]) / (z[0] - a[0]) - 0.175
    pele = min(abs(x.pontos[0][1] - 0.175) for x in c.barras if x.bitola == 6.3 and x.papel == "longitudinal" and x.pontos[0][2] < 0.6 and
               abs(x.pontos[0][1] - 0.175) < 0.05)
    livre = pele - 6.3 * ENV
    assert 0.0223 <= livre <= 0.0233
    falta = 0.020 + 10.0 * ENV + 0.0014 - livre
    lugar = d["alca"]["lugar"]
    assert 0.0039 <= falta <= 0.0049 and (fora(lugar), fora(d["comprimento"] - lugar)) == pytest.approx((-falta, falta), abs=1e-6)


def test_o_estribo_da_passagem_a_alca():
    """40 × 80 com dente: o que a alça ainda encontraria sai do lugar da prancha até 3 cm; a quantidade é a mesma."""
    d, c = _viga("I", 0.40, 0.80, 8.0, True)
    m = d["mesas"][1]
    passo = (m["s1"] - m["s0"]) / m["quantidade"]
    # o primeiro ponto do estribo da mesa fica meia espessura ao lado do plano dele
    xs = sorted(x.pontos[0][0] + m["phi"] * ENV for x in c.barras if x.marca == m["marca"])
    fora = [abs(x - (m["s0"] + passo * (i + 0.5))) for i, x in enumerate(xs)]
    assert len(xs) == m["quantidade"] and 0.001 < max(fora) <= 0.03 + 1e-9


@pytest.mark.parametrize("forma,b,h,dente", [("L invertido", 0.30, 0.60, False), ("L invertido", 0.40, 0.80, True), ("T invertido", 0.60, 0.60, False),
                                             ("T invertido", 0.50, 0.70, True)])
def test_estribo_da_aba_baixa_com_o_cobrimento(forma, b, h, dente):
    """Aba de 10 cm com 2,5 de cobrimento: estribo de 5 cm de altura, com o eixo do ramo de cima a 7,25 do fundo. O centro da dobra (pino de 3ø, raio 1 cm no eixo) fica
    a 6,25. A ponta de baixo, reta de 5 cm, desce até 6,25 − (1 + 0,25)·cos α − 5·sen α: a 45° acaba a 1,83 cm da face; a 35°, a 2,36; a 30°, a 2,67. No L, os
    ganchos vão para o canto debaixo da alma, onde a 45° a ponta sobe por ela."""
    d, c = _viga(forma, b, h, 6.0, dente)
    marca = next(m["marca"] for m in d["mesas"])
    baixos = [x for x in c.barras if x.marca == marca]
    assert not _graves(c) and all(not x.fechada for x in baixos)
    a, z = sorted((x.pontos[0], x.pontos[-1]) for x in baixos)[len(baixos) // 2]
    if forma == "L invertido":
        assert min(a[1], z[1]) > b - 0.12 and max(a[2], z[2]) > 0.06
        return
    assert min(a[2], z[2]) - 0.0025 * math.cos(math.radians(30.0)) == pytest.approx(0.0267, abs=2e-4)


def test_ganchos_deitados():
    """Retângulo de 25 × 5 cm, a 30°: as duas pontas paralelas, a 30° do lado maior e a 2 raios uma da outra, com 5 cm retos depois da dobra."""
    b = b3.Barra3D("E", ((0.0, 0.0, 0.0), (0.0, 0.25, 0.0), (0.0, 0.25, 0.05), (0.0, 0.0, 0.05)), bitola=5.0, aco="60A", uso="estribo", papel="estribo", fechada=True)
    r = b3.raio_dobra(b)
    for canto in range(4):
        q = rl.estribo_com_ganchos(b, canto=canto, defasagem=0.0, local=True, graus=30.0)
        trechos = b3.curva(q)
        retos = [(t.inicio, t.fim) for t in (trechos[0], trechos[-1])]
        (p0, p1), (q0, q1) = retos
        assert [math.dist(*x) for x in retos] == pytest.approx([0.05, 0.05])
        for p, s in ((p1, p0), (q0, q1)):
            assert abs(s[2] - p[2]) / 0.05 == pytest.approx(0.5) and abs(s[1] - p[1]) / 0.05 == pytest.approx(math.cos(math.radians(30.0)))
        assert math.dist(p1, q0) == pytest.approx(2 * r)
    assert rl.estribo_com_ganchos(b, canto=2) == rl.estribo_com_ganchos(b, canto=2, graus=45.0)


def test_ultimo_estribo_do_dente_largo():
    """I 40 × 80 com dente de 25 cm da largura da mesa: a face dele à vista, atrás, pede 25 − 2,5 − 0,36 = 22,14 cm no eixo do último estribo ø6,3. Pela prancha
    ele ficava a 22,5 + 0,32, com 1,9 cm de cobrimento."""
    d, c = _viga("I", 0.40, 0.80, 8.0, True)
    marca = next(v["marca"] for v in d["pontas"][0]["verticais"] if v["phi"] == 6.3)
    do_inicio = [min(p[0] for p in x.pontos) for x in c.barras if x.marca == marca and x.pontos[0][0] < 1.0]
    assert len(do_inicio) == 5 and 0.215 <= max(do_inicio) <= 0.2214 + 1e-6 and not _graves(c)


@pytest.mark.parametrize("forma", ["T", ""])
def test_viga_com_capa_segue_desviando_dos_ganchos(forma):
    """O estribo que sobe até a capa passa do topo da peça: isso não é seção que não o contém, e ele segue desviando dos ganchos das barras."""
    from test_viga_capa_negativa_pre11b import _engastada
    p, e = _engastada(secao_peca=forma, q=15.0)
    docs = [x for x in detalhar.gerar(p, e, ("vigas",))[0] if (x.aplicacao or {}).get("tipo") == "viga_peca"]
    assert docs and all(x.aplicacao["modelo_3d"]["altura_do_estribo"] > max(v for *_s, q in x.aplicacao["modelo_3d"]["trechos"] for _u, v in q) for x in docs)
    for x in docs:
        c = co.do_documento(x)
        assert not _graves(c) and not [b.id for b in c.barras if b.papel == "estribo" and b.fechada]
