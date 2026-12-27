"""D-3151 (VI.11f4k): mesa inferior da viga invertida, com a laje maciça encostada no fundo dela.

Oráculos: a relação Iy / (b·h³/12) e as larguras lidas no FOR0001.POR do TQS (V110 e V206 da OBRA-13), e contas à mão com
b = 0,1·a: viga 15 × 50 com o topo 40 cm acima da laje de 10 cm, de um lado só, entre pilares em 0 e 12,00 m.
"""
import pytest

from estructo.analitico import portico
from estructo.geometria import secoes as sec
from estructo.modelo import Criterio, Pavimento
from estructo.modelo import elementos as el

from test_portico_espacial import _pilar, _projeto, _secao


@pytest.mark.parametrize("b, h, sup, inf, relacao", [
    (0.19, 0.30, (0.0, 0.0), (0.38, 0.15), 1.625),               # V110, balanço: bf inferior 0,57
    (0.14, 0.75, (0.8517, 0.10), (0.8517, 0.15), 5.155),         # V206, balanço: bf 0,9917 em cima e embaixo
])
def test_inercia_do_tqs(b, h, sup, inf, relacao):
    p = sec.viga_com_mesas(b, h, sup[0], sup[1], 0.0, 0.0, 0.0, inf[0], inf[1])
    assert p.iy / (b * h ** 3 / 12) == pytest.approx(relacao, abs=2e-3)
    assert p.area == pytest.approx(b * h + sup[0] * sup[1] + inf[0] * inf[1])


def test_so_mesa_de_baixo_e_a_de_cima_virada():
    cima, baixo = sec.viga_com_mesas(0.2, 0.5, 0.3, 0.1, 0.4, 0.1), sec.viga_com_mesas(0.2, 0.5, 0, 0, 0, 0, 0.3, 0.4, 0.1)
    assert (baixo.area, baixo.iy, baixo.iz, baixo.j) == pytest.approx((cima.area, cima.iy, cima.iz, cima.j))
    assert baixo.zc == pytest.approx(0.5 - cima.zc)


def _modelo(ponta=12.0, dfs=-0.40, criterio=None, transversal=0.0, compat=None, trelicada=False):
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (12.0, 0.0), (0.0, 2.0), (12.0, 2.0)), start=1):
        _pilar(ed, f"P{i}", x, y, 0.20, 0.20, fund, fund)
    if compat is not None:
        _pilar(ed, "PC", compat, 0.0, 0.20, 0.20, fund, fund)
        ed.pilares[-1].trabalho = el.TRABALHO_PILAR[2]
    va = el.Viga("V1", b=0.15, h=0.50, pontos=[(0.0, 0.0), (ponta, 0.0)], dfs=dfs)
    cob.vigas += [va, el.Viga("V2", b=0.15, h=0.50, pontos=[(0.0, 2.0), (12.0, 2.0)])]
    if transversal:
        cob.vigas.append(el.Viga("V3", b=transversal, h=0.50, pontos=[(ponta, 0.0), (ponta, 2.0)]))
    cob.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (ponta, 0.0), (ponta, 2.0), (0.0, 2.0)], espessura=0.10))
    if trelicada:
        cob.lajes.append(el.Laje("L2", tipo="Treliçada", contorno=[(0.0, 0.0), (ponta, 0.0), (ponta, -2.0), (0.0, -2.0)], espessura=0.16))
    if criterio is not None:
        proj.criterios.append(Criterio("portico_mesa_inferior", criterio, "edifício", ed.id))
    return proj, ed, cob, va


def _barras(*args, **kwargs):
    """[(meio, {dimensões})] das barras da V1, que vai de 0 a `ponta`."""
    proj, ed, _cob, va = _modelo(*args, **kwargs)
    s = portico.gerar(proj, ed)
    assert s.erros == []
    barras = [b for b in s.barras_de(va.id) if b.origem[0].intervalo]
    return sorted((sum(b.origem[0].intervalo) / 2, dict(_secao(s, b).dimensoes)) for b in barras)


def _inferior(d):
    return d.get("b_esq_inf", 0.0) + d.get("b_dir_inf", 0.0)


def test_no_vao_biapoiado_nao_ha_momento_negativo_nem_mesa():
    assert [_inferior(d) for _m, d in _barras()] == [0.0]


@pytest.mark.parametrize("ponta, transversal, balanco", [
    (13.0, 0.0, 0.1 * 2 * 1.00),                                 # ponta livre: 2·ℓ
    (13.0, 0.20, 0.1 * 2 * 1.10),                                # até a face de fora da viga da ponta, de 20 cm
])
def test_vao_com_um_apoio_continuo_e_balanco(ponta, transversal, balanco):
    vao, ponta_ = _barras(ponta, transversal=transversal)
    assert _inferior(vao[1]) == pytest.approx(0.1 * 0.25 * 12.0, rel=0.02)
    assert _inferior(ponta_[1]) == pytest.approx(balanco, abs=1e-6)
    assert vao[1]["hf_inf"] == 0.10 and vao[1]["b_esq"] == vao[1]["b_dir"] == 0.0


@pytest.mark.parametrize("dados", [{"dfs": 0.0}, {"dfs": -0.20}, {"criterio": 0.0}, {"trelicada": True}])
def test_sem_mesa_inferior(dados):
    """Laje rente ao topo, no meio da altura, critério desligado ou treliçada encostada do outro lado."""
    assert [_inferior(d) for _m, d in _barras(13.0, **dados)] == [0.0, 0.0]


def test_pilar_de_compatibilizacao_que_morre_nela_nao_parte_o_vao():
    """V207 da OBRA-13: com o pilar no meio, a mesa das duas barras do vão é a do vão inteiro."""
    *vao, _balanco = _barras(13.0, compat=6.0)
    assert [_inferior(d) for _m, d in vao] == pytest.approx([0.30, 0.30], rel=0.02)


def test_a_secao_chega_a_grelha_e_o_eixo_da_barra_desce():
    """Vão com aba de 0,30 × 0,10: A = 0,075 + 0,030; centroide a (0,075·0,25 + 0,030·0,45)/0,105 = 0,3071 m do topo."""
    from estructo.analitico import grelha
    proj, ed, cob, va = _modelo(13.0)
    s = grelha.gerar(proj, ed, cob.id, 1)
    secoes = {x.id: x for x in s.secoes}
    abas = {round(_inferior(dict(secoes[b.secao_id].dimensoes)), 2) for b in s.barras if b.tipo == "grelha_viga" and b.origem[0].elemento_id == va.id}
    assert abas == {0.30, 0.20}
    assert sec.viga_com_mesas(0.15, 0.50, 0, 0, 0, 0, 0.30, 0.0, 0.10).zc == pytest.approx(0.3071, abs=1e-4)


def test_flecha_usa_a_inercia_bruta_com_a_mesa_de_baixo_na_fissuracao():
    """Mesma viga, à mão (Steiner): I = 0,15·0,5³/12 + 0,075·(0,3071 − 0,25)² + 0,30·0,1³/12 + 0,030·(0,45 − 0,3071)² = 2,4446e-3 m⁴;
    W de baixo = I/(0,50 − 0,3071), W de cima = I/0,3071. Com mesa embaixo, α = 1,2 (17.3.1)."""
    from estructo.analitico import els_grelha as eg
    from estructo.analitico import grelha
    proj, ed, cob, _va = _modelo(13.0)
    s = grelha.gerar(proj, ed, cob.id, 1)
    x = next(x for x in s.secoes if round(_inferior(dict(x.dimensoes)), 2) == 0.30)
    q, escala = eg._secao_fx(x)
    assert escala == 1.0 and q.alfa == 1.2
    assert q.inercia == pytest.approx(2.4446e5, rel=2e-3) and q.area == pytest.approx(1050.0, rel=2e-3)
    assert (q.w_inf, q.w_sup) == pytest.approx((2.4446e5 / 19.29, 2.4446e5 / 30.71), rel=2e-3)


def test_vao_entre_dois_balancos_tem_dois_apoios_continuos():
    """D-3153: 0,20·ℓ, medido na V901 da OBRA-3 (vãos 2 a 6, BCi − bw = 7, 8, 5, 9 e 6 cm para ℓ = 3,67, 3,91, 2,36, 4,46 e 2,88 m);
    substitui a hipótese de 0,40·ℓ da D-3151, que não tinha caso medido."""
    proj, ed, cob, va = _modelo(13.0)
    va.pontos = [(-1.0, 0.0), (13.0, 0.0)]
    cob.lajes[0].contorno = [(-1.0, 0.0), (13.0, 0.0), (13.0, 2.0), (-1.0, 2.0)]
    s = portico.gerar(proj, ed)
    b = max((b for b in s.barras_de(va.id) if b.origem[0].intervalo), key=lambda b: b.origem[0].intervalo[1] - b.origem[0].intervalo[0])
    assert _inferior(dict(_secao(s, b).dimensoes)) == pytest.approx(0.1 * 0.20 * 12.0, rel=0.02)


@pytest.mark.parametrize("trabalho", [0, 2])
def test_no_nivel_auxiliar_o_pilar_de_compatibilizacao_que_so_passa_e_apoio(trabalho):
    """Viga rente com o pilar no meio: cada vão de 6 m tem um lado contínuo, também com o pilar de compatibilização, que ali não morre."""
    from estructo.modelo import NivelAuxiliar
    proj, ed, cob, va = _modelo(12.0, dfs=0.0, compat=6.0)
    ed.pilares[-1].trabalho = el.TRABALHO_PILAR[trabalho]
    cob.niveis_auxiliares = [NivelAuxiliar(1, 1.0)]
    for x in cob.vigas + cob.lajes:
        x.nivel_auxiliar = 1
    s = portico.gerar(proj, ed)
    abas = [max(d["b_esq"], d["b_dir"]) for b in s.barras_de(va.id) if b.origem[0].intervalo for d in (dict(_secao(s, b).dimensoes),)]
    assert max(abas) == pytest.approx(0.1 * 0.75 * 6.0, rel=0.03)
