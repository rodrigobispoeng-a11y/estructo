"""AS.9z2: fechamento por poligonal fechada, afastado do pilar pela medida digitada (pedido do Eng. Rodrigo de 29/12/2026).

Oráculos à mão, no próprio teste: as áreas do pentágono e do degrau, onde cada longarina encontra a borda inclinada e o peso da telha, que é a carga por
área vezes a área do contorno.
"""
from __future__ import annotations

import math

import pytest

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import contorno_da_parede as cp
from estructo.modelo import encosto_longarinas as el
from estructo.modelo import fechamentos as fc
from estructo.modelo import vistas_trabalho as vt
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from tests.test_macros_metalicas_met20d import H, VAO, _das, _galpao, _por
from tests.test_macros_metalicas_met20e import LATERAL

ALTO = 7.2                                                   # a cumeeira
EMPENA = [(0.0, 0.0), (VAO, 0.0), (VAO, H), (VAO / 2, ALTO), (0.0, H)]
OITAO_V = vt.por_dois_pontos((0.0, 0.0, 0.0), (VAO, 0.0, 0.0))
LATERAL_V = vt.por_dois_pontos((0.0, 0.0, 0.0), (0.0, 15.0, 0.0))


def parede(e, vista, vertices, **valores):
    pontos = cp.com_o_contorno(vista, [vista.no_espaco(*q) for q in vertices])
    return _por(e, cj.FECHAMENTO, pontos, u=vista.u, normal=vista.normal, **valores)


def com_vigas():
    """O galpão com a viga de cobertura em duas águas no oitão, no eixo da empena."""
    p, e = _galpao()
    for a, b in (((0.0, H), (6.0, ALTO)), ((12.0, H), (6.0, ALTO))):
        e.barras_metalicas.append(bm.BarraMetalica(f"B{len(e.barras_metalicas) + 1}", inicio=(a[0], 0.0, a[1]), fim=(b[0], 0.0, b[1]), perfil="W 310 × 38,7",
                                                   funcao="Viga de cobertura"))
    return p, e


def peso(e, c) -> float:
    return sum(b.carga_permanente * b.comprimento for b in _das(e, c).values() if b.funcao == bm.LONGARINA)


# --- o contorno -----------------------------------------------------------------------------------------------------------
def test_geometria_da_empena():
    k = cp.Contorno(EMPENA)
    assert k.poligono.area == pytest.approx(12 * 6 + 12 * 1.2 / 2)                       # 79,2 m²
    assert k.alto(3.0) == pytest.approx(6.6) and k.pe(3.0) == 0.0 and k.bordas == [0.0, 12.0]
    assert k.corte(6.6, 0.0, 12.0) == [(pytest.approx(3.0), pytest.approx(9.0))]         # meia subida: metade do vão
    assert k.area(0.0, 12.0, 6.0, 7.2) == pytest.approx(7.2)
    assert k.area(0.0, 6.0, 0.0, 3.0, [(1.0, 2.0, 0.0, 2.0)]) == pytest.approx(18.0 - 2.0)


def test_degrau_e_dois_picos():
    # 10 m de base: 4 m com 3 m de altura e 6 m com 5 m
    k = cp.Contorno([(0, 0), (10, 0), (10, 5), (4, 5), (4, 3), (0, 3)])
    assert k.bordas == [0, 4, 10] and k.poligono.area == pytest.approx(4 * 3 + 6 * 5)
    # alto em V: na cota do meio sobram dois trechos
    k = cp.Contorno([(0, 0), (8, 0), (8, 4), (4, 2), (0, 4)])
    assert k.corte(3.0, 0, 8) == [(0, pytest.approx(2.0)), (pytest.approx(6.0), 8)]


@pytest.mark.parametrize(("vertices", "motivo"), [
    ([(0, 0), (4, 4), (4, 0), (0, 4)], "se cruza"), ([(0, 0), (0.2, 0), (0.2, 0.2)], "pequeno"),
    ([(0, 0), (6, 0), (6, 6), (0, 6), (0, 4), (3, 4), (3, 2), (0, 2)], "duas vezes")])
def test_contornos_recusados(vertices, motivo):
    with pytest.raises(cj.ConjuntoInvalido, match=motivo):
        cp.Contorno(vertices)


# --- as barras ------------------------------------------------------------------------------------------------------------
def test_empena_com_as_longarinas_ate_a_viga_inclinada():
    _p, e = com_vigas()
    c = parede(e, OITAO_V, EMPENA, espacamento=1.5, primeira=1.2, vao_maximo=6.0, linhas=0)
    b = _das(e, c)
    m, = [x for x in b.values() if x.funcao == bm.MONTANTE]                              # 12 m: um montante no meio, até a cumeeira
    assert m.inicio == pytest.approx((6.0, 0.0, 0.0)) and m.fim == pytest.approx((6.0, 0.0, ALTO))
    # de 1,20 a 7,20 em quatro passos de 1,50; a de 7,20 seria a ponta
    assert sorted({round(x.inicio[2], 3) for k, x in b.items() if k[0] == "L"}) == [1.2, 2.7, 4.2, 5.7]
    assert peso(e, c) == pytest.approx(0.06 * 79.2, rel=1e-4)


def test_longarina_acaba_na_borda_inclinada():
    _p, e = com_vigas()
    c = parede(e, OITAO_V, EMPENA, espacamento=1.35, primeira=1.8, vao_maximo=6.0, linhas=0)     # 1,8 a 7,2 em quatro: 1,8 3,15 4,5 5,85
    assert peso(e, c) == pytest.approx(0.06 * 79.2, rel=1e-4)
    _p, e = com_vigas()
    c = parede(e, OITAO_V, EMPENA, espacamento=1.1, primeira=1.2, vao_maximo=6.0, linhas=0)      # em seis passos de 1,00: a de 6,20 passa do pilar
    b = [x for k, x in _das(e, c).items() if k[0] == "L" and x.inicio[2] == pytest.approx(6.2)]
    # a viga sobe 1,2 em 6 m: 0,20 acima do pilar está a 1,00 m dele
    assert sorted((round(min(x.inicio[0], x.fim[0]), 3), round(max(x.inicio[0], x.fim[0]), 3)) for x in b) == [(1.0, 6.0), (6.0, 11.0)]
    assert peso(e, c) == pytest.approx(0.06 * 79.2, rel=1e-4)


def test_sem_barra_na_borda_inclinada_a_longarina_nao_entra():
    _p, e = _galpao()
    e.barras_metalicas.append(bm.BarraMetalica("B1", inicio=(0.0, 0.0, ALTO), fim=(VAO, 0.0, ALTO), perfil="W 310 × 38,7", funcao="Barra"))
    pontos = cp.com_o_contorno(OITAO_V, [OITAO_V.no_espaco(*q) for q in EMPENA])
    c = cj.ConjuntoMetalico("FE1", cj.FECHAMENTO, pontos, OITAO_V.u, OITAO_V.normal, [], {"espacamento": 1.1, "primeira": 1.2, "linhas": 0})
    feitas = cj.gerar(c, e.barras_metalicas, **cj.entorno(e))
    assert not [k for k, b in feitas.items() if b.funcao == bm.LONGARINA and b.inicio[2] > 6.1] and "sem pilar, montante ou barra na borda" in " ".join(feitas.avisos)


def test_degrau_ganha_montante_na_borda_de_pe():
    # lateral de 15 m, pilares a cada 5: inteira até y = 7,5 e só até 3 m dali em diante
    _p, e = _galpao()
    c = parede(e, LATERAL_V, [(0, 0), (15, 0), (15, 3), (7.5, 3), (7.5, 6), (0, 6)], espacamento=1.8, primeira=1.2, linhas=0)
    b = _das(e, c)
    m, = [x for x in b.values() if x.funcao == bm.MONTANTE]
    assert m.inicio == pytest.approx((0.0, 7.5, 0.0)) and m.fim == pytest.approx((0.0, 7.5, H))
    altas = [x for x in b.values() if x.funcao == bm.LONGARINA and x.inicio[2] > 3.0]
    assert altas and all(max(x.inicio[1], x.fim[1]) <= 7.5 + 1e-6 for x in altas)
    assert peso(e, c) == pytest.approx(0.06 * (7.5 * 6 + 7.5 * 3), rel=1e-4)


def test_parede_que_comeca_acima_do_chao_tem_a_carga_inteira():
    _p, e = _galpao()
    c = parede(e, LATERAL_V, [(0, 2), (5, 2), (5, 0), (15, 0), (15, 6), (0, 6)], linhas=0)
    assert peso(e, c) == pytest.approx(0.06 * (5 * 4 + 10 * 6), rel=1e-4)
    primeiras = {round(min(x.inicio[2] for x in _das(e, c).values() if x.funcao == bm.LONGARINA and min(x.inicio[1], x.fim[1]) == pytest.approx(y)), 2) for y in (0.0,)}
    assert min(primeiras) >= 2.0


def test_o_retangulo_em_poligono_da_o_mesmo_que_o_de_dois_cantos():
    def resultado(poligonal):
        _p, e = _galpao()
        # com um vértice a mais no pé, senão o polígono já vira o retângulo
        c = parede(e, LATERAL_V, [(0, 0), (5, 0), (15, 0), (15, H), (0, H)], linhas=1) if poligonal else _por(e, cj.FECHAMENTO, **LATERAL, linhas=1)
        return sorted((tuple(round(q, 4) for q in (*b.inicio, *b.fim)), round(b.carga_permanente, 5), b.desloc_lateral, b.desloc_altura, b.funcao)
                      for b in _das(e, c).values())
    assert resultado(True) == resultado(False)


def test_janela_no_contorno():
    _p, e = _galpao()
    c = parede(e, LATERAL_V, [(0, 0), (15, 0), (15, 3), (7.5, 3), (7.5, 6), (0, 6)], linhas=0)
    _por(e, cj.ABERTURA, [(0.0, 1.0, 1.5), (0.0, 3.0, 1.5), (0.0, 3.0, 2.5), (0.0, 1.0, 2.5)], u=LATERAL_V.u, normal=LATERAL_V.normal)
    c = next(x for x in e.conjuntos_metalicos if x.id == c.id)
    assert peso(e, c) < 0.06 * 67.5
    with pytest.raises((cj.ConjuntoInvalido, cm.ComandoRecusado), match="passa do contorno"):
        _por(e, cj.ABERTURA, [(0.0, 11.0, 2.5), (0.0, 13.0, 2.5), (0.0, 13.0, 4.0), (0.0, 11.0, 4.0)], u=LATERAL_V.u, normal=LATERAL_V.normal)


# --- a telha e o vento ----------------------------------------------------------------------------------------------------
def test_a_telha_segue_o_contorno():
    _p, e = com_vigas()
    c = parede(e, OITAO_V, EMPENA, linhas=0)
    t = _por(e, cj.REVESTIR, base=[i for i in c.barras.values()], inferior=0.0, superior=0.0, lateral=0.0)
    face, = fc.paginar(e, t).faces
    x0, z0, x1, z1 = face.regiao.bounds
    # o contorno mais o que a telha passa em cada canto, até a face do pilar
    sobra = (x1 - x0 - VAO) / 2
    assert z0 == pytest.approx(0.0) and z1 == pytest.approx(ALTO, abs=1e-3) and 0.0 <= sobra <= 0.2
    assert face.regiao.area == pytest.approx(79.2 + 2 * sobra * (H - 0.1 * sobra), rel=2e-3)


# --- o afastamento e o plano da vista -------------------------------------------------------------------------------------
def test_afastamento_digitado():
    # HP 250 × 62,0 tem 246 mm de altura e 256 mm de mesa
    def longe(**valores):
        _p, e = _galpao()
        c = _por(e, cj.FECHAMENTO, **LATERAL, **valores)
        plano, = el.do_edificio(e)
        x = next(b for b in _das(e, c).values() if b.funcao == bm.LONGARINA)
        return plano, x
    p0, a = longe()
    p1, b = longe(afastar=0.12)
    assert p0.folga == 0.0 and p1.folga == pytest.approx(0.12) and p1.face == p0.face
    assert math.hypot(b.desloc_lateral - a.desloc_lateral, b.desloc_altura - a.desloc_altura) == pytest.approx(0.12)
    assert el.saliencia([p1], p1.pe, p1.fora) - el.saliencia([p0], p0.pe, p0.fora) == pytest.approx(0.12)


def test_ida_e_volta_no_arquivo_e_copia():
    p, e = com_vigas()
    c = parede(e, OITAO_V, EMPENA, linhas=0, afastar=0.05)
    q = de_dicionario(para_dicionario(p))
    novo = next(x for x in q.edificios[0].conjuntos_metalicos if x.id == c.id)
    assert novo.pontos == c.pontos and len(novo.pontos) == 9 and cp.do_fechamento(novo).poligono.area == pytest.approx(79.2)


def test_a_macro_de_quatro_pontos_nao_tem_contorno():
    _p, e = _galpao()
    c = _por(e, cj.FECHAMENTO, **LATERAL)
    assert cp.do_fechamento(c) is None


# --- o vento --------------------------------------------------------------------------------------------------------------
def test_vento_para_no_contorno():
    """Lateral de 15 m, inteira até y = 7,5 e só até 3 m dali em diante, nas longarinas a 1,20 e 2,80 m. No trecho baixo a de 2,80 leva do meio entre as
    duas, 2,00, até a borda, 3,00: 1,00 m. O arrasto não muda, o resto vai aos pilares."""
    from estructo.analitico import vento_paredes as vpa
    from tests.test_macros_metalicas_met20e import _vento, pdm
    p, e = _galpao()
    _vento(e, cpi_max=0.2, cpi_min=0.2)
    c = parede(e, LATERAL_V, [(0, 0), (15, 0), (15, 3), (7.5, 3), (7.5, 6), (0, 6)], linhas=0)
    longarinas = {i for i in c.barras.values()}
    areas = [a for x in vpa.Paredes(e, pdm.portico_resolvido(p, e)[0]).areas for a in x if a.barras and a.barras[0][0].origem[0].elemento_id in longarinas]
    baixas = [a for a in areas if a.x0 >= 7.5 - 1e-6 or a.x1 <= -7.5 + 1e-6]
    assert baixas and max(a.z1 for a in baixas) == pytest.approx(3.0)
    assert sorted({round(a.z, 3) for a in baixas}) == [1.2, 2.8]
    acima = [a for a in baixas if a.z == pytest.approx(2.8)]
    assert all(a.z0 == pytest.approx(2.0) and a.z1 == pytest.approx(3.0) for a in acima)
    assert sum(a.x1 - a.x0 for a in acima) == pytest.approx(7.5, abs=0.01)


def test_vento_na_borda_inclinada():
    """Empena com a borda abaixo da cobertura não existe no galpão: aqui a lateral cai de 6 m a 3 m entre y = 5 e y = 15, sobre uma barra inclinada."""
    from estructo.analitico import vento_paredes as vpa
    from tests.test_macros_metalicas_met20e import _vento, pdm
    p, e = _galpao()
    e.barras_metalicas.append(bm.BarraMetalica("B1", inicio=(0.0, 5.0, 6.0), fim=(0.0, 15.0, 3.0), perfil="W 310 × 38,7", funcao="Barra"))
    _vento(e, cpi_max=0.2, cpi_min=0.2)
    c = parede(e, LATERAL_V, [(0, 0), (15, 0), (15, 3), (5, 6), (0, 6)], linhas=0)
    assert peso(e, c) == pytest.approx(0.06 * (5 * 6 + 10 * 4.5), rel=1e-4)
    longarinas = {i for i in c.barras.values()}
    areas = [a for x in vpa.Paredes(e, pdm.portico_resolvido(p, e)[0]).areas for a in x if a.barras and a.barras[0][0].origem[0].elemento_id in longarinas]
    do_vento = sum((a.x1 - a.x0) * (a.z1 - a.z0) for a in areas)
    # sem o que fica com os pilares: meio pé (0,60 m em toda a largura) e, no trecho alto, metade do que sobra acima da última
    assert max(a.z for a in areas) == pytest.approx(4.4)
    assert do_vento == pytest.approx(75.0 - 15 * 0.6 - 5 * (6.0 - 4.4) / 2, rel=0.01)


@pytest.mark.parametrize("afastar", [0.0, 0.3, 0.5, 1.0])
def test_a_parede_afastada_leva_o_mesmo_vento(afastar):
    """15 m × 6 m, com a primeira a 1,20 e a última a 4,40 m: das duas fica com o pilar a metade que falta até o pé e até o alto. 15 × (5,20 − 0,60)."""
    from estructo.analitico import vento_paredes as vpa
    from tests.test_macros_metalicas_met20e import _vento, pdm
    p, e = _galpao()
    _vento(e, cpi_max=0.2, cpi_min=0.2)
    _por(e, cj.FECHAMENTO, **LATERAL, afastar=afastar, linhas=0)
    paredes = vpa.Paredes(e, pdm.portico_resolvido(p, e)[0])
    assert sum((a.x1 - a.x0) * (a.z1 - a.z0) for x in paredes.areas for a in x) == pytest.approx(69.0) and not paredes.avisos


@pytest.mark.parametrize("afastar", [0.0, 0.5])
def test_a_ombreira_da_parede_afastada_leva_a_folha(afastar):
    from estructo.analitico import vento_paredes as vpa
    from tests.test_macros_metalicas_met20e import _vento, pdm
    p, e = _galpao()
    _vento(e, cpi_max=0.2, cpi_min=0.2)
    _por(e, cj.FECHAMENTO, **LATERAL, afastar=afastar, linhas=0)
    _por(e, cj.ABERTURA, [(0.0, 6.0, 0.0), (0.0, 9.0, 0.0), (0.0, 9.0, 3.0), (0.0, 6.0, 3.0)], u=LATERAL_V.u, normal=LATERAL_V.normal, folha=cj.FOLHA_NOS_LADOS)
    paredes = vpa.Paredes(e, pdm.portico_resolvido(p, e)[0])
    assert any(paredes.lados) and not [a for a in paredes.avisos if "ombreira" in a]


# --- o plano de trabalho fora do eixo ---------------------------------------------------------------------------------------
@pytest.mark.parametrize(("x", "fora", "folga"), [(-0.30, -1.0, 0.30), (-0.05001, -1.0, 0.0), (0.30, 1.0, 0.30)])
def test_a_parede_marcada_num_plano_encosta_nele(x, fora, folga):
    _p, e = _galpao()
    vista = vt.por_dois_pontos((x, 0.0, 0.0), (x, 15.0, 0.0))
    c = cj.ConjuntoMetalico("FE1", cj.FECHAMENTO, cj.painel_da_vista(vista, (x, 0.0, 0.0), (x, 15.0, H)), vista.u, vista.normal, [], {})
    c = el.pelo_plano(e, c)
    assert all(q[0] == pytest.approx(0.0) for q in c.pontos)
    cm.Historico(_p).executar(cj.lancar(e, c))
    plano, = el.do_edificio(e)
    assert plano.fora[0] == pytest.approx(fora) and plano.folga == pytest.approx(max(0.0, folga - plano.face), abs=1e-4)
    if folga:                                                # a face de dentro da longarina está no plano marcado
        assert plano.face + plano.folga == pytest.approx(folga, abs=1e-4)


@pytest.mark.parametrize("x", [0.003, 0.03, -0.045])
def test_a_poucos_centimetros_do_eixo_so_vai_para_ele(x):
    _p, e = _galpao()
    vista = vt.por_dois_pontos((x, 0.0, 0.0), (x, 15.0, 0.0))
    c = cj.ConjuntoMetalico("FE1", cj.FECHAMENTO, cj.painel_da_vista(vista, (x, 0.0, 0.0), (x, 15.0, H)), vista.u, vista.normal, [], {"encosto": cj.NO_EIXO})
    d = el.pelo_plano(e, c)
    assert all(q[0] == pytest.approx(0.0) for q in d.pontos) and d.parametros == c.parametros and d.fora == c.fora


def test_parede_no_eixo_ou_longe_fica_como_veio():
    _p, e = _galpao()
    for x in (0.0, 3.0):
        vista = vt.por_dois_pontos((x, 0.0, 0.0), (x, 15.0, 0.0))
        c = cj.ConjuntoMetalico("FE1", cj.FECHAMENTO, cj.painel_da_vista(vista, (x, 0.0, 0.0), (x, 15.0, H)), vista.u, vista.normal, [], {})
        assert el.pelo_plano(e, c) is c


# --- a tela ---------------------------------------------------------------------------------------------------------------
def test_pela_vista_de_trabalho(qtbot, tmp_path):
    from PySide6.QtCore import Qt

    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.vista_trabalho import quadro as qd
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.show()
    p, e = com_vigas()
    janela.definir_projeto(p)
    w = janela.abrir_macro_metalica(cj.FECHAMENTO)
    qtbot.waitExposed(w)
    w._criar_plano(qd.PLANO_2, [(0.0, -0.35, 0.0), (VAO, -0.35, 0.0)])
    w.usar(cj.FECHAMENTO)
    assert w.painel.forma_parede.isVisible() and not w.painel.botao_parede.isVisible() and w.quadro.ferramenta == qd.MACRO
    assert w.painel.campos["oitao"].isVisible()
    w.painel.forma_parede.setCurrentText(cj.POLIGONAL)
    assert w.quadro.ferramenta == qd.CONTORNO and not w.painel.campos["oitao"].isVisible() and "vértices" in w.rotulo_instrucao.text()
    for q in EMPENA:
        w.quadro.marcar(w.vista.no_espaco(*q))
    qtbot.keyClick(w.quadro, Qt.Key.Key_Return)
    f = w.macro
    assert f.nome == "FE1" and len(f.pontos) == 9 and f.parametros["afastar"] == pytest.approx(0.35 - el.do_edificio(e)[0].face, abs=1e-4)
    # as longarinas aparecem na vista em que foram marcadas, com a linha delas a 35 cm
    na_vista = {x.peca.id for x in w.quadro.conteudo.pecas if x.situacao == "no plano"}
    assert {i for k, i in f.barras.items() if k[0] in "LM"} <= na_vista
    # de novo, por retângulo: a mesma macro, com quatro pontos
    w.painel.botao_parede.click()
    assert w._abertura == cj.POLIGONAL and w.quadro.ferramenta == qd.CONTORNO
    w.painel.forma_parede.setCurrentText(cj.RETANGULAR)
    assert w.quadro.ferramenta == qd.MACRO
    w.quadro.marcar(w.vista.no_espaco(0.0, 0.0))
    w.quadro.marcar(w.vista.no_espaco(VAO, H))
    assert w.macro.id == f.id and len(w.macro.pontos) == 4 and not w._abertura and w.quadro.ferramenta == qd.SELECIONAR
    # o contorno que se cruza é recusado, com o motivo, e a parede fica
    w.painel.forma_parede.setCurrentText(cj.POLIGONAL)
    w.painel.botao_parede.click()
    for q in ((0.0, 0.0), (VAO, H), (VAO, 0.0), (0.0, H)):
        w.quadro.marcar(w.vista.no_espaco(*q))
    w.quadro.fechar_contorno()
    assert len(next(c for c in e.conjuntos_metalicos if c.id == f.id).pontos) == 4


def test_o_suporte_alcanca_a_longarina_afastada():
    """A 60 mm do pilar, a chapa do suporte sai da mesa e chega à longarina: pilar e longarina a 60 mm, chapa encostada nas duas."""
    from estructo.geometria import pecas_de_aco as pa
    from tests.test_suporte_da_longarina_met9q import _lancar
    p, e = _galpao()
    c = _por(e, cj.FECHAMENTO, **LATERAL, afastar=0.06, linhas=0)
    _h, macros = _lancar(p, e, [b for b in _das(e, c).values() if b.funcao == bm.LONGARINA])
    todos = {}
    for q in pa.prismas(e):
        todos.setdefault(q.id, []).append(q)
    assert macros
    for x in macros:
        chapa = todos[x.criadas["CH"]]
        for i in x.pecas[1:]:
            assert pa.folga(todos[x.pecas[0]], todos[i]) == pytest.approx(0.060, abs=5e-4) and pa.folga(todos[i], chapa) < 1e-3
        assert pa.folga(todos[x.pecas[0]], chapa) <= 1.05e-3
