"""AS.9z3: um comando só de abertura, por retângulo ou poligonal, no que estiver embaixo do vão (pedido do Eng. Rodrigo de 29/12/2026).

Oráculos à mão. Parede lateral de 15 × 6 m, longarinas a 1,20, 2,80 e 4,40 m. Vão em losango com vértices em (1,5; 2,0), (2,5; 1,5), (3,5; 2,0) e (2,5; 2,5):
diagonais de 2,00 e 1,00 m, 1,00 m² de área, lados de √(1² + 0,5²) e retângulo em volta de 2,00 × 1,00 m.
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import vento_paredes as vpa
from estructo.modelo import abertura_unica as au
from estructo.modelo import aberturas_metalicas as ma
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.modelo import vistas_trabalho as vt
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from tests.test_macros_metalicas_met20d import H, _das, _galpao, _por
from tests.test_macros_metalicas_met20e import LATERAL, _com_tercas, _vento, pdm

LOSANGO = [(1.5, 2.0), (2.5, 1.5), (3.5, 2.0), (2.5, 2.5)]


def lateral(x=0.0):
    return vt.por_dois_pontos((x, 0.0, 0.0), (x, 15.0, 0.0))


def abrir(e, vista, vertices, **valores):
    alvo = au.procurar(e, vista, [vista.no_espaco(*q) for q in vertices])
    return _por(e, alvo.tipo, alvo.pontos, u=vista.u, normal=vista.normal, **valores)


def peso(e) -> float:
    return sum(b.carga_permanente * b.comprimento for b in e.barras_metalicas if b.funcao == bm.LONGARINA)


# --- o vão poligonal na parede ---------------------------------------------------------------------------------------------
def test_losango_na_telha_e_no_arremate():
    _p, e = _galpao()
    f = _por(e, cj.FECHAMENTO, **LATERAL, linhas=0)
    t = _por(e, cj.REVESTIR, base=[b.id for b in _das(e, f).values() if b.funcao == bm.LONGARINA], inferior=0.0, superior=0.0, lateral=0.0)
    antes = fc.paginar(e, t)
    abrir(e, lateral(), LOSANGO, folha=cj.SEM_FOLHA)
    depois = fc.paginar(e, t)
    assert antes.faces[0].regiao.area - depois.faces[0].regiao.area == pytest.approx(1.0)
    assert depois.faces[0].arremates["Contorno das aberturas"] == pytest.approx(4 * math.sqrt(1.25))
    (x,) = [x for x in depois.pecas if x.tipo == "Contorno das aberturas"]
    aba = x.desenvolvimento / 2
    assert x.comprimento == pytest.approx(4 * math.sqrt(1.25)) and x.area == pytest.approx(8 * math.sqrt(1.25) * aba)


def test_as_pecas_ficam_em_volta_do_retangulo_e_o_peso_e_o_da_telha_que_ficou():
    _p, e = _galpao()
    _por(e, cj.FECHAMENTO, **LATERAL, linhas=0)
    a = _das(e, abrir(e, lateral(), LOSANGO, folha=cj.SEM_FOLHA))
    assert set(a) == {"V", "P", "O1", "O2"} and (a["V"].inicio[2], a["P"].inicio[2]) == pytest.approx((2.5, 1.5))
    assert sorted((a["V"].inicio[1], a["V"].fim[1])) == pytest.approx([1.5, 3.5])
    # 90 m² de parede sem o 1,00 m² do vão, mais os 2 × 0,15 × 2,00 m² que a verga e o peitoril dividem com as longarinas vizinhas e contam nos dois
    assert peso(e) == pytest.approx(0.06 * (90.0 - 1.0 + 0.6), rel=1e-4)


def test_a_folha_do_vao_poligonal_pesa_pela_area_dela():
    _p, e = _galpao()
    _por(e, cj.FECHAMENTO, **LATERAL, linhas=0)
    abrir(e, lateral(), LOSANGO, peso=0.15)
    assert peso(e) == pytest.approx(0.06 * 89.6 + 0.15 * 1.0, rel=1e-4)


def test_o_vento_da_telha_em_volta_do_poligono_nao_se_perde():
    """Sem folha, o vão retangular tira do vento os 2,00 m² dele; no losango, a telha dos cantos leva o vento ao requadro, e conta o retângulo inteiro."""
    def area(vertices):
        p, e = _galpao()
        _vento(e, cpi_max=0.2, cpi_min=0.2)
        _por(e, cj.FECHAMENTO, **LATERAL, linhas=0)
        abrir(e, lateral(), vertices, folha=cj.SEM_FOLHA)
        assert [v.nome for v in ma.vaos(e.conjuntos_metalicos) if v.dominante] == ["AB1"]
        return sum((a.x1 - a.x0) * (a.z1 - a.z0) for x in vpa.Paredes(e, pdm.portico_resolvido(p, e)[0]).areas for a in x)
    assert area(LOSANGO) == pytest.approx(69.0) and area([(1.5, 1.5), (3.5, 2.5)]) == pytest.approx(67.0)


def test_poligono_que_se_cruza_e_arquivo():
    p, e = _galpao()
    _por(e, cj.FECHAMENTO, **LATERAL, linhas=0)
    with pytest.raises(cj.ConjuntoInvalido, match="se cruza"):
        abrir(e, lateral(), [(1.5, 1.5), (3.5, 2.5), (3.5, 1.5), (1.5, 2.5)])
    abrir(e, lateral(), LOSANGO)
    q = de_dicionario(para_dicionario(p)).edificios[0]
    (vao,) = ma.vaos(q.conjuntos_metalicos)
    assert vao.area == pytest.approx(1.0) and len(vao.contorno) == 4


def test_as_medidas_digitadas_esticam_o_contorno():
    _p, e = _galpao()
    _por(e, cj.FECHAMENTO, **LATERAL, linhas=0)
    abrir(e, lateral(), LOSANGO, largura=3.0, andar=0.5)
    (vao,) = ma.vaos(e.conjuntos_metalicos)
    assert (vao.largura, vao.area) == pytest.approx((3.0, 1.5)) and vao.p[1] == pytest.approx(1.5)          # 2,5 + 0,5 − 3/2


def parafusos(vertices, folha):
    from estructo.aco import fixadores_telha as ft
    from tests.test_calha_na_parede_as9q import _verificador
    p, e = _galpao()
    _vento(e, cpi_max=0.2, cpi_min=0.2)
    f = _por(e, cj.FECHAMENTO, **LATERAL, linhas=0)
    t = _por(e, cj.REVESTIR, base=[b.id for b in _das(e, f).values() if b.funcao == bm.LONGARINA])
    abrir(e, lateral(), vertices, folha=folha)
    (r,) = [x for x in ft.resultados(e, _verificador(p, e)._vento_nas_telhas) if x.macro_id == t.id]
    return {x.barra: x for x in r.apoios}


@pytest.mark.parametrize("folha", [cj.FOLHA_EM_PE, cj.FOLHA_NOS_LADOS, cj.SEM_FOLHA])
def test_parafusos_da_verga_com_a_telha_ate_o_poligono(folha):
    """A pressão é a do vão reto com a mesma folha. A longarina de 2,80 m fica a 0,30 m da verga: 0,15 m de telha; até o vértice do lado, mais 0,50 m em balanço, com
    0,50²/(2 × 0,50) = 0,25 m de alavanca (o apoio a menos de 50 cm conta como a 50 cm)."""
    reto = parafusos([(1.5, 1.5), (3.5, 1.5), (3.5, 2.5), (1.5, 2.5)], folha if folha != cj.SEM_FOLHA else cj.FOLHA_EM_PE)
    losango = parafusos(LOSANGO, folha)
    for b in ("AB1-V", "AB1-P"):
        assert reto[b].reacao == pytest.approx(0.15) and losango[b].reacao == pytest.approx(0.15 + 0.50 + 0.25, abs=1e-3)
        assert losango[b].pressao == pytest.approx(reto[b].pressao, rel=1e-3)


@pytest.mark.parametrize("vertices, falta", [([(1.5, 0.0), (3.5, 0.0), (3.5, 2.0), (1.5, 2.0)], 2.0), ([(2.0, 0.0), (3.0, 0.0), (3.5, 2.0), (1.5, 2.0)], 1.0),
                                             ([(2.5, 0.0), (3.5, 2.0), (1.5, 2.0)], 0.0)])
def test_o_arremate_do_pe_para_no_vao(vertices, falta):
    _p, e = _galpao()
    f = _por(e, cj.FECHAMENTO, **LATERAL, linhas=0)
    t = _por(e, cj.REVESTIR, base=[b.id for b in _das(e, f).values() if b.funcao == bm.LONGARINA], inferior=0.0, lateral=0.0)
    antes = fc.paginar(e, t).faces[0].arremates["Pé da parede"]
    abrir(e, lateral(), vertices, folha=cj.SEM_FOLHA)
    assert antes - fc.paginar(e, t).faces[0].arremates["Pé da parede"] == pytest.approx(falta)


# --- o que está embaixo do vão ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("x", [0.0, -0.35, 0.4])
def test_no_plano_afastado_o_vao_vai_para_a_linha_da_parede(x):
    _p, e = _galpao()
    f = _por(e, cj.FECHAMENTO, **LATERAL, linhas=0)
    v = lateral(x)
    alvo = au.procurar(e, v, [v.no_espaco(1.5, 1.6), v.no_espaco(3.5, 2.6)])
    assert alvo.tipo == cj.ABERTURA and alvo.onde.id == f.id and all(q[0] == pytest.approx(0.0) for q in alvo.pontos)


def test_a_repeticao_mais_perto_e_a_que_se_abre():
    _p, e = _galpao()
    _por(e, cj.FECHAMENTO, **LATERAL, linhas=0, quantidade=2, afastamento=12.0)
    v = lateral(12.1)
    assert all(q[0] == pytest.approx(12.0) for q in au.procurar(e, v, [v.no_espaco(1.5, 1.6), v.no_espaco(3.5, 2.6)]).pontos)


def test_sem_parede_embaixo():
    _p, e = _galpao()
    _por(e, cj.FECHAMENTO, **LATERAL, linhas=0)
    for v, a, b in ((lateral(5.0), (1.5, 1.6), (3.5, 2.6)), (lateral(), (16.0, 1.0), (18.0, 2.0)), (vt.por_dois_pontos((0.0, 0.0, 0.0), (12.0, 0.0, 0.0)), (1.0, 1.0), (2.0, 2.0))):
        assert au.procurar(e, v, [v.no_espaco(*a), v.no_espaco(*b)]) is None


def test_na_planta_laje_cobertura_e_piso():
    _p, e, *_ = _com_tercas()
    planta = next(v for v in vt.prontas(e) if v.nome == "Cobertura")
    pontos = [planta.no_espaco(1.4, 1.5), planta.no_espaco(2.4, 3.0)]
    assert au.da_vista(e, planta) == cj.ABRIR and au.procurar(e, planta, pontos).tipo == cj.ABRIR
    with pytest.raises(cj.ConjuntoInvalido, match="retangular"):
        au.procurar(e, planta, [planta.no_espaco(*q) for q in ((1.4, 1.5), (2.4, 1.5), (2.0, 3.0))])
    _por(e, cj.AREA, [(0.0, 0.0, H), (12.0, 0.0, H), (12.0, 5.0, H), (0.0, 5.0, H)], normal=(0.0, 0.0, 1.0))
    assert au.da_vista(e, planta) == cj.VAZAR and au.procurar(e, planta, pontos).tipo == cj.VAZAR
    fora = [planta.no_espaco(1.4, 6.5), planta.no_espaco(2.4, 8.0)]
    assert au.procurar(e, planta, fora).tipo == cj.ABRIR


def test_a_vista_mostra_o_contorno_dos_vaos():
    _p, e, *_ = _com_tercas()
    _por(e, cj.FECHAMENTO, **LATERAL, linhas=0)
    abrir(e, lateral(), LOSANGO)
    (q,) = au.contornos(e, lateral())
    assert [w[1:] for w in q] == [pytest.approx(w) for w in LOSANGO]
    assert au.contornos(e, lateral(12.0)) == []
    cobertura, fundacao = (next(v for v in vt.prontas(e) if v.nome == n) for n in ("Cobertura", "Fundação"))
    alvo = au.procurar(e, cobertura, [cobertura.no_espaco(1.4, 1.5), cobertura.no_espaco(2.4, 3.0)])
    _por(e, alvo.tipo, alvo.pontos, u=cobertura.u, normal=cobertura.normal)
    (q,) = au.contornos(e, cobertura)
    assert sorted({round(w[0], 3) for w in q}) == [1.4, 2.4] and sorted({round(w[1], 3) for w in q}) == [1.5, 3.0]
    assert au.contornos(e, fundacao) == []


# --- a tela ---------------------------------------------------------------------------------------------------------------
def test_o_comando_na_vista_de_trabalho(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.vista_trabalho import quadro as qd
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.show()
    p, e, *_ = _com_tercas()
    _por(e, cj.FECHAMENTO, **LATERAL, linhas=0)
    janela.definir_projeto(p)
    w = janela.abrir_macro_metalica(cj.ABERTURA)
    qtbot.waitExposed(w)
    w.abrir_vista(next(v for v in w.vistas if v.vertical and abs(v.normal[0]) > 0.9 and abs(v.origem[0]) < 0.01))
    w.usar(cj.ABERTURA)
    assert w.painel.forma_parede.isVisible() and w.quadro.ferramenta == qd.MACRO
    w.painel.forma_parede.setCurrentText(cj.POLIGONAL)
    assert w.quadro.ferramenta == qd.CONTORNO and "do vão" in w.rotulo_instrucao.text()
    for q in LOSANGO:
        w.quadro.marcar((0.0, *q))
    assert w.quadro.fechar_contorno() and w.macro.tipo == cj.ABERTURA and len(w.macro.pontos) == 8
    assert len(w.quadro.vaos) == 1 and len(w.quadro.vaos[0]) == 4
    # na planta, o mesmo botão abre a cobertura; e a parede seguinte volta a ser marcada por retângulo
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Cobertura"))
    w.usar(cj.ABERTURA)
    assert w.painel.tipo == cj.ABRIR
    w.painel.forma_parede.setCurrentText(cj.RETANGULAR)
    w._pontos_marcados(w.quadro.ferramenta, [(1.4, 1.5, H), (2.4, 3.0, H)])
    assert w.macro.tipo == cj.ABRIR
    w.usar(cj.ABERTURA)
    antes = len(e.conjuntos_metalicos)
    w._pontos_marcados(w.quadro.ferramenta, [(100.0, 100.0, H), (102.0, 102.0, H)])
    assert len(e.conjuntos_metalicos) == antes and "não há cobertura" in w.statusBar().currentMessage()
    assert cj.ABRIR not in w.fita._copias and cj.VAZAR not in w.fita._copias


def test_o_piso_metalico_ganha_a_abertura(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    from tests.test_abertura_poligonal_as6e import _piso
    p, e, piso = _piso()
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.show()
    janela.definir_projeto(p)
    w = janela.abrir_macro_metalica(cj.ABERTURA)
    qtbot.waitExposed(w)
    z = piso.pontos[0][2]
    w.abrir_vista(min((v for v in w.vistas if v.grupo == vt.PLANTA), key=lambda v: abs(v.origem[2] - z)))
    w.usar(cj.ABERTURA)
    xs, ys = zip(*(q[:2] for q in piso.pontos[:4]))
    x, y = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    w._pontos_marcados(w.quadro.ferramenta, [(x - 0.2, y - 0.2, z), (x + 0.2, y + 0.2, z)])
    assert w.macro.id == piso.id and len(w.macro.pontos) == len(piso.pontos[:4]) + 4
