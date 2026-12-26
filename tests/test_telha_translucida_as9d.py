"""AS.9d: telha translúcida em faixas (D-3905): onde ficam, peso, lista, 3D, prancha e o que ela tira da conta das terças.

Oráculos à mão no galpão de 12 × 15 m de `test_macros_metalicas_met20e`: 15,20 m de cobertura com telhas de 0,98 m dão 16 colunas por água, a última de 0,50 m."""
import copy

import pytest

from estructo.aco import telha_no_giro as tg
from estructo.aco import verificacao_edificio as ve
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.geometria import solidos_fechamento as sf
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.modelo import produtos_fechamento as pr
from tests.test_macros_metalicas_met20d import _das, _por
from tests.test_macros_metalicas_met20e import _de_aco_cheio
from tests.test_telha_nas_tercas_met9h import _criterio

COM = {"translucida": cj.COM_TRANSLUCIDA}


def _telhado(**v):
    p, e, _b, t = _de_aco_cheio()
    return p, e, t, _por(e, cj.COBRIR, base=list(t.barras.values())[:1], **v)


def _colunas(p, face=0):
    t0 = p.faces[face].regiao.bounds[0]
    return sorted({round((c.t0 - t0) / p.produto.util) for c in p.chapas if c.face == face and c.translucida})


@pytest.mark.parametrize("colunas, cada, esperadas", [
    (16, 7, {4, 11}),                         # 16/7 = 2,3: duas, com 7 de distância; das 15 de folga sobram 8, 4 de cada lado
    (16, 5, {2, 7, 12}), (16, 2, {1, 3, 5, 7, 9, 11, 13}), (3, 2, {1}), (3, 7, {1}), (2, 2, set())])
def test_uma_a_cada_tantas_e_nunca_nas_pontas(colunas, cada, esperadas):
    v = {**cj.padroes(cj.COBRIR), **COM, "translucida_cada": cada}
    assert fc.colunas_de_luz(v, colunas) == esperadas
    assert not esperadas & {0, colunas - 1}


def test_faixas_no_telhado_peso_e_lista():
    _p, e, _t, c = _telhado(**COM)
    p = fc.paginar(e, c)
    assert [_colunas(p, k) for k in range(len(p.faces))] == [[4, 11]] * 2
    s = 6.0 * 1.01 ** 0.5
    luz = [x for x in p.chapas if x.translucida]
    assert len(luz) == 4 and all(x.largura == pytest.approx(0.98) and x.comprimento == pytest.approx(luz[0].comprimento) and x.comprimento > s for x in luz)
    assert p.faixa_de_luz == pytest.approx(2 * 0.98 / 15.20, abs=1e-6) and not p.avisos
    # 1,2 mm × 1.500 kg/m³ × 1,200/0,980 = 2,20 kg/m²; a de aço, 0,5 mm × 7.850 × 1,200/0,980 = 4,81
    assert p.prfv.peso == pytest.approx(2.20, abs=0.005)
    area = sum(x.area for x in luz)
    c2 = copy.deepcopy(c)
    c2.parametros["translucida"] = cj.SEM_TRANSLUCIDA
    sem = fc.paginar(e, c2)
    assert sem.prfv is None and sem.massa - p.massa == pytest.approx(area * (4.81 - 2.20), rel=2e-3)
    assert sem.peso == p.peso                                                                  # nas terças fica o peso da de aço
    itens = [i for i in fc.lista(e)[0] if i.corte not in (fc.ARREMATE, fc.CONECTOR)]
    dela = [i for i in itens if i.produto.startswith(fc.TRANSLUCIDA)]
    assert len(dela) == 1 and dela[0].quantidade == 4 and dela[0].massa == pytest.approx(area * 2.20, rel=2e-3) and dela[0] is itens[-1]
    assert "Translúcida em 13 %" in fc.descrever(e, c)
    cores = {(x.produto.startswith(fc.TRANSLUCIDA), x.cor) for x in sf.de_fechamentos(e)[c.id] if not x.arremate}
    assert cores == {(True, pr.LEITOSA), (False, pr.ACO_CLARO)}


def test_so_na_telha_de_aco_de_uma_chapa():
    _p, e, _t, c = _telhado(**COM, linha="Telha termoacústica", produto="Isotelha trapezoidal 1000", espessura="PIR 30 mm")
    p = fc.paginar(e, c)
    assert p.prfv is None and not any(x.translucida for x in p.chapas)


def test_avisos_de_area_e_de_recobrimento():
    _p, e, _t, c = _telhado(**COM, translucida_cada=2, comprimento=4.0)
    avisos = fc.paginar(e, c).avisos
    assert any("ocupa 45 %" in a for a in avisos)                                               # 7 de 15,2/0,98 = 15,5 colunas
    assert any("Recobrimento de 15 cm" in a and "pede 20 cm" in a for a in avisos)              # 10 % é menos de 10°
    _p, e, _t, c = _telhado(**COM, comprimento=4.0, recobrimento=0.20)
    assert not fc.paginar(e, c).avisos


def test_nao_segura_a_terca():
    v = {"linha": "Telha de aço", "produto": "Trapezoidal 40/980", "espessura": "0,65 mm"}
    assert tg.da_macro(v)[0] is not None
    telha, porque = tg.da_macro({**v, **COM})
    assert telha is None and "translúcida" in porque
    for luz in (False, True):
        p, e, t, _c = _telhado(**(COM if luz else {}))
        _criterio(p, "metalicas_telha_nas_tercas", ve.TELHA_COM_ANEXO_F)
        ids = {b.id for b in _das(e, t).values()}
        pecas = [x for x in ve.Verificador(p, e, pdm.portico_resolvido(p, e)).pecas if x.elemento.id in ids]
        assert pecas and {x.telha for x in pecas} == ({ve.SEM_TELHA} if luz else {ve.TELHA_COM_ANEXO_F})
        assert all(any("translúcida" in n for n in x.notas) == luz for x in pecas)


def test_o_vao_corta_a_faixa_e_a_marca_muda():
    from tests.test_aberturas_cobertura_as9d import VAO
    _p, e, _t, c = _telhado(**COM)
    antes = len(fc.grupos(fc.paginar(e, c)))
    # a coluna 4 vai de 3,82 a 4,80 em y e a 11 de 10,68 a 11,66: o vão de 11,00 a 13,00 corta a segunda
    _por(e, cj.ABRIR, [(x, y + 4.5, z) for x, y, z in VAO], normal=(0.0, 0.0, 1.0))
    p = fc.paginar(e, next(x for x in e.conjuntos_metalicos if x.id == c.id))
    assert len(fc.grupos(p)) > antes and sum(x.area for x in p.chapas) == pytest.approx(p.area)


def test_na_prancha_quadro_proprio_hachura_e_nota():
    from tests.test_prancha_telhamento_as9b import _docs, _textos
    p, e, _t, _c = _telhado(**COM)
    doc = _docs(p, e)["Planta de telhamento - TL1"]
    textos = _textos(doc)
    assert "TELHAS TRANSLÚCIDAS (HACHURADAS) - PRFV 1,2 mm" in textos and "TOTAL 28 CHAPAS, 780,8 kg" in textos     # (26 · 0,98 + 2 · 0,50) · 6,130 m · 4,81
    assert "13 % da área" in textos and any("não pisar nela" in x for x in textos)
    hs = [o.anotacao.pontos for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Hachura" and o.anotacao.padrao_hachura == "Diagonal"]
    area = sum(abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(h, [*h[1:], h[0]]))) / 2 for h in hs)
    assert 0.90 < area / (4 * 0.98 * 6.10) < 1.0                                                # em planta, menos a volta dos textos
