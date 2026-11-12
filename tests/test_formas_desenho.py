"""J.3g: formas da aba Desenho (pedidos de 09/11/2026 22h38 e 22h42). Oráculos calculados à mão abaixo."""
import math

import pytest

from estructo.geometria import formas as fm


def _perto(p, q, tol=1e-9):
    return math.dist(p, q) < tol


def test_retangulo_pelos_cantos_opostos():
    f = fm.retangulo((0.0, 0.0), (4.0, 2.0))
    assert f.pontos == ((0.0, 0.0), (4.0, 0.0), (4.0, 2.0), (0.0, 2.0)) and f.fechada
    assert len(f.segmentos()) == 4 and f.notaveis == ((2.0, 1.0),)
    assert fm.retangulo((0.0, 0.0), (4.0, 0.0)) is None          # sem área


def test_hexagono_pelo_centro_e_um_vertice():
    # à mão: r = 1, vértices a cada 60°: (1;0), (1/2; √3/2), (−1/2; √3/2), (−1;0), ...
    f = fm.poligono_regular((0.0, 0.0), (1.0, 0.0), 6)
    assert len(f.pontos) == 6 and _perto(f.pontos[1], (0.5, math.sqrt(3) / 2)) and _perto(f.pontos[3], (-1.0, 0.0))
    # lado do hexágono inscrito = r
    assert all(abs(math.dist(a, b) - 1.0) < 1e-9 for a, b in f.segmentos())
    assert fm.poligono_regular((0.0, 0.0), (1.0, 0.0), 2) is None


def test_circulo_tem_raio_e_quadrantes():
    f = fm.circulo((1.0, 1.0), (3.0, 1.0))                        # r = 2
    assert all(abs(math.dist(p, (1.0, 1.0)) - 2.0) < 1e-9 for p in f.pontos) and f.fechada
    assert set(f.notaveis) == {(1.0, 1.0), (3.0, 1.0), (1.0, 3.0), (-1.0, 1.0), (1.0, -1.0)}


def test_arco_por_tres_pontos_segue_o_ponto_do_meio():
    # (1;0), (0;1), (−1;0): centro (0;0), r = 1, meia volta anti-horária passando por cima
    f = fm.arco((1.0, 0.0), (0.0, 1.0), (-1.0, 0.0))
    assert f.pontos[0] == (1.0, 0.0) and f.pontos[-1] == (-1.0, 0.0) and not f.fechada
    assert all(abs(math.hypot(*p) - 1.0) < 1e-9 for p in f.pontos)
    assert all(p[1] >= -1e-12 for p in f.pontos)                 # por cima
    assert _perto(f.notaveis[0], (0.0, 0.0)) and _perto(f.notaveis[1], (0.0, 1.0))
    # o mesmo início e fim passando por (0;−1): sentido horário, por baixo
    g = fm.arco((1.0, 0.0), (0.0, -1.0), (-1.0, 0.0))
    assert all(p[1] <= 1e-12 for p in g.pontos)
    # três quartos de volta: (1;0) → (0;−1) → (0;1) passa por (−1;0)? não: passa por baixo e pela esquerda
    h = fm.arco((1.0, 0.0), (-1.0, 0.0), (0.0, -1.0))
    assert any(_perto(p, (0.0, 1.0), 1e-6) for p in h.pontos)     # anti-horário de 0° a 270°: passa por 90°
    assert fm.arco((0.0, 0.0), (1.0, 1.0), (2.0, 2.0)) is None   # alinhados


def test_elipse_pelo_centro_eixo_e_semi_eixo():
    # c = (0;0), eixo até (2;0) (a = 2), b = 1: em t = 90° o ponto é (0;1)
    f = fm.elipse((0.0, 0.0), (2.0, 0.0), 1.0)
    assert (0.0, 1.0) in f.pontos and (2.0, 0.0) in f.pontos
    assert all(abs(x * x / 4 + y * y - 1.0) < 1e-9 for x, y in f.pontos)   # x²/a² + y²/b² = 1
    # eixo girado 90°: até (0;2); v = (−1;0), então t = 90° dá (−1;0)
    g = fm.elipse((0.0, 0.0), (0.0, 2.0), 1.0)
    assert any(_perto(p, (-1.0, 0.0)) for p in g.pontos)
    assert set(g.notaveis) == {(0.0, 0.0), (0.0, 2.0), (0.0, -2.0), (-1.0, 0.0), (1.0, 0.0)}


def test_forma_dos_cliques_e_terceiro_clique_da_elipse():
    # terceiro clique a 1,5 da reta do eixo (y = 0): b = 1,5
    f = fm.forma_dos_cliques("elipse", [(0.0, 0.0), (3.0, 0.0), (7.0, -1.5)])
    assert any(_perto(p, (0.0, 1.5)) for p in f.pontos)
    assert fm.forma_dos_cliques("poligono", [(0.0, 0.0), (0.0, 1.0)], lados=4).pontos[1] == (-1.0, 0.0)
    assert fm.forma_dos_cliques("circulo", [(0.0, 0.0)]) is None
    assert fm.distancia_a_reta((1.0, 1.0), (0.0, 0.0), (2.0, 2.0)) == pytest.approx(0.0)


def test_aba_desenho_tem_as_formas_e_a_linha(qtbot):
    from estructo_ui.ribbon import etapa
    aba = next(a for a in etapa(2).abas if a.nome == "Desenho")
    ids = [i.id for g in aba.grupos if g.nome in ("Linhas", "Curvas") for i in g.itens]   # Anotações: J.3h
    assert ids == ["desenho.linha", "desenho.polilinha", "desenho.retangulo", "desenho.poligono", "desenho.circulo",
                   "desenho.arco", "desenho.elipse"]
    eixos = next(g for g in etapa(2).abas[0].grupos if g.nome == "Eixos")
    assert "desenho.linha" not in [i.id for i in eixos.itens]          # a Linha saiu do grupo Eixos


def _notaveis(refs):
    """J.19: pontos de captura de todos os modos de ponto (extremidades, centros, quadrantes, centros geométricos)."""
    from estructo.geometria import snaps as sn
    return {tuple(round(v, 9) for v in q) for q in (*refs.pontos, *refs.centros, *refs.quadrantes, *refs.centroides(),
                                                    *(c[0] for c in refs.circulos),
                                                    *(q for c in refs.circulos for q in sn.quadrantes_do_circulo(c)))}


def test_formas_na_planta_sao_temporarias_e_dao_snap(qtbot):
    from tests.test_cortes_edicao import _janela, _pixel
    janela, planta, ed, tipo = _janela(qtbot)
    # Retângulo (2;2)–(4;3): quatro lados e o centro (3; 2,5) no snap
    assert janela.registro.executar("desenho.retangulo") is not False and planta.comando == "retangulo"
    planta.ponto_escolhido((2.0, 2.0))
    planta.ponto_cursor = (4.0, 3.0)
    planta._desenhar_previa()
    assert planta.previa.isVisible()                                     # prévia até o cursor
    planta.ponto_escolhido((4.0, 3.0))
    assert len(planta.linhas_temporarias) == 4 and (3.0, 2.5) in _notaveis(planta.referencias)
    from estructo.geometria import snaps as sn
    # revisor J.19: com as capturas de fábrica, o centro do retângulo acode (Centro geométrico vem ligado)
    s = sn.resolver((3.02, 2.48), planta.referencias, 0.2, ativos=planta.snaps_ativos())
    assert s.tipo == "Centro geométrico" and s.ponto == pytest.approx((3.0, 2.5))
    assert planta.comando is None and planta.cliques_forma == []   # concluído: volta ao Selecionar (11/11/2026)
    # Círculo: centro e raio; quadrante no snap
    janela.registro.executar("desenho.circulo")
    planta.ponto_escolhido((10.0, 10.0))
    planta.ponto_escolhido((11.0, 10.0))
    assert (10.0, 11.0) in _notaveis(planta.referencias)
    assert len(planta.linhas_temporarias) == 4 and len(planta.curvas_temporarias) == 72   # trocar de forma não apaga
    assert (math.cos(math.radians(5)) + 10.0, math.sin(math.radians(5)) + 10.0) not in _notaveis(planta.referencias)
    # revisor m4: distância digitada a partir do centro é o raio
    janela.registro.executar("desenho.circulo")
    planta.ponto_escolhido((10.0, 0.0))
    planta.ponto_cursor = (10.0, 5.0)
    assert planta.digitar("200")                                          # cm na tela (10/11/2026): raio 2 m
    assert (10.0, 2.0) in _notaveis(planta.referencias) and (12.0, 0.0) in _notaveis(planta.referencias)
    # Polígono: o número de lados vem da pergunta; cancelar não inicia
    janela.perguntar_lados = lambda atual: None
    assert janela.registro.executar("desenho.poligono") is False or planta.comando != "poligono"
    janela.perguntar_lados = lambda atual: 4
    janela.registro.executar("desenho.poligono")
    planta.ponto_escolhido((20.0, 0.0))
    planta.ponto_escolhido((21.0, 0.0))
    assert (20.0, 1.0) in [p for seg in planta.linhas_temporarias for p in seg]
    # Arco e Elipse: três cliques
    janela.registro.executar("desenho.arco")
    for p in ((1.0, 20.0), (0.0, 21.0), (-1.0, 20.0)):
        planta.ponto_escolhido(p)
    assert (0.0, 20.0) in _notaveis(planta.referencias)                       # centro do arco
    s = sn.resolver((0.02, 21.03), planta.referencias, 0.2, ativos={"Ponto médio"})   # o meio do arco (0; 21)
    assert s.tipo == "Ponto médio" and s.ponto == pytest.approx((0.0, 21.0))
    janela.registro.executar("desenho.elipse")
    for p in ((30.0, 0.0), (32.0, 0.0), (31.0, 1.0)):
        planta.ponto_escolhido(p)
    assert (30.0, 1.0) in _notaveis(planta.referencias)                       # ponta do outro semi-eixo
    # revisor m1: a distância digitada depois do eixo é o semi-eixo b, qualquer que seja o cursor
    janela.registro.executar("desenho.elipse")
    planta.ponto_escolhido((30.0, 10.0))
    planta.ponto_escolhido((32.0, 10.0))
    planta.ponto_cursor = (35.0, 13.0)
    assert planta.digitar("150")                                         # cm (10/11/2026)
    assert (30.0, 11.5) in _notaveis(planta.referencias)
    # revisor m2: arco alinhado não desenha e avisa
    avisos = []
    planta.cursorMudou.connect(avisos.append)
    janela.registro.executar("desenho.arco")
    for p in ((0.0, 30.0), (1.0, 30.0), (2.0, 30.0)):
        planta.ponto_escolhido(p)
    assert any("não foi desenhada" in a for a in avisos)
    # Polilinha: clicar no primeiro vértice fecha
    janela.registro.executar("desenho.polilinha")
    n = len(planta.linhas_temporarias)
    for p in ((40.0, 0.0), (41.0, 0.0), (41.0, 1.0), (40.0, 0.0)):
        planta.ponto_escolhido(p)
    assert len(planta.linhas_temporarias) == n + 3 and planta.base is None
    # Esc larga a forma em andamento sem apagar as prontas; o zoom apaga tudo
    janela.registro.executar("desenho.circulo")
    planta.ponto_escolhido((50.0, 0.0))
    planta.cancelar()
    assert planta.cliques_forma == [] and planta.linhas_temporarias
    planta.zoom_em(_pixel(planta, 0.0, 0.0), 1.2)
    assert planta.linhas_temporarias == [] and planta.pontos_temporarios == [] and planta.curvas_temporarias == []
    assert (10.0, 11.0) not in _notaveis(planta.referencias)
    # revisor M1: trocar de pavimento apaga as formas, os pontos de snap e a forma em andamento
    janela.registro.executar("desenho.circulo")
    planta.ponto_escolhido((50.0, 50.0))
    planta.ponto_escolhido((51.0, 50.0))
    planta.ponto_escolhido((60.0, 60.0))
    outro = next(p.id for p in ed.pavimentos if p.id != planta.pavimento_ativo)
    planta.definir_pavimento(outro)
    assert planta.pontos_temporarios == [] and planta.cliques_forma == [] and planta.curvas_temporarias == []
    assert (50.0, 51.0) not in _notaveis(planta.referencias)
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()
