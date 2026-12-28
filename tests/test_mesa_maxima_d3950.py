"""D-3950: viga de mesa colaborante «Máxima» com o critério do TQS (`portico_mesa_meia_distancia` = 0, o padrão).

Sem o limite pela laje (0,5·b2 e b4) a aba ficava infinita e a seção T saía com inércia NaN: o pórtico não era gerado
(«Out of range float values»). No TQS a largura máxima só corta a mesa calculada: sem ela, b1 = 0,1·a (NBR 6118:2023, 14.6.2.2).
Contas à mão: viga 15 × 50, maciça de 10 cm; a = ℓ (vão isolado)."""
import pytest

from estructo.analitico import grelha, portico
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from estructo.modelo.elementos import FormaNervura

from test_portico_espacial import _com_laje, _secao
from test_vi5b_mesa_macica import _edificio


def _dimensoes(proj, ed, v):
    s = portico.gerar(proj, ed)
    assert s.erros == []
    (b,) = s.barras_de(v.id)
    return s, _secao(s, b)


def test_maxima_ao_lado_de_macica_com_o_padrao():
    """ℓ = 5 − 2·0,20 + 2·mín(0,20; 0,15) = 4,90 entre eixos efetivos (14.6.2.4) → aba 0,49; A = 0,075 + 0,049 = 0,124;
    zc = (0,075·0,25 + 0,049·0,05)/0,124."""
    proj, ed, _p1, _p2, v = _com_laje()
    v.mesa = "Máxima"
    proj.criterios = [c for c in proj.criterios if c.chave != "portico_mesa_vao_eixo_efetivo"]     # o padrão, não o de `_projeto`
    s, sec = _dimensoes(proj, ed, v)
    zc = (0.075 * 0.25 + 0.049 * 0.05) / 0.124
    iy = 0.15 * 0.5 ** 3 / 12 + 0.075 * (0.25 - zc) ** 2 + 0.49 * 0.1 ** 3 / 12 + 0.049 * (zc - 0.05) ** 2
    d = dict(sec.dimensoes)
    assert sorted((d["b_esq"], d["b_dir"])) == pytest.approx([0.0, 0.49])
    assert (sec.area, sec.iy) == pytest.approx((0.124, iy), rel=1e-9)
    assert [x.elemento_id for x in s.diagnosticos if x.codigo == "K2-MESA-MAXIMA"] == [v.id]
    g = grelha.gerar(proj, ed, ed.pavimentos[1].id)
    assert g.erros == []
    (na_grelha,) = {x.dimensoes for x in g.secoes if x.forma == "T"}
    assert max(dict(na_grelha).get(n, 0.0) for n in ("b_esq", "b_dir")) == pytest.approx(0.49)


def test_maxima_com_o_limite_da_laje_nao_muda():
    """Critério da NBR (1): a aba da «Máxima» segue até o bordo livre, b4 = 3 − 0,075 = 2,925, sem o aviso."""
    proj, ed, _p1, _p2, v = _com_laje()
    v.mesa = "Máxima"
    proj.criterios.append(Criterio("portico_mesa_meia_distancia", 1.0, "edifício", ed.id))
    s, sec = _dimensoes(proj, ed, v)
    d = dict(sec.dimensoes)
    assert sorted((d["b_esq"], d["b_dir"])) == pytest.approx([0.0, 2.925])
    assert not [x for x in s.diagnosticos if x.codigo == "K2-MESA-MAXIMA"]


@pytest.mark.parametrize("largura_maxima, aba", [(30.0, 0.15), (300.0, 0.49)])
def test_maxima_com_a_largura_maxima_do_trecho(largura_maxima, aba):
    """«INE 30»: aba 0,30 − 0,15 = 0,15. «INE 300», acima da calculada: segue 0,49."""
    proj, ed, _p1, _p2, v = _com_laje()
    v.mesa = "Máxima"
    v.secoes_trecho = [{"trecho": 0, "b": v.b, "h": v.h, "inercia": {"mesa": True, "mesa_max": largura_maxima, "mesa_fixa": 0.0, "torcao_propria": False,
                        "divisor_torcao": 0.0, "divisor_flexao": 0.0, "cpt": False}}]
    proj.criterios = [c for c in proj.criterios if c.chave != "portico_mesa_vao_eixo_efetivo"]
    _s, sec = _dimensoes(proj, ed, v)
    d = dict(sec.dimensoes)
    assert sorted((d["b_esq"], d["b_dir"])) == pytest.approx([0.0, aba])


@pytest.mark.parametrize("modelo", ["IV", "VI"])
def test_maxima_entre_macica_e_nervurada(modelo):
    """V6 entre a maciça e a nervurada bidirecional de vazio médio 0,46: na rigidez, uma aba só por vão (D-2327), 0,5·0,46 = 0,23
    (D-1965); na flexão, 0,1·a = 0,1·8,0 = 0,80 (D-2363), que era infinita."""
    proj, ed = _edificio(modelo)
    laje = next(x for x in ed.pavimentos[1].lajes if x.nome == "L2")
    laje.tipo, laje.espessura = "Nervurada", 0.22
    laje.nervura = el.NervuraLaje(FormaNervura("F62", "Teste", "bidirecional", 0.15, 0.62, 0.48, 0.44, 0.62, 0.48, 0.44), 0.07, 0.0, 0.0)
    v6 = next(v for v in ed.pavimentos[1].vigas if v.nome == "V6")
    v6.mesa = "Máxima"
    s = portico.gerar(proj, ed)
    for b in s.barras_de(v6.id):
        d = dict(_secao(s, b).dimensoes)
        assert [d[n] for n in ("b_esq", "b_dir", "b_esq_flexao", "b_dir_flexao")] == pytest.approx([0.23, 0.23, 0.80, 0.80])


@pytest.mark.parametrize("mesa", ["Padrão da norma", "Máxima"])
def test_maxima_no_vao_curto_ao_lado_da_nervurada(mesa):
    """D-3910: com o meio vazio de 1,00 (vazio médio 2,00) acima de 0,1·a = 0,80, a rigidez leva o meio vazio e a flexão 0,80, iguais nas duas mesas."""
    proj, ed = _edificio("IV")
    piso = ed.pavimentos[1]
    piso.lajes = [x for x in piso.lajes if x.nome == "L2"]
    (laje,) = piso.lajes
    laje.tipo, laje.espessura = "Nervurada", 0.22
    laje.nervura = el.NervuraLaje(FormaNervura("F220", "Teste", "bidirecional", 0.15, 2.20, 2.00, 2.00, 2.20, 2.00, 2.00), 0.07, 0.0, 0.0)
    v6 = next(v for v in piso.vigas if v.nome == "V6")
    v6.mesa = mesa
    s = portico.gerar(proj, ed)
    for b in s.barras_de(v6.id):
        d = dict(_secao(s, b).dimensoes)
        assert (max(d["b_esq"], d["b_dir"]), max(d["b_esq_flexao"], d["b_dir_flexao"])) == pytest.approx((1.0, 0.80))
