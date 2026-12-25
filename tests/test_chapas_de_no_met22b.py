"""MET.22b: as chapas de nó típicas dos contraventamentos e o corte das barras das tesouras na fabricação."""
import copy
import math

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aco import nos_tipicos as nt
from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_nos as mn
from estructo.modelo import Criterio
from estructo.modelo import conjuntos_metalicos as cj
from tests.test_macros_metalicas_met20d import _completo, _galpao, _tesoura


def _com(p, e, chave, valor):
    chave = "metalicas_detalhe_" + chave
    return [c for c in p.criterios if c.chave != chave] + [Criterio(chave, valor, "edifício", e.id)]


@pytest.fixture(scope="module")
def obra():
    p, e, *_ = _completo()
    return p, e, fb.fabricacao(e, p.criterios)


def _marca(f, nome):
    return next(m for m in f.marcas if m.marca == nome)


def _vertices(c) -> np.ndarray:
    """mm, no edifício, os cantos da barra cortada."""
    from estructo.aco.conjuntos_soldados import faces_do_perfil
    return np.array([c.ponto(*q) for fa in faces_do_perfil(c) for q in fa], float)


# --- a tesoura -------------------------------------------------------------------------------------------------------
def test_barras_da_alma_cortadas_na_face_dos_banzos(obra):
    """Tesoura de 12 m, 0,50 m no apoio e 10 % de inclinação, painéis de 1,50 m, banzos U 150 (75 mm do eixo até a face). À mão:
    o eixo do montante tem h - 75 - 75/cos α; a ponta mais comprida, mais meia largura · tg α (50,8 da cantoneira, 152 do W 150 × 22,5)."""
    _p, _e, f = obra
    x = _marca(f, "TS1").peca
    corte = {k: round(c.comprimento, 1) for k, c in x.perfis}
    tg = 0.1
    cos = 1 / math.sqrt(1 + tg ** 2)
    for i, (h, larg) in enumerate(((500, 152.0), (650, 50.8), (800, 50.8), (950, 50.8), (1100, 50.8))):
        assert corte[f"M{i + 1}"] == pytest.approx(h - 75 - 75 / cos + larg / 2 * tg, abs=0.5)
    # a diagonal D4, do nó superior (4,5; 0,95) ao inferior (6; 0): em cada ponta desconta 75/sen do ângulo com o banzo e soma 25,4/tg dele
    embaixo = math.atan(950 / 1500)
    em_cima = embaixo + math.atan(tg)
    livre = math.hypot(1500, 950) - 75 / math.sin(embaixo) - 75 / math.sin(em_cima) + 25.4 / math.tan(embaixo) + 25.4 / math.tan(em_cima)
    assert corte["D4"] == pytest.approx(livre, abs=0.5) and livre == pytest.approx(1586, abs=0.5)
    # os banzos não mudam: 6 m de vão com 10 %, e 12 m
    assert corte["BS1"] == pytest.approx(6000 / cos, abs=0.1) and corte["BI1"] == pytest.approx(12000, abs=0.1)


def test_peso_da_tesoura_e_o_das_barras_cortadas(obra):
    _p, _e, f = obra
    x = _marca(f, "TS1").peca
    from estructo.modelo import perfis_metalicos as pf
    barras = sum(pf.perfil(c.perfil).massa * c.comprimento / 1000 for _k, c in x.perfis)
    assert x.peso == pytest.approx(barras + sum(c.chapa.peso for c in x.chapas))
    assert len(x.chapas) == 4                                # as do contraventamento da cobertura


@pytest.mark.parametrize("trelicado", ["Pratt", "Howe", "Warren", "X", "K"])
@pytest.mark.parametrize("onde", [nt.NO_BANZO, nt.EM_TODOS])
def test_barra_cortada_nao_fica_torta_nem_entra_no_banzo(trelicado, onde):
    p, e = _galpao()
    _tesoura(e, contorno=cj.PARALELOS, trelicado=trelicado, altura_apoio=1.0)
    f = fb.fabricacao(e, _com(p, e, "no_trelica", onde))
    modelo = {b.id: b for b in e.barras_metalicas}
    for m in f.marcas:
        if not isinstance(m.peca, fb.Trelica):
            continue
        z0, z1 = (min(b.inicio[2] for _k, b in m.peca.barras), max(b.fim[2] for _k, b in m.peca.barras))
        for _k, c in m.peca.perfis:
            b = modelo[c.elemento_id]
            d = np.array(b.fim, float) - np.array(b.inicio, float)
            assert abs(float(np.array(c.origem[1]) @ d) / np.linalg.norm(d)) == pytest.approx(1.0, abs=1e-6)          # paralela à do modelo
            if not b.funcao.startswith("Banzo") and not c.eixo_a_eixo:
                v = _vertices(c)
                assert v[:, 2].min() > 1000 * z0 + 74.9 and v[:, 2].max() < 1000 * z1 - 74.9


# --- os contraventamentos --------------------------------------------------------------------------------------------
def test_contraventamento_vertical_cabe_entre_os_pilares(obra):
    """O X entre os pilares, a 5 m um do outro e com 6 m de altura: √(5² + 6²) = 7,810 m de eixo a eixo."""
    _p, _e, f = obra
    m = _marca(f, "CV2")
    c = m.peca
    assert m.quantidade == 4 and not c.eixo_a_eixo
    assert c.comprimento < math.hypot(5000, 6000) - 2 * 123 / (5000 / math.hypot(5000, 6000))          # as mesas do HP 250, a 123 mm do eixo
    v = _vertices(c)
    assert v[:, 1].min() > 123 + 9.9 and v[:, 1].max() < 5000 - 123 - 9.9                               # 10 mm de folga
    assert v[:, 2].max() < 6000 - 200                                                                   # sob a viga W 200
    assert v[:, 2].min() > 50 + 25                                                                      # em cima do grout e da chapa de base


def test_furos_da_ponta(obra):
    """Dois parafusos de 3/4" (19,05 mm): passo 3·d = 57,2, em múltiplo de 5 mm, 60; borda mínima da NBR 8800:2024, 6.3.11.1, 1,25·d = 24 na aba
    de 63,5 mm, com o furo no meio dela."""
    _p, _e, f = obra
    for nome in ("CV1", "CV2"):
        c = _marca(f, nome).peca
        s = sorted(x.s for x in c.furos)
        assert len(s) == 4 and s[1] - s[0] == pytest.approx(60) and s[3] - s[2] == pytest.approx(60)
        assert s[0] >= 24 and c.comprimento - s[3] == pytest.approx(s[0], abs=0.01)


def test_as_duas_barras_do_x_ficam_uma_de_cada_lado_da_chapa(obra):
    p, e, _f = obra
    cena = md.montar(e, p.criterios).cena
    for eixo in (0.0, 12000.0):
        ns = [n for n in mc.nos(cena) if n.tipo == mc.DE_BARRA and abs(n.ponto[0] - eixo) < 1 and n.apoio.elemento != fb.TRELICA]
        assert len(ns) == 4
        meios = {}
        for n in ns:
            v = n.vigas[0]
            meios.setdefault(id(v), []).append(float(np.mean([c.caixa[0][0] + c.caixa[1][0] for c in v.corpos]) / 2 - eixo))
        assert len(meios) == 2
        a, b = (x[0] for x in meios.values())
        assert a * b < 0                                     # em x, a normal do plano do X


def test_nos_iguais_dos_contraventamentos_tem_o_mesmo_nome(obra):
    """Cobertura: dois vãos, duas águas e quatro nós em cada X, 16 nós. As águas se espelham e os dois vãos se repetem: 4 nomes de 4."""
    p, e, _f = obra
    cena = md.montar(e, p.criterios).cena
    ns = [n for n in mc.nos(cena) if n.tipo == mc.DE_BARRA]
    na_cobertura = mn.tipos([n for n in ns if n.apoio.elemento == fb.TRELICA])
    assert [(t.quantidade, t.espelhados) for t in na_cobertura] == [(4, 2)] * 4
    no_pilar = mn.tipos([n for n in ns if n.apoio.elemento != fb.TRELICA])
    assert [t.quantidade for t in no_pilar] == [4, 4]        # os do pé e os do topo
    assert all(len(n.chapas) == 1 and len(n.parafusos) == 2 for n in ns)


def test_pilar_com_chapa_de_no_continua_com_a_base(obra):
    p, e, f = obra
    cena = md.montar(e, p.criterios).cena
    assert len(f.com_base) == 4 and len(cena.chumbadores) == 8 * 4


# --- o modelo e os critérios -----------------------------------------------------------------------------------------
def test_a_fabricacao_nao_muda_o_modelo(obra):
    p, _e, _f = obra
    e = copy.deepcopy(p.edificios[0])
    antes = copy.deepcopy(e)
    fb.fabricacao(e, p.criterios)
    for campo in ("barras_metalicas", "ligacoes_metalicas", "pilares", "chapas_metalicas", "parafusos_metalicos", "soldas_metalicas"):
        assert getattr(e, campo, None) == getattr(antes, campo, None)


def test_contraventamento_vai_para_o_corte_cnc(obra):
    from estructo.aplicacoes import exportar_cnc as ec
    p, e, f = obra
    xs = {x.marca: x for x in ec.linhas(e, p.criterios, f)}
    assert xs["CV2"].peca.comprimento == pytest.approx(_marca(f, "CV2").peca.comprimento, abs=0.05) and len(xs["CV2"].peca.furos) == 4
    assert xs["CH1"].quantidade == 4 and len(xs["CH1"].peca.furos) == 2
    assert xs["TS1"].peca is None and ec.TRELICA in xs["TS1"].avisos


def test_ponta_sem_lugar_para_a_chapa_sai_no_aviso():
    """No galpão da MET.21b o X de baixo chega raso na chapa de base; e o tubo é soldado na chapa, sem parafuso."""
    from tools.bench.capturar_met21b import galpao
    p, e = galpao()
    f = fb.fabricacao(e, p.criterios)
    assert any(a.startswith("sem a chapa de nó típica") and "B12, B13, B16, B17" in a for a in f.avisos)
    de_cima = [m.peca for m in f.barras if m.peca.funcao == "Contraventamento" and not m.peca.eixo_a_eixo]
    assert sum(m.quantidade for m in f.barras if m.peca in de_cima) == 4 and not any(c.furos for c in de_cima)


def test_parafusos_por_ponta_pelo_criterio():
    p, e, *_ = _completo()
    f = fb.fabricacao(e, _com(p, e, "parafusos_contraventamento", "3"))
    c = _marca(f, "CV2").peca
    assert len(c.furos) == 6


def test_avisos_so_do_que_falta(obra):
    _p, _e, f = obra
    assert any("sem a ligação das pontas: Terça." in a for a in f.avisos)
    assert not any("sem a chapa de nó típica" in a for a in f.avisos)


def test_folha_da_tesoura_traz_o_corte_e_as_chapas(obra):
    p, e, _f = obra
    ds, _avisos = md.documentos(e, p.criterios)
    textos = {str(x) for d in ds for x in _textos(d)}
    assert {"CORTE (mm)", "PONTAS", "CHAPAS DE UMA TS1", "1586", "38° / 32°", "CONTRAVENTAMENTO", "BANZO"} <= textos
    assert "EIXO A EIXO (mm)" not in textos


def _textos(d):
    from dataclasses import fields, is_dataclass
    if isinstance(d, str):
        yield d
    elif isinstance(d, dict):
        for v in d.values():
            yield from _textos(v)
    elif isinstance(d, (list, tuple)):
        for v in d:
            yield from _textos(v)
    elif is_dataclass(d):
        for c in fields(d):
            yield from _textos(getattr(d, c.name))


# --- os símbolos dos furos -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("d, linhas, cheio", [(15.0, 2, None), (18.0, 2, (1, 0)), (21.0, 2, (0, 1)), (24.0, 3, None), (27.0, 0, (1, -1)), (34.0, 2, None)])
def test_furo_com_o_simbolo_do_quadro_do_escritorio(d, linhas, cheio):
    """ø15 só a cruz, ø18 a metade direita, ø21 a de cima, ø24 com a diagonal, ø27 o quarto de baixo à direita sem cruz; o maior, aberto com o diâmetro."""
    from estructo.aplicacoes import metalica_conjuntos as mj
    from estructo.aplicacoes.metalica_folha import _Folha
    f = _Folha(5)
    mj.furo(f, (0.0, 0.0), d)
    tipos = [_tipo(o) for o in f.objetos]
    assert tipos.count("Círculo") == 1 and tipos.count("Linha") == linhas
    q = next((o.anotacao.pontos for o in f.objetos if o.anotacao is not None and o.anotacao.tipo == "Hachura"), None)
    assert (q is None) == (cheio is None)
    if cheio:
        x, y = np.mean(np.array([p[:2] for p in q], float), 0) / (d / 2000)
        assert np.sign(np.round([x, y], 2)).tolist() == list(cheio)
    assert any("ø34" in str(vars(o)) for o in f.objetos) == (d == 34.0)


def _tipo(o):
    return next((x.tipo for x in (o.anotacao, getattr(o, "primitiva", None)) if x is not None), "")


# --- as chapas não se atravessam -------------------------------------------------------------------------------------
def _atravessam(a, b) -> bool:
    """Por amostragem, sem a conta do código: um ponto da chapa `a`, de 4 em 4 mm, dentro da chapa `b`."""
    from shapely import contains_xy
    from shapely.geometry import Polygon
    A, B = Polygon(a.contorno), Polygon(b.contorno)
    x0, y0, x1, y1 = A.bounds
    xy = np.array([(x, y) for x in np.arange(x0, x1, 0.004) for y in np.arange(y0, y1, 0.004)])
    xy = xy[contains_xy(A, xy[:, 0], xy[:, 1])]
    o, u, v = (np.array(q) for q in (a.origem, a.u, a.v))
    q = o + xy[:, :1] * u + xy[:, 1:] * v - np.array(b.origem)
    perto = abs(q @ np.array(b.normal)) < (a.espessura + b.espessura) / 2000 - 0.001 if abs(np.dot(a.normal, b.normal)) > 0.99 else \
        abs(q @ np.array(b.normal)) < b.espessura / 2000 - 0.001
    return bool((perto & contains_xy(B, q @ np.array(b.u), q @ np.array(b.v))).any())


def _em_arco(altura):
    from tests.test_macros_metalicas_met20d import _por, _superiores
    p, e = _galpao()
    t = _tesoura(e, contorno=cj.ARCO, altura_apoio=altura)
    _por(e, cj.COBERTURA, base=_superiores(t))
    return p, e


@pytest.mark.parametrize("caso", ["completo", "arco 0,5", "arco 1,0", "Warren", "K"])
@pytest.mark.parametrize("onde", [nt.NO_BANZO, nt.EM_TODOS])
def test_chapas_de_no_nao_se_atravessam(caso, onde):
    import itertools
    if caso == "completo":
        p, e, *_ = _completo()
    elif caso.startswith("arco"):
        p, e = _em_arco(float(caso[5:].replace(",", ".")))
    else:
        p, e = _galpao()
        _tesoura(e, contorno=cj.PARALELOS, trelicado=caso, altura_apoio=1.0)
    t = nt.completar(e, fb.regras(e, _com(p, e, "no_trelica", onde)), frozenset(), [[b for _k, b in bs] for *_, bs in fb.das_trelicas(e)])
    chapas = [c for c in t.edificio.chapas_metalicas if c.id in t.ids]
    assert chapas or (caso in ("Warren", "K") and onde == nt.NO_BANZO)
    meios = {c.id: np.array([c.ponto(*q) for q in c.contorno]).mean(0) for c in chapas}
    perto = [(a, b) for a, b in itertools.combinations(chapas, 2) if np.linalg.norm(meios[a.id] - meios[b.id]) < 1.0]
    assert [(a.nome, b.nome) for a, b in perto if _atravessam(a, b) or _atravessam(b, a)] == []
    if caso.startswith("arco"):
        assert not t.sem_no                                  # aparadas no plano do nó, nenhuma ponta fica sem chapa
