"""PRE.23j (26/12/2026, D-4102 a D-4104): o aço do vento no diafragma, nas pranchas do pré-moldado. Oráculos: contas à mão nas docstrings."""
import copy
import math
import sys
from pathlib import Path

import pytest
from shapely.geometry import LineString, Polygon, box
from test_diafragma_pre23i import galpao

from estructo import execucao_global
from estructo.aplicacoes import detalhar, ligacoes_do_pilar
from estructo.aplicacoes import diafragma_desenho as dgd
from estructo.aplicacoes import trelicada_desenho as td
from estructo.desenho import documento as dd
from estructo.lajes import diafragma_armadura as da
from estructo.lajes import diafragma_pre as dg
from estructo.modelo.bainhas_da_capa import BainhaDaCapa

sys.path.append(str(Path(__file__).resolve().parents[1] / "tools" / "bench"))
from capturar_pre23j import XS, montar  # noqa: E402

FYD = 500.0 / 1.15                                           # MPa


@pytest.fixture(scope="module")
def dois_pisos():
    projeto, e = montar()
    lista = dg.do_modelo(projeto, e)
    return projeto, e, lista, da.do_edificio(projeto, e, lista)


# --- contas ----------------------------------------------------------------------------------------------------------------
def test_aco_da_ligacao():
    """43,478 kN por cm² de CA-50. N = 43,478 e V = 0: 1 cm². V = 52,174 numa face, com µ = 0,6: 52,174/(0,6 · 43,478) = 2 cm²; em duas, 1 cm²."""
    assert da.as_da_ligacao(43.478, 0.0, 1) == pytest.approx(1.0, abs=1e-4)
    assert da.as_da_ligacao(-43.478, 52.174, 1) == pytest.approx(3.0, abs=1e-4)
    assert da.as_da_ligacao(43.478, -52.174, 2) == pytest.approx(2.0, abs=1e-4)


def test_barras_da_fila():
    """Traspasse de 0,55. 9,54 m: uma. 24,09: três têm 2 traspasses, 25,19 de barra, 12 + 13,19; o resto de 1,19 é curto, 13,19/2 = 6,595, em cm
    inteiros 6,60. 20 m: 12 + 8,55."""
    assert da.dividir(9.54, 0.55) == (9.54,)
    assert da.dividir(24.09, 0.55) == pytest.approx((12.0, 6.60, 6.60))
    assert da.dividir(20.0, 0.55) == pytest.approx((12.0, 8.55))
    for total in (12.01, 23.4, 23.46, 37.0, 61.3):
        pecas = da.dividir(total, 0.55)
        assert max(pecas) <= 12.0 and 0.55 <= (sum(pecas) - total) / (len(pecas) - 1) + 1e-9 < 0.57


def test_lugares_das_bainhas():
    """Furo de 38 mm, 2,5 cm de concreto em volta: 4,4 cm da face e 6,3 entre eixos. Em 50 cm: três a 10, 25 e 40; sete não têm lugar entre 10 e 40
    (6 · 6,3 = 37,8) e vão às faces, de 4,4 a 45,6; oito (44,1) não cabem. Com uma bainha de viga em 25, as três fogem dela."""
    assert da._lugares(3, 0.0, 0.5, 0.038, (), 0.0) == pytest.approx([0.10, 0.25, 0.40])
    sete = da._lugares(7, 0.0, 0.5, 0.038, (), 0.0)
    assert (sete[0], sete[-1]) == pytest.approx((0.044, 0.456))
    assert da._lugares(8, 0.0, 0.5, 0.038, (), 0.0) is None
    viga = BainhaDaCapa("P", 4.5, "u", 0.25, 0.038, 16.0, "V1", 0.25, 1.0, 4.5)
    fora = da._lugares(3, 0.0, 0.5, 0.038, (viga,), 0.0)
    assert min(abs(p - 0.25) for p in fora) >= 0.063 - 1e-6 and min(b - a for a, b in zip(fora, fora[1:])) >= 0.063 - 1e-6


def test_lados_do_contorno_com_dente():
    """Retângulo de 10 × 6 com um dente de 20 cm na face de baixo, de x = 4 a 10: quatro lados, e o de baixo corre reto pelo dente, em y = 0,20."""
    lados = da.lados(Polygon([(0, 0), (4, 0), (4, 0.2), (10, 0.2), (10, 6), (0, 6)]))
    assert len(lados) == 4
    baixo = next((a, b) for a, b in lados if abs(a[1] - b[1]) < 1e-9 and a[1] < 1.0)
    assert sorted(p[0] for p in baixo) == pytest.approx([0.0, 10.0]) and baixo[0][1] == pytest.approx(0.2)


# --- o edifício de dois pisos --------------------------------------------------------------------------------------------------
def test_borda_com_o_braco_que_encolhe(dois_pisos):
    """Vento a 90° no Piso 1: a conta usa z = Md/(As · fyd). As 4 barras ficam depois do pilar-parede de 1,60 m: a primeira a 114 cm da borda da laje
    e o centro do grupo a 114 + 7,5 = 121,5 cm. De fila a fila sobram h − 2 · 1,215, com h = z/0,8, e o aço cresce na razão dos braços."""
    _p, _e, lista, (piso, _cob) = dois_pisos
    d = next(x for x in lista if x.ocorrencia == 1 and x.graus == 90 and x.pavimento_id == piso.pavimento_id)
    longas = [b for b in piso.bordas if abs(b.a[0] - b.b[0]) > 20.0]
    assert len(longas) == 2
    z = d.md / (d.borda * FYD / 10.0)
    for b in longas:
        assert (b.n, b.phi, b.recuo) == (4, 8.0, 1.14)
        assert b.necessaria == pytest.approx(d.borda * z / (z / 0.8 - 2.0 * 1.215), rel=1e-6)
        assert 3 * math.pi * 0.16 < b.necessaria <= b.adotada == pytest.approx(4 * math.pi * 0.16)


def test_barra_da_borda_nao_fura_pilar_nem_sai_da_laje(dois_pisos):
    _p, e, _l, armaduras = dois_pisos
    for arm in armaduras:
        pav = next(p for p in e.pavimentos if p.id == arm.pavimento_id)
        piso, pilares = dg.Piso(e, pav, 1), da._pilares_no_piso(e, pav)
        assert len(arm.bordas) == 4
        for b in arm.bordas:
            for i in range(b.n):
                d = i * da.ENTRE_BARRAS
                barra = LineString([(p[0] + b.dentro[0] * d, p[1] + b.dentro[1] * d) for p in (b.a, b.b)]).buffer(b.phi / 2000.0)
                assert piso.tudo.contains(barra) and not any(barra.intersects(q) for q in pilares.values())


def test_traspasse_da_borda(dois_pisos):
    """Capa C30: fctd = 1,448; fbd = 2,25 · 1,448 = 3,259 MPa; lb = (8/4) · 434,8/3,259 = 267 mm; todas emendadas juntas, 2,0 · lb = 534 mm, de 5 em 5 cm: 55."""
    assert {b.traspasse for b in dois_pisos[3][0].bordas} == {0.55}


def test_ligacao_de_cada_pilar(dois_pisos):
    """P4: pilar de 50 × 50 no canto, laje só para dentro. As = N/fyd + V/(0,6 · fyd), a maior dos casos; 3 ø 10 = 2,36 cm². Barra: 3 cm do fundo do pilar,
    47 dentro dele e 35 na capa (lb = 334 mm) = 82 cm. Os pilares-parede levam a força de través."""
    _p, _e, lista, (piso, cob) = dois_pisos
    por_nome = {x.nome: x for x in piso.ligacoes}
    p4 = por_nome["P4"]
    casos = [f for d in lista if d.pavimento_id == piso.pavimento_id for k, fs in d.por_pilar if k == p4.pilar_id for f in fs]
    assert p4.necessaria == pytest.approx(max(abs(y) / (FYD / 10) + abs(x) / (0.6 * FYD / 10) for x, y in casos))
    assert (p4.eixo, p4.n, p4.phi, p4.passa) == ("v", 3, 10.0, False)
    assert 2 * math.pi / 4 < p4.necessaria <= 3 * math.pi / 4
    assert p4.comprimento == pytest.approx(0.82) and p4.ancoragem == 0.35
    p1 = por_nome["P1"]
    assert p1.eixo == "u" and p1.v_kn > 5 * p1.n_kn and p1.b[0] > p1.a[0]
    # o topo do pilar está no nível da cobertura: não há concreto em volta da bainha
    assert all("termina neste piso" in x.motivo for x in cob.ligacoes) and any("termina neste piso" in a for a in cob.avisos)


def test_pilar_no_meio_do_piso_passa_a_barra_dos_dois_lados(dois_pisos):
    """Com laje nas duas faces, V divide por duas e a barra atravessa: 35 + 50 + 35 = 120 cm. A primeira laje fica com um pilar no meio."""
    projeto, e, lista, _a = dois_pisos
    e = copy.deepcopy(e)
    p2 = next(p for p in e.pilares if p.nome == "P2")
    p2.x, p2.y = (XS[0] + XS[1]) / 2, 4.5
    x = next(x for x in da.do_edificio(projeto, e, lista)[0].ligacoes if x.nome == "P2")
    assert x.passa and x.comprimento == pytest.approx(1.20)


def test_tela_so_onde_a_junta_passa(dois_pisos):
    """A faixa é a do vento que passa da dispensa, com 30 cm de cada lado: a 90° ela vai de x = 0 a 3,93 + 0,30, com 0,51 cm²/m, tela Q61 (0,61)."""
    _p, _e, lista, (piso, cob) = dois_pisos
    d = next(x for x in lista if x.graus == 90 and x.pavimento_id == piso.pavimento_id)
    ate = -d.onde_tela[1][0]
    assert piso.tela == "Q61" and piso.tela_nec == pytest.approx(d.tela) and 0.0 < d.tela <= 0.61
    meio = LineString([(-1.0, 4.5), (12.0, 4.5)])
    assert sum(meio.intersection(q).length for q in piso.onde) == pytest.approx(ate + da.TELA_ALEM - min(q.bounds[0] for q in piso.onde), abs=0.02)
    assert cob.tela == "" and cob.onde == ()


def test_bainhas_da_ligacao_na_forma_do_pilar(dois_pisos):
    """As barras da ligação e as bainhas da fôrma são as mesmas: no meio da capa, 2,5 cm abaixo do piso de 4,50 m."""
    projeto, e, lista, (piso, _c) = dois_pisos
    bainhas = ligacoes_do_pilar.bainhas_dos_pilares(projeto, e, {}, lista)
    for x in piso.ligacoes:
        delas = bainhas[x.pilar_id]
        assert [b.posicao for b in delas] == pytest.approx(list(x.posicoes)) and {b.cota for b in delas} == {4.475} and {b.diametro for b in delas} == {0.038}
    assert ligacoes_do_pilar.bainhas_dos_pilares(projeto, e, {}) == {}


# --- a prancha -------------------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def pranchas(dois_pisos):
    projeto, e, lista, _a = dois_pisos
    docs, avisos = detalhar.gerar(projeto, e, ("diafragma",), diafragmas=lista)
    return docs, avisos


def test_uma_planta_por_pavimento_com_os_ferros(dois_pisos, pranchas):
    docs, avisos = pranchas
    piso = dois_pisos[3][0]
    assert [d.nome for d in docs] == ["Piso 1 - Armadura do diafragma", "Cobertura - Armadura do diafragma"]
    assert any("Cobertura" in a and "termina neste piso" in a for a in avisos)
    assert [dd.validar(d) for d in docs] == [[], []]
    ferros = [o.ferro for o in docs[0].objetos if o.ferro is not None]
    esperado = sum(b.n * sum(b.pecas) for b in piso.bordas) + sum(x.n * x.comprimento for x in piso.ligacoes)
    assert sum(f.quantidade * math.dist(*f.pontos) for f in ferros) == pytest.approx(esperado, abs=0.01)
    assert {(f.marca, f.bitola, round(math.dist(*f.pontos), 3)) for f in ferros} == {(1, 8.0, 12.0), (2, 8.0, 6.6), (3, 8.0, 9.54), (4, 10.0, 0.82)}
    # as pontas da fila chegam às pontas do lado, com o traspasse pedido no meio
    for b in piso.bordas:
        ate = [s + c for s, c in zip(b.inicios(), b.pecas)]
        assert ate[-1] == pytest.approx(b.comprimento) and all(x - y >= b.traspasse - 1e-6 for x, y in zip(ate, b.inicios()[1:]))
    titulos = [o.anotacao.altura_texto for o in docs[0].objetos if o.anotacao is not None and (o.anotacao.texto or "").startswith(("BORDA", "LIGAÇÃO"))]
    assert len(titulos) == 5 and set(titulos) == {4.0}


def test_textos_da_prancha_nao_se_encostam(pranchas):
    for doc in pranchas[0]:
        mm = doc.escala / 1000.0
        caixas = [(o.anotacao.texto, box(*td._caixa(o.anotacao, mm))) for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
        assert [(a, b) for i, (a, p) in enumerate(caixas) for b, q in caixas[i + 1:] if p.intersection(q).area > 1e-6] == []


def test_ida_e_volta_do_documento(pranchas):
    doc = pranchas[0][0]
    de_volta = dd.de_dict(dd.para_dict(doc))
    assert de_volta.aplicacao["tipo"] == dgd.APLICACAO and len(de_volta.objetos) == len(doc.objetos)


def test_sem_paineis_ou_sem_vento_nao_ha_planta():
    projeto, e, pav = galpao(vento=False)
    assert detalhar.gerar(projeto, e, ("diafragma",))[0] == []
    pav.lajes = []
    assert detalhar.gerar(projeto, e, ("diafragma",)) == ([], [])


def test_so_o_pavimento_pedido(dois_pisos):
    projeto, e, lista, _a = dois_pisos
    so = detalhar.gerar(projeto, e, ("diafragma",), diafragmas=lista, pavimentos={e.pavimentos[2].id})[0]
    assert [d.pavimento_id for d in so] == [e.pavimentos[2].id]
    assert "diafragma" in execucao_global.DETALHES_DO_GRUPO["lajes"]


def test_global_gera_a_planta():
    """O passo de detalhamento do global usa os diafragmas que ele mesmo calculou."""
    projeto, e = montar()
    r = execucao_global.executar(projeto, e, ("grelhas", "portico", "lajes"), detalhar=True)
    assert "diafragma" in r.tipos_detalhados and len(r.diafragmas) == 4
    assert [d.nome for d in r.detalhes if d.aplicacao["tipo"] == dgd.APLICACAO] == ["Piso 1 - Armadura do diafragma", "Cobertura - Armadura do diafragma"]
