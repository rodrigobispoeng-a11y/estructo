"""AS.11f: o guarda-corpo na escada de longarina central (D-4444) e a força no corrimão até o tubo, o pé e o topo (D-4445).

Oráculo: as contas à mão estão em cada teste, com as resistências da NBR 8800:2024."""
import copy
import math
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.aco import escada_central as ec
from estructo.aco import guarda_corpo_na_central as gc
from estructo.aco import verificacao_edificio as ve
from estructo.aco.conjuntos_soldados import sem_contato
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.cargas import guarda_corpos as gcs
from estructo.modelo import comandos
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import guarda_corpo_na_central as gn
from tests.test_escada_central_as11d import GAMAS, _central, _choques, _por_titulo, _suporte
from tests.test_macros_metalicas_met20d import _por

A36 = aco("ASTM A36")                    # fy 250, fu 400
POSTE = secao("TQ 50 × 3,00")
PLACA = gn.Placa(100.0, 92.7, 70.0, 50.0, (20.0, 72.7), 12.5, 5.0)


def _com_guarda(dela=None, **v):
    p, e, c = _central(**(dela or {}))
    return p, e, c, _por(e, cj.GUARDA_CORPO, base=[c.barras["LC1"]], **v)


def _postes(e, g) -> list:
    from estructo.modelo.macros_guarda_corpo import e_montante
    return [b for k, i in g.barras.items() if e_montante(k) for b in e.barras_metalicas if b.id == i]


def _feito(p, e):
    return ve.verificar(p, e, pdm.portico_resolvido(p, e))


# ------------------------------------------------------------------------------------------------ geometria
@pytest.mark.parametrize("dela, v", (({}, {}), ({"degrau": cj.DE_GRADE}, {}), ({"degrau": cj.DE_MADEIRA}, {}), ({"concreto": True}, {"diametro": '5/8"'}), ({}, {"na_central": cj.NA_ESQUERDA}),
                                     ({"bocel": 0.030, "ultimo": False}, {"vao_escada": 1.2}), ({"espelhos": 19, "frente": 80.0}, {})),
                         ids=("chapa", "grade", "madeira", "concreto", "de um lado", "bocel", "frente 80"))
def test_fecha_sem_choques(dela, v):
    _p, e, _c, _g = _com_guarda(dela, **v)
    assert not _choques(e) and not sem_contato(e)


def test_os_montantes_nas_pontas_dos_degraus():
    """17 degraus com o passo de 0,2666 × 0,18: 0,32 m do corrimão em cada um. Em 0,80 m cabem 2: montante a cada 2 degraus, 9 de cada lado, a 1,00/2 + 12,5 + 25 mm do eixo."""
    _p, e, c, g = _com_guarda()
    postes = _postes(e, g)
    assert len(postes) == 18
    assert {round(abs(b.inicio[0] - 4.5), 4) for b in postes} == {0.5375}
    _p, e, c, g = _com_guarda(na_central=cj.NA_ESQUERDA)
    assert len(_postes(e, g)) == 9 and all(b.inicio[0] < 4.5 for b in _postes(e, g))         # quem sobe olha para +y: a esquerda é −x


def test_o_peso_vai_para_a_longarina():
    _p, e, c, g = _com_guarda()
    pesos = gcs.pesos(e)
    assert set(pesos) == {c.barras["LC1"]}
    assert pesos[c.barras["LC1"]] == pytest.approx(gcs.peso_da_macro(g, {b.id: b for b in e.barras_metalicas}, {x.id: x for x in e.chapas_metalicas}))


def test_o_que_ele_recusa():
    _p, e, c = _central()
    for v in ({"fixacao": cj.EM_CIMA}, {"montante": "TC 48,30 × 2,65"}):
        with pytest.raises(comandos.ComandoRecusado, match="com placa parafusada na ponta"):
            _por(e, cj.GUARDA_CORPO, base=[c.barras["LC1"]], **v)
    outra = next(v for v in e.pavimentos[-1].vigas)
    with pytest.raises(comandos.ComandoRecusado, match="só dela"):
        _por(e, cj.GUARDA_CORPO, base=[c.barras["LC1"], outra.id])
    _por(e, cj.GUARDA_CORPO, base=[c.barras["LC1"]], na_central=cj.NA_ESQUERDA)
    with pytest.raises(comandos.ComandoRecusado, match="já tem guarda-corpo"):               # as nervuras dos degraus se repetiriam
        _por(e, cj.GUARDA_CORPO, base=[c.barras["LC1"]], na_central=cj.NA_DIREITA)


def test_ele_acompanha_a_escada():
    _p, e, c, g = _com_guarda()
    antes = dict(g.barras)
    novo = copy.deepcopy(c)
    novo.parametros["largura"] = 1.2
    comandos.aplicar(e, cj.lancar(e, novo))
    g = next(x for x in e.conjuntos_metalicos if x.id == g.id)
    assert g.barras == antes and {round(abs(b.inicio[0] - 4.5), 4) for b in _postes(e, g)} == {0.6375}
    assert not _choques(e) and not sem_contato(e)


# ------------------------------------------------------------------------------------------------ a ponta do degrau de aço
def test_braco_do_contato():
    # 2 parafusos de 1/2": 253,4 mm²; contato de 34,5 mm; k = 7,344: x = √(7,344² + 2 × 7,344 × 72,7) − 7,344 = 26,15; z = 72,7 − 8,72 = 63,98
    assert gc.braco_do_contato(253.35, 34.5, 72.7) == pytest.approx(63.98, abs=0.01)


def test_ligacao_do_montante():
    feito = _por_titulo(gc.na_ponta(1.0, 1.0, PLACA, 12.5, '1/2"', POSTE, 5.0, 485.0, A36))
    ft = 1000 / 63.98 / 2                                    # 7,815 kN em cada parafuso da fila mais longe
    assert feito["Parafusos do montante"].sd == pytest.approx(ft, rel=1e-3)
    assert feito["Parafusos do montante"].rd == pytest.approx(0.75 * math.pi * 12.7 ** 2 / 4 * 825 / 1.35 / 1e3, rel=1e-3)
    # por fora: b = 50 − 25 = 25; p da fila de baixo, a mais curta: 20 até a borda + 26,35 até o meio das filas
    x = feito["Flexão da placa do montante"]
    assert x.sd == pytest.approx(ft, rel=1e-3) and x.rd == pytest.approx(12.5 ** 2 * 46.35 * 400 / (4 * (25 - 6.35) * 1.1) / 1e3, rel=1e-3)
    # por dentro: b = 50 − 4,75 = 45,25; as duas filas a 20 mm da borda
    assert feito["Flexão da placa de dentro do degrau"].rd == pytest.approx(12.5 ** 2 * 46.35 * 400 / (4 * (45.25 - 6.35) * 1.1) / 1e3, rel=1e-3)
    # dois filetes em pé de 100: 1e6/(2 × 100²/6) + 1000/200
    assert feito["Solda do montante"].sd == pytest.approx(300 + 5)


def test_nervura_do_degrau():
    # chapa de 92,7 × 9,5 em balanço de 400; no assento, 92,7 − 8 − 9,5 = 75,2 mm
    _v, r = _suporte()                                       # assento de 9,5 × 280, filas a 110 do meio e parafusos a 90
    feito = _por_titulo(gc.da_nervura(1.0, 1.0, PLACA, r, 400.0, 12.7, 5.0, 5.0, 485.0, A36))
    rd = ec.chapa_em_pe(92.7, 9.5, 400.0, A36)[1]            # Tabela D.1, conferida em test_chapa_da_grade_em_balanco
    assert feito["Nervura do degrau"].sd == pytest.approx(1 / rd + 1000 / (9.5 * 92.7 * 250 / 1.1))
    assert feito["Nervura do degrau no assento"].sd == pytest.approx(1e6 / (9.5 * 75.2 ** 2 / 4 * 250 / 1.1) + 1000 / (9.5 * 75.2 * 250 / 1.1))
    assert feito["Solda da nervura na placa de dentro"].sd == pytest.approx(3e6 / 92.7 ** 2 + 1000 / 185.4)
    assert feito["Solda da nervura no assento"].sd == pytest.approx(3e6 / 280 ** 2 + 1000 / 560)
    # assento: 1000/220/2 = 2,273 kN em cada parafuso, a 90 − 4,75 = 85,25 da nervura; p = 30 + 110 = 140
    x = feito["Flexão do assento na nervura"]
    assert x.sd == pytest.approx(1000 / 440) and x.rd == pytest.approx(9.5 ** 2 * 140 * 400 / (4 * (85.25 - 6.35) * 1.1) / 1e3)


def test_placa_embaixo_da_prancha():
    from estructo.aco import degraus_da_escada as dc
    a = {"t": 19.0, "filas": (55.0, 165.0), "coluna": 55.0, "meia": 85.0, "dentro": 195.0, "passa": 10.0}
    v = cj.padroes(cj.ESCADA_CENTRAL)
    m = dc.Madeira(v["madeira"], v["umidade"])
    feito = _por_titulo(gc.na_prancha(1.1, 1.0, a, '1/2"', "ASTM A325", POSTE, 5.0, 485.0, A36, m, 70.0))
    # 1,1 kN·m em 110 mm: 10 kN na fila, 5 em cada parafuso; a prancha aperta 60 × 170 mm
    assert feito["Apoio da prancha na placa do montante"].sd == pytest.approx(10000 / (60 * 170))
    # a placa, na face do montante: 50 + 2 × 19 = 88 mm: 88 × 19²/4 × 250/1,1 = 1,805 kN·m
    x = feito["Flexão da placa do montante"]
    assert (x.sd, x.rd) == (1.1, pytest.approx(1.805, abs=1e-3))
    arruela, pino = (dc.no_piso_de_madeira(m, 12.7, 14.3), dc.pino(m.classe, m.umidade, 70.0, 12.7, 825.0, 55.0))
    assert feito["Parafuso do montante na prancha"].sd == pytest.approx(5 / arruela + 0.25 / pino, rel=0.02)


def test_prancha_com_o_montante():
    # 1,0 kN·m em 170 mm da prancha de 70: 6e6/(170 × 70²) = 7,20 MPa; a sobrecarga de 3 kN/m²: 1,5 × 3 × 0,28 × 0,4²/2 = 0,1008 kN·m em 280 mm: 0,44
    v = {**cj.padroes(cj.ESCADA_CENTRAL), "degrau": cj.DE_MADEIRA, "permanente": 0.0}
    x = ec.prancha_com_corrimao(v, 400.0, 280.0, 0.0, GAMAS, 1.0)[0]
    assert x.sd == pytest.approx(7.203 + 6e6 * 0.1008 / (280 * 4900), abs=1e-3)


# ------------------------------------------------------------------------------------------------ no suporte e no tubo
def test_suporte_com_a_forca_de_traves():
    # além de `test_suporte_do_degrau`, 2 kN de través na altura da chapa deitada, a `livre` do tubo
    v, r = _suporte()
    sem, com = (_por_titulo(ec.do_suporte(v, r, (5.0, 1.8, 0.0), 6.0, (6.3, 350.0), h)) for h in (0.0, 2.0))
    # o degrau 2 é o último e para 5 mm antes: meio em 0,4475. Alto do tubo na frente dele: 0,6 × (0,4475 − 0,125) − 0,105 = 0,0885; a chapa deitada, por baixo, em 0,36 − 0,092 − 0,0095 = 0,2585
    livre = 170.0
    n = 2.5 + (1800 + 2 * livre) / 159.5
    chapa, comp = 9.5 * 250 * 250 / 1.1 / 1000, 250 * math.hypot(1, 0.6)
    chi = (2.5 + 1800 / 159.5) / chapa / sem["Chapa em pé do suporte"].sd
    # cada chapa leva 1 kN, com meia altura de braço: 85 kN·mm contra 250 × 9,5²/4 × 250/1,1
    assert com["Chapa em pé do suporte"].sd == pytest.approx(n / chi / chapa + 85e3 / (250 * 9.5 ** 2 / 4 * 250 / 1.1), rel=1e-6)
    # no tubo: 1000 N/L e o momento em binário nos 60 mm em que a chapa encosta
    assert com["Solda do suporte no tubo"].sd == pytest.approx(1000 * n / comp + 1000 * (1 + 85 / 60) / comp)


def test_primeiro_degrau_com_o_montante():
    # 1,45 kN·m entre as chapas, a 159,5 mm uma da outra: 9,09 kN; menos metade da carga de 2 kN
    v, r = _suporte()
    x = _por_titulo(ec.do_primeiro(v, r, 2.0, 1.0, 280.0, 200.0, (300.0, 19.0), 22.0, 6.0, 25.0, 1.45))
    q = {p.simbolo: p.valor for p in x["Flexão da placa do pé no primeiro degrau"].passos}
    assert q["binário"] == pytest.approx(1450 / 159.5) and q["puxa"] == pytest.approx(1450 / 159.5 - 1)


def test_do_corrimao_ao_tubo():
    """Tubo de 0,5 a 4,5 m em planta, subindo 0,75 por metro (inclina 1,25), com o eixo no piso em 0,5. Montantes em 0,0; 1,5 e 3,5 m com 1, 2 e 2 kN e o corrimão a 1,25; 2,25 e 3,75 m."""
    r = SimpleNamespace(pe=0.5, inclina=1.25, da_placa=0.05, eixo=lambda x: 0.75 * (x - 0.5), s=SimpleNamespace(nos=[(0.5, 0.0), (4.5, 3.0)]))
    x = gc.NaEscada([(0.0, 1.0, 1.25), (1.5, 2.0, 2.25), (3.5, 2.0, 3.75)], [0.18, 1.1, 2.6]).no_tubo(r)
    # o primeiro na placa: 1,25 − 0,05 = 1,20 kN·m. No tubo: 2 × (2,25 − 0,75) = 3,0 a 1/4 do vão e 2 × (3,75 − 2,25) = 3,0 a 3/4
    assert (x.na_placa, x.torcao_no_pe, x.torcao_no_topo) == (pytest.approx(1.2), pytest.approx(3.0), pytest.approx(3.0))
    # biengastada, com 5 m ao longo do tubo: P·a²·b/L² = 2 × 1,25² × 3,75/25 + 2 × 3,75² × 1,25/25 = 0,469 + 1,406
    assert (x.engaste_no_pe, x.engaste_no_topo) == (pytest.approx(1.875), pytest.approx(1.875))
    # de través: 2 × 1/4 + 2 × 3/4 = 2 em cima; embaixo, 2 + 1 do primeiro. Momento nos quartos: 2 kN × 1,0 m × 1,25
    assert (x.traves_no_topo, x.traves_no_pe, x.momento) == (pytest.approx(2.0), pytest.approx(3.0), pytest.approx(2.5))


def _em_elementos(comp, seno, gj_ei, forcas, momentos, presas):
    """Oráculo independente: o tubo inclinado em 40 elementos, cada nó com o deslocamento de través, o giro no eixo `n` (normal ao tubo, no plano vertical dele) e a torção. `forcas` e
    `momentos` por nó: kN de través e kN·m em torno do eixo em planta. `presas`: quais pontas não giram em torno da vertical; nenhuma gira em torno do eixo em planta. Devolve, nas duas
    pontas, os momentos de apoio em torno do eixo em planta e da vertical, e as forças de través."""
    n, c, ei = 40, math.sqrt(1 - seno ** 2), 1.0e4
    a, k, f = comp / n, np.zeros((3 * (n + 1),) * 2), np.zeros(3 * (n + 1))
    flexao = ei / a ** 3 * np.array([[12, 6 * a, -12, 6 * a], [6 * a, 4 * a * a, -6 * a, 2 * a * a], [-12, -6 * a, 12, -6 * a], [6 * a, 2 * a * a, -6 * a, 4 * a * a]])
    for e in range(n):
        gl = [3 * e, 3 * e + 1, 3 * e + 3, 3 * e + 4]
        k[np.ix_(gl, gl)] += flexao
        gl = [3 * e + 2, 3 * e + 5]
        k[np.ix_(gl, gl)] += gj_ei * ei / a * np.array([[1, -1], [-1, 1]])
    f[0::3] = forcas
    # para fora e para cima, a força no corrimão gira para −x: ao longo do tubo (c, 0, s) e no eixo n (−s, 0, c)
    f[2::3], f[1::3] = -np.asarray(momentos) * c, np.asarray(momentos) * seno
    duro, molas = 1e9, []
    for no, presa in zip((0, n), presas):
        q = 3 * no
        for linha in ([(q, 1.0)], [(q + 2, c), (q + 1, -seno)], *(([(q + 2, seno), (q + 1, c)],) if presa else ())):
            v = np.zeros(len(f))
            for gl, x in linha:
                v[gl] = x
            k += duro * np.outer(v, v)
            molas.append((no, v, linha))
    u = np.linalg.solve(k, f)
    saida = {0: [0.0, 0.0, 0.0], n: [0.0, 0.0, 0.0]}
    for no, v, linha in molas:
        qual = 2 if len(linha) == 1 else 0 if linha[1][1] == -seno and linha[0][1] == c else 1
        saida[no][qual] = abs(duro * float(v @ u))
    return saida[0], saida[n]


@pytest.mark.parametrize("seno", (0.0, 0.5596))
def test_o_que_a_ponta_do_tubo_entrega(seno):
    """Os quatro estados das pontas contra uma barra em elementos finitos escrita aqui, com 1,5 kN/m de través e 2,6 kN·m por metro em torno do eixo em planta."""
    comp, n = 5.15, 40
    parte = np.full(n + 1, comp / n)
    parte[[0, -1]] /= 2
    forcas, momentos = 1.5 * parte, 2.6 * parte
    x = np.linspace(0.0, 1.0, n + 1)
    q = gc.NoTubo(0.0, float(momentos @ (1 - x)), float(momentos @ x), float(forcas @ (1 - x)), float(forcas @ x), 0.0, comp * float(forcas @ (x * (1 - x) ** 2)), comp * float(forcas @ (x ** 2 * (1 - x))))
    feito = gc.nas_pontas(q, (0.0, 0.0), seno, comp, 0.6)
    for estado, presas in zip(feito, ((False, False), (True, True), (True, False), (False, True))):
        for ponta, oraculo in zip(estado, _em_elementos(comp, seno, 0.6, forcas, momentos, presas)):
            assert ponta == pytest.approx(oraculo, abs=0.02), presas


def test_engaste_de_barra_em_nivel():
    # w·L²/12 com as duas presas e w·L²/8 com uma só; a força de través vai de w·L/2 a 5·w·L/8
    q = gc.NoTubo(0.0, 0.0, 0.0, 3.0, 3.0, 0.0, 1.2 * 25 / 12, 1.2 * 25 / 12)
    _livre, presas, no_pe, _no_topo = gc.nas_pontas(q, (0.0, 0.0), 0.0, 5.0, 0.6)
    assert presas[0] == (pytest.approx(0.0), pytest.approx(2.5), pytest.approx(3.0))
    assert no_pe[0] == (pytest.approx(0.0), pytest.approx(3.75), pytest.approx(3.75)) and no_pe[1][1:] == (pytest.approx(0.0), pytest.approx(2.25))


def test_o_peso_de_um_lado_torce_o_tubo():
    """2,4 kN a 0,5375 m do eixo, com 1,25: 1,61 kN·m, repartidos pelos montantes. Com os dois lados o peso se anula no tubo e fica só no degrau."""
    from estructo.modelo import macros_escada_central as mc
    for lados, n in ((cj.NA_ESQUERDA, 1), (cj.DOIS_LADOS, 2)):
        _p, e, c, g = _com_guarda(na_central=lados)
        r = mc.resolver(c, cj.conferir(c.tipo, c.parametros), e)
        barras = {b.id: b for b in e.barras_metalicas}
        kn = gcs.peso_da_macro(g, barras, {x.id: x for x in e.chapas_metalicas}) / n
        sem, com = (gc.na_escada(e, c, r, barras, 1.5, x) for x in (0.0, 1.25))
        assert len(com) == n

        def toda(x):
            t = x.no_tubo(r)
            return t.na_placa + t.torcao_no_pe + t.torcao_no_topo
        assert toda(com[0]) - toda(sem[0]) == pytest.approx(1.25 * kn * 0.5375 if n == 1 else 0.0, abs=1e-6)
        assert com[0].momento(0.1)[0] - sem[0].momento(0.1)[0] == pytest.approx(1.25 * kn * 0.5375 / 9)


def test_forca_de_traves_no_topo():
    # 2 kN de través, parafusos a 50 mm da ponta do tubo de 100: chapa de 200 × 9,5 no lado fraco, 100 kN·mm; o cordão, a 200 mm deles, em binário nos 60 mm em que a chapa encosta
    contorno = [(-200.0, 200.0), (-200.0, 0.0), (100.0, 0.0)]
    sem, com = (ec.solda_no_topo(10.0, 0.0, contorno, 150.0, 6.0, (6.3, 350.0), 9.5, A36, 485.0, fy) for fy in (0.0, 2.0))
    assert com[1].sd - sem[1].sd == pytest.approx(100e3 / (200 * 9.5 ** 2 / 6 * 250 / 1.1))
    assert com[0].sd == pytest.approx(math.hypot(10000 / 300 + 6 * 2e6 / 300 ** 2, 2000 / 300 * (1 + 200 / 60)))


def test_corrimao_junto_com_a_sobrecarga():
    assert gc.juntas(6.0, 2.0) == pytest.approx(6 + 0.7 * 2) and gc.juntas(1.0, 4.0) == pytest.approx(0.7 + 4)


def test_tubo_dobrado_de_lado():
    s, m = secao("TQ 200 × 9,50"), aco("ASTM A36")
    from estructo.aco import barras as ba
    my, v = ba.flexao_y(s, m).rd, ba.cortante_y(s, m).rd
    feito = {x.titulo: x for _n, x in ec.do_tubo(s, m, 5.0, np.zeros((1, 3, 6)), ["ELU"], {gc.FORCA: 2.0}, 0.6, {gc.FORCA: (3.0, 1.5)})}
    # até 20 % da torção resistente ela não entra (5.5.1.2): só 3 + 2 × 0,6 = 4,2 kN·m de lado
    assert feito["Torção da longarina"].aproveitamento < 0.2
    assert feito["Flexão com torção da longarina"].sd == pytest.approx(4.2 / my, rel=1e-3) and 1.5 / v < 0.2


@pytest.mark.parametrize("meio", (-1e-6, 0.0, 1e-6))
def test_so_o_chumbador_da_frente_leva_o_primeiro_degrau(meio):
    """Seis chumbadores a 95 mm um do outro ao longo e a 110 mm do eixo; tubo de 150 mm de largura. Torção de 2 kN·m: binário de 2000 / (110 + 75) = 10,811 kN, inteiro num
    chumbador da frente, esteja a fila do meio um pouco antes ou depois do eixo pelo arredondamento."""
    from estructo.aco import pe_topo_escada as pt
    furos = [(a, b) for a in (-95.0, meio, 95.0) for b in (-110.0, 110.0)]
    feito = pt.pe_da_central((0.0, 0.0, -20.0), 2.0, 0.0, furos, (310.0, 290.0), 12.5, (290.0, 150.0), 6.3, 5.0, 485.0, 16.0, 100.0, 0.0, 25.0, aco("ASTM A36"), True)
    assert max(x.sd for x in feito if x.titulo == "Chumbadores do pé: tração no chumbador") == pytest.approx(2000 / 185, rel=1e-4)


# ------------------------------------------------------------------------------------------------ no edifício
@pytest.mark.parametrize("lados", (cj.DOIS_LADOS, cj.NA_ESQUERDA), ids=("dos dois lados", "de um lado"))
@pytest.mark.parametrize("dela", ({}, {"degrau": cj.DE_GRADE}, {"degrau": cj.DE_MADEIRA}, {"concreto": True}), ids=("chapa", "grade", "madeira", "concreto"))
def test_a_partida_com_guarda_corpo(dela, lados):
    """Na viga de aço tudo passa. Na de concreto de 20 cm a borda não segura os chumbadores do topo, e a conta tem de mostrar (D-4445)."""
    p, e, _c, _g = _com_guarda(dela, na_central=lados)
    feito = _feito(p, e)
    linhas = {x.nome: x for x in feito.perfis if x.nome[:3] in ("EV1", "GC1")}
    assert {"EV1-suporte", "EV1-longarina", "EV1-pé", "EV1-topo"} <= set(linhas)
    assert {n for n, x in linhas.items() if x.aproveitamento > 1.001} == ({"EV1-topo"} if dela.get("concreto") else set())
    for nome in ("EV1-pé", "EV1-topo", "EV1-longarina"):
        assert any("corrimão" in x.combinacao for x in linhas[nome].verificacoes), nome
    base = {x.nome for x in next(x for n, x in linhas.items() if n.startswith("GC1-") and any(y.nome == "Solda do montante" for y in x.verificacoes)).verificacoes}
    assert {"Parafusos do montante", "Solda do montante", "Flexão da placa do montante"} <= base
    assert ("Parafuso do montante na prancha" if dela.get("degrau") == cj.DE_MADEIRA else "Nervura do degrau") in base


def test_a_forca_no_tubo_sai_do_corrimao_inteiro():
    """1,5 × 1,0 kN/m em cada lado: a força de través no pé e no topo soma a de todos os montantes, que levam o corrimão inclinado inteiro."""
    from estructo.modelo import macros_escada_central as mc
    _p, e, c, _g = _com_guarda()
    r = mc.resolver(c, cj.conferir(c.tipo, c.parametros), e)
    lados = gc.na_escada(e, c, r, {b.id: b for b in e.barras_metalicas}, 1.5)
    assert len(lados) == 2
    s = r.s
    entre = (s.degraus[-1].x - s.degraus[0].x) * math.hypot(1.0, s.e / s.p)                  # entre o primeiro e o último montante
    for x in lados:
        t = x.no_tubo(r)
        assert t.traves_no_pe + t.traves_no_topo == pytest.approx(sum(q[1] for q in x.postes))
        assert 1.5 * entre < t.traves_no_pe + t.traves_no_topo < 1.5 * (entre + 1.6)
        assert {round(q[2] - z, 3) for q, z in zip(x.postes, x.cotas)} and all(1.0 < q[2] - z < 1.3 for q, z in zip(x.postes, x.cotas))
    dobro = gc.na_escada(e, c, r, {b.id: b for b in e.barras_metalicas}, 3.0)[0].no_tubo(r)
    assert dobro.torcao_no_topo == pytest.approx(2 * lados[0].no_tubo(r).torcao_no_topo)


def test_guarda_corpo_copiado_sozinho_avisa():
    """A cópia sem a escada continua presa nela: a força do primeiro segue nas contas, e o aviso manda desfazer."""
    from estructo.modelo import nos_metalicos as nm
    p, e, c, g = _com_guarda()
    antes = {x.nome: x.aproveitamento for x in _feito(p, e).perfis}
    comandos.aplicar(e, nm.copiar(e, [*g.barras.values(), *g.criadas.values()], (3.0, 0.0, 0.0)))
    assert len([x for x in e.conjuntos_metalicos if x.tipo == cj.GUARDA_CORPO]) == 2
    feito = _feito(p, e)
    depois = {x.nome: x.aproveitamento for x in feito.perfis}
    assert depois["EV1-pé"] >= antes["EV1-pé"] - 0.01 and depois["EV1-topo"] >= antes["EV1-topo"] - 0.01
    assert any("dois guarda-corpos" in x for x in feito.avisos)


def test_peca_fora_do_modelo_avisa():
    p, e, c, g = _com_guarda()
    n = next(k for k in g.criadas if k.startswith("NV"))
    q = copy.copy(e)
    q.chapas_metalicas = [x for x in e.chapas_metalicas if x.id != g.criadas[n]]
    assert any("GC1" in x and "nervura" in x for x in _feito(p, q).avisos)
