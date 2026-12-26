"""Visualizador de esforços 3D (pórtico e grelha), pedido de 27/11/2026 (thread «TQS vs ESTRUCTO»).

Oráculo independente, cálculo à mão: pilar 20×60 em balanço, L = 3 m, engastado na base, carga lateral uniforme
q = 2 kN/m na direção global Y (a dimensão de 0,60 trabalha; I = 0,20·0,60³/12 = 3,6·10⁻³ m⁴).
- momento na seção a x da base: M(x) = q·(L − x)²/2 → base 9,0 kN·m, meio 2,25, topo 0;
- cortante: V(x) = q·(L − x) → base 6,0 kN;
- flecha no topo (Euler-Bernoulli): δ = q·L⁴/(8·E·I).
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import combinacoes as cm
from estructo.analitico import visualizador_esforcos as ve
from estructo.analitico import visualizador_grelha as vg
from test_solver_snapshot import _pilar_isolado

Q, L = 2.0, 3.0
I_FORTE = 0.20 * 0.60 ** 3 / 12


def _balanco():
    s = _pilar_isolado()
    b = s.barras[0]
    s = ct.com_hash(replace(s, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),),
                            cargas=(ct.CargaBarra("Q1", "Lateral", b.id, (0.0, Q, 0.0), ()),)))
    return s, b, cm.resolver_casos(s)


def _momento(cena):
    return max(abs(cena.maximo), abs(cena.minimo))


def test_momento_e_cortante_do_balanco_em_3d():
    s, b, r = _balanco()
    c = vg.combinacao_do_caso("Lateral")
    # o momento da carga em Y flete em torno de um eixo local; o outro fica nulo
    m = {g: ve.cena(s, r, c, g, divisoes=4) for g in ("My", "Mz")}
    forte = max(m.values(), key=_momento)
    fraco = min(m.values(), key=_momento)
    assert _momento(forte) == pytest.approx(Q * L * L / 2, rel=1e-9)
    assert _momento(fraco) == pytest.approx(0.0, abs=1e-9)
    d = forte.diagramas[b.id]
    assert d.tipo == "pilar"
    for p in d.pontos:
        assert abs(p.valor) == pytest.approx(Q * (L - p.t) ** 2 / 2, abs=1e-9)
        # estação sobre o eixo do pilar (0, 0, z) e o diagrama desenhado perpendicular a ele
        assert p.base[:2] == pytest.approx((0.0, 0.0), abs=1e-9) and p.base[2] == pytest.approx(p.t, abs=1e-9)
        assert p.direcao[2] == pytest.approx(0.0, abs=1e-9)
        assert math.hypot(*p.direcao) == pytest.approx(1.0)
    # o cortante que acompanha esse momento está no mesmo plano de desenho
    v = max((ve.cena(s, r, c, g) for g in ("Vy", "Vz")), key=_momento)
    assert _momento(v) == pytest.approx(Q * L, rel=1e-9)
    par = {"My": "Vz", "Mz": "Vy"}[forte.grandeza]
    assert v.grandeza == par


def test_deformada_do_balanco():
    s, b, r = _balanco()
    c = vg.combinacao_do_caso("Lateral")
    cena = ve.cena(s, r, c, "D", divisoes=4)
    E = next(iter(r["Lateral"].modulos.values()))[0]
    topo = max(cena.diagramas[b.id].pontos, key=lambda p: p.t)
    assert topo.valor == pytest.approx(Q * L ** 4 / (8 * E * I_FORTE), rel=1e-6)
    assert topo.direcao[1] == pytest.approx(1.0, abs=1e-9)            # deslocado na direção da carga
    base = min(cena.diagramas[b.id].pontos, key=lambda p: p.t)
    assert base.valor == pytest.approx(0.0, abs=1e-12)
    # a linha desenhada é a deformada: topo deslocado em Y pela escala
    linha = cena.diagramas[b.id].desenho(100.0)
    assert linha[-1][1] == pytest.approx(100.0 * topo.valor, rel=1e-9)


def test_filtro_de_pavimentos_tipos_e_escala():
    s, b, r = _balanco()
    c = vg.combinacao_do_caso("Lateral")
    assert ve.barras_entre_pavimentos(s, 0.0, 3.0) == {b.id}
    assert ve.barras_entre_pavimentos(s, 0.0, 1.0) == set()
    assert ve.cena(s, r, c, "My", barras=set()).diagramas == {}
    assert ve.cena(s, r, c, "My", tipos=("viga",)).diagramas == {}
    m = max((ve.cena(s, r, c, g) for g in ("My", "Mz")), key=_momento)
    # escala automática: o maior valor vira 6 % da diagonal
    k = m.escala_automatica(10.0)
    assert k * _momento(m) == pytest.approx(0.6)


def test_escala_de_cores_da_legenda():
    """Oráculo: a legenda do TQS V26 medida na captura «43-portico-elu2-myz-gradiente» (Mod-Padrão, ELU2, Myz,
    28/11/2026): máximo 31,79 e mínimo −33,39 tfm, 15 rótulos lineares nas divisas de 14 faixas, e a cor de cada
    faixa (RGB lido no centro da faixa da captura, de cima para baixo)."""
    leg = ve.legenda_tqs(-33.39, 31.79)
    # o TQS escreve os rótulos com 2 casas a partir dos extremos sem arredondar: até 0,01 de diferença
    assert leg.rotulos == pytest.approx([31.79, 27.14, 22.48, 17.83, 13.17, 8.52, 3.86, -0.80, -5.45, -10.11, -14.76,
                                         -19.42, -24.08, -28.73, -33.39], abs=0.011)
    medidas = [(143, 17, 41), (143, 19, 19), (142, 54, 18), (141, 106, 16), (142, 129, 17), (54, 142, 19),
               (15, 144, 44), (16, 120, 143), (16, 73, 142), (16, 73, 142), (14, 25, 141), (16, 23, 140),
               (15, 20, 140), (16, 18, 139)]
    assert [tuple(round(255 * c) for c in f) for f in leg.cores] == medidas
    # na cena o TQS acende a cor (143 → 240) e a faz correr contínua: no centro da faixa do topo vale a cor dela,
    # acima disso fica nela; a barra quase nula sai verde-água, entre o verde e o azul-petróleo (captura 43:
    # barras sem esforço em (0, 240, 176))
    passo = (31.79 + 33.39) / 14
    assert ve.cor_tqs(31.79, -33.39, 31.79) == pytest.approx(ve.cor_tqs(31.79 - passo / 2, -33.39, 31.79))
    r, g, b = ve.cor_tqs(31.79, -33.39, 31.79)
    assert max(r, g, b) == pytest.approx(240 / 255) and r > 3 * g
    assert ve.cor_tqs(-33.39, -33.39, 31.79)[2] == pytest.approx(240 / 255)
    r, g, b = (round(255 * c) for c in ve.cor_tqs(0.0, -33.39, 31.79))
    assert r < 40 and g > 220 and 73 < b < 240
    # barra de LAJE sem esforço: azul-ardósia escuro (captura 01 do TQS e a do Eng. Rodrigo, 28/11 10h32 e 11h00:
    # malha com cor dominante ~(48–64, 96, 144), enquanto as vigas quase nulas da mesma tela são verde-água vivo)
    r, g, b = (round(255 * c) for c in ve.cor_tqs(0.0, -33.39, 31.79, laje=True))
    assert (r, g, b) == (66, 100, 138) and b > g > r
    assert ve.cor_tqs(31.79, -33.39, 31.79, laje=True) == ve.cor_tqs(31.79, -33.39, 31.79)    # longe do zero, igual
    meio = ve.cor_tqs(31.79 - passo, -33.39, 31.79)                # a divisa: meio entre os centros das faixas 0 e 1
    a0, a1 = ve.acender(leg.cores[0]), ve.acender(leg.cores[1])
    assert meio == pytest.approx(tuple((x + y) / 2 for x, y in zip(a0, a1)))
    # faixa nula: tudo na cor do zero (verde da faixa positiva mais baixa)
    nula = ve.legenda_tqs(2.0, 2.0)
    assert len(nula.cores) == 14 and ve.cor_tqs(2.0, 2.0, 2.0) == ve.cor_tqs(0.0, 0.0, 0.0)
    with pytest.raises(ValueError):
        ve.cena(*_balanco()[::2], vg.combinacao_do_caso("Lateral"), "X")


# --- a janela (regiões do TQS), com o balanço resolvido injetado -------------------------------------------------------
def _portico_resolvido():
    """(projeto, edifício, pilar, barra, snapshot, resultados, combinações) do pilar engastado com a carga lateral."""
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.modelo import Edificio, Pavimento, Projeto
    from estructo.modelo import elementos as el
    from estructo.analitico import portico
    from test_solver_snapshot import _engastado
    ed = Edificio("P", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    p = el.Pilar("P1", x=0.0, y=0.0, nasce_pavimento_id=ed.pavimentos[0].id, morre_pavimento_id=ed.pavimentos[0].id,
                 vinculo="Elástico contínuo")
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.60
    ed.pilares.append(p)
    s = _engastado(portico.gerar(proj, ed))
    b = s.barras[0]
    s = ct.com_hash(replace(s, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),),
                            cargas=(ct.CargaBarra("Q1", "Lateral", b.id, (0.0, Q, 0.0), ()),)))
    combs = [cm.CombinacaoAnalise("ELU1", cb.ELU, (("Lateral", 1.4),), "teste")]
    r = cm.resolver_casos(s)
    return proj, ed, p, b, s, r, combs


def _janela(qtbot, resolver=None):
    from estructo_ui.janelas.visualizador_esforcos import VisualizadorEsforcos
    proj, ed, p, b, s, r, combs = _portico_resolvido()
    j = VisualizadorEsforcos(proj, ed, "", "My", resolver=resolver or (lambda *_a: (s, r, combs, [])),
                             em_segundo_plano=False)
    qtbot.addWidget(j)
    return j, p, b


def test_janela_nas_quatro_regioes_do_tqs(qtbot):
    j, p, b = _janela(qtbot)
    # região 2: acesso rápido e grupos de botões que se marcam e desmarcam (pedido de 27/11 18h58)
    assert {a.data() for a in j.acoes_resultado.actions()} == set(ve.GRANDEZAS)
    assert all(a.isCheckable() for a in [*j.acoes_tipos.values(), *j.acoes_direcoes.values(),
                                         *j.acoes_apoios.values(), j.acao_gradiente, j.acao_solido])
    assert {"Resultado", "Exibir", "Diagrama", "Vista", "Ferramentas"} <= set(j.titulos_grupos)
    assert j.combinacao.itemText(0).startswith("Envoltória ELU")
    assert {j.resultado.itemData(i) for i in range(j.resultado.count())} == set(ve.GRANDEZAS)
    assert j.piso_inicial.isEnabled() and j.piso_final.currentText() == "Cobertura"
    # região 1: diagrama cheio, contorno, valores e legenda; o rótulo «Unidades: m, kN/m» do modelo não aparece
    assert {"cheio", "linha", "valores", "legenda"} <= set(j._atores)
    assert j.vista._rotulo is None
    # resultado My ou Mz da carga em Y: escolhe o que tem momento e confere o pico de 1,4·qL²/2 na legenda
    for g in ("My", "Mz"):
        j.resultado.setCurrentIndex(j.resultado.findData(g))
        if max(abs(j.cena.maximo), abs(j.cena.minimo)) > 1e-6:
            break
    assert max(abs(j.cena.maximo), abs(j.cena.minimo)) == pytest.approx(1.4 * Q * L * L / 2, rel=1e-9)
    # região 3 e 4: árvore com o pilar; escolher preenche a tabela de estações e destaca as barras
    raiz = j.arvore.topLevelItem(0)
    assert raiz.child(0).text(0) == "Pilares (1)"
    j.escolher(p.id)
    assert j.tabela.rowCount() == 5 and j.tabela.horizontalHeaderItem(0).text() == "Trecho"
    assert "selecao" in j._atores
    assert j.titulo_dados.text().startswith("P1 • ELU1") or j.titulo_dados.text().startswith("P1 • Envoltória")


def test_direcao_das_barras():
    # cossenos diretores à mão: barra a 3° do eixo X ainda é X (cos 3° = 0,9986 ≥ cos 5° = 0,9962); a 30° não é
    assert ve.direcao((0, 0, 0), (0, 0, 3)) == "Z"
    assert ve.direcao((0, 0, 0), (-4, 0, 0)) == "X"
    assert ve.direcao((1, 1, 0), (1, 6, 0)) == "Y"
    assert ve.direcao((0, 0, 0), (math.cos(math.radians(3)), math.sin(math.radians(3)), 0)) == "X"
    assert ve.direcao((0, 0, 0), (math.cos(math.radians(30)), math.sin(math.radians(30)), 0)) == "outras"
    assert ve.direcao((0, 0, 0), (1, 0, 1)) == "outras"                 # pilar inclinado a 45°
    s, b, r = _balanco()
    c = vg.combinacao_do_caso("Lateral")
    assert b.id in ve.cena(s, r, c, "My", direcoes={"Z"}).diagramas
    assert ve.cena(s, r, c, "My", direcoes={"X", "Y"}).diagramas == {}


def test_controles_de_exibicao(qtbot):
    j, p, b = _janela(qtbot)
    # gradiente desligado: duas cores (positivo/negativo) e sem legenda
    j.acao_gradiente.setChecked(False)
    assert "legenda" not in j._atores
    j.acao_gradiente.setChecked(True)
    assert "legenda" in j._atores
    # legenda e cores como as do TQS: «Unidade: …», 14 faixas e 15 rótulos; o diagrama pinta com as cores acesas
    # da paleta (o maior canal em 240), valores em rosa e fundo grafite
    from estructo_ui.janelas import visualizador_esforcos as jve
    barra = j._atores["legenda"][0]
    assert barra.GetTitle().startswith("Unidade: ") and barra.GetNumberOfLabels() == ve.N_FAIXAS + 1
    assert barra.GetLookupTable().GetNumberOfTableValues() == ve.N_FAIXAS
    # linhas de discretização como no TQS (28/11/2026 10h17): HACHURAS_POR_BARRA + 1 ordenadas por barra, na cor da
    # faixa escurecida; transparência do cheio pelo deslizante do grupo Diagrama (10h18)
    hach = j._atores["hachura"][0].GetMapper().GetInput()
    n_barras = len(j.cena.diagramas)
    assert hach.GetNumberOfLines() == n_barras * (jve.HACHURAS_POR_BARRA + 1)
    # VE.21 (22/12/2026): as cores vão ao VTK já em bytes; o mesmo limite, convertido como o VTK o desenharia
    limite = 240 / 255 * jve.ESCURECER_HACHURA
    cor = hach.GetPointData().GetScalars()
    if cor.GetDataTypeAsString() == "unsigned char":
        limite = int(ve.bytes_do_vtk([[limite, limite, limite]])[0, 0])
    assert max(cor.GetTuple3(0)) <= limite + 1e-9
    assert j._atores["cheio"][0].GetProperty().GetOpacity() == pytest.approx(jve.OPACIDADE_DIAGRAMA)
    j.transparencia_diagrama.setValue(60)
    assert j._atores["cheio"][0].GetProperty().GetOpacity() == pytest.approx(0.40)
    j.transparencia_diagrama.setValue(15)
    cores = j._atores["cheio"][0].GetMapper().GetInput().GetPointData().GetScalars()
    em = 255.0 if cores.GetDataTypeAsString() == "unsigned char" else 1.0    # VE.21: cores em bytes (0–255)
    assert all(max(cores.GetTuple3(i)) / em == pytest.approx(240 / 255, abs=0.06)
               for i in range(cores.GetNumberOfTuples()))
    assert j._atores["valores"][0].n_rotulos > 0
    assert j.vista.renderer.ren.GetBackground() == pytest.approx(jve.COR_FUNDO_TQS)
    assert j.vista.cores_nomes["pilar"] == jve.CORES_TITULOS["pilar"]
    # texto: nenhum valor / todos
    j._valores_mudaram("nenhum")
    assert "valores" not in j._atores
    j._valores_mudaram("todos")
    assert j._atores["valores"][0].n_rotulos == 5
    # discretização e zoom
    j.discretizacao.setValue(8)
    assert len(j.cena.diagramas[b.id].pontos) == 9
    e0 = j.escala()
    j.zoom.setValue(200)
    assert j.escala() == pytest.approx(2 * e0)
    # botões de direção: desmarcar «Verticais» some com o pilar; marcar de novo traz de volta
    j.acoes_direcoes["Z"].setChecked(False)
    assert j.cena.diagramas == {} and j.vista.opcoes.direcoes == {"X", "Y", "outras"}
    j.acoes_direcoes["Z"].setChecked(True)
    assert b.id in j.cena.diagramas and j.vista.opcoes.direcoes is None
    # vínculos por tipo: desmarcar o engaste filtra; desligar «Vínculos» desabilita os botões de tipo
    j.acoes_apoios["engaste"].setChecked(False)
    assert "engaste" not in j.vista.opcoes.tipos_apoio
    j.acoes_camadas["apoios"].setChecked(False)
    assert not j.acoes_apoios["mola"].isEnabled()
    # deformada pelo botão: só a linha (sem o cheio), com a legenda em cm
    next(a for a in j.acoes_resultado.actions() if a.data() == "D").trigger()
    assert j.resultado.currentData() == "D"
    assert "cheio" not in j._atores and "linha" in j._atores
    # piso inicial e final que não pegam o lance: nada desenhado
    j.piso_final.setCurrentIndex(0)
    assert j.cena.diagramas == {}
    # ocultar o elemento escolhido e mostrar todos
    j.piso_final.setCurrentIndex(1)
    j.escolher(p.id)
    j.ocultar_selecionado()
    assert j.cena.diagramas == {}
    j.mostrar_todos()
    assert b.id in j.cena.diagramas


def test_medidas_em_botoes(qtbot):
    j, p, b = _janela(qtbot)
    botao = {a.data(): a for a in j.acoes_medir.actions()}
    assert set(botao) == {"Ponto único", "Distância", "Ângulo", "Inclinação"}
    botao["Distância"].trigger()
    assert j.vista.modo_medicao == "Distância" and j.acao_solido.isChecked()   # mede no modelo 3D
    # vértice a vértice ao longo da aresta do pilar: base (0, 0, 0) ao topo (0, 0, 3) → 3 m
    j.vista.registrar_ponto_medicao((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), vertice=True)
    m = j.vista.registrar_ponto_medicao((0.0, 0.0, 3.0), (1.0, 0.0, 0.0), vertice=True)
    assert m.valor()["distancia"] == pytest.approx(3.0)
    # um modo de cada vez; desmarcar conclui; Esc desmarca o botão
    botao["Ponto único"].trigger()
    assert j.vista.modo_medicao == "Ponto único" and not botao["Distância"].isChecked()
    botao["Ponto único"].trigger()
    assert j.vista.modo_medicao is None
    botao["Ângulo"].trigger()
    j._medicao_concluida()
    assert j.vista.modo_medicao is None and j.acoes_medir.checkedAction() is None


def test_molas_em_cubo_bege_translucido_como_no_tqs():
    """Pedido de 28/11/2026 10h17: nos pilares da grelha, cubos bege com transparência como no TQS (cor medida na
    captura 01, ~(205, 158, 100)); 10h33: bege mais claro e mais transparente; a vista analítica comum continua com as esferas."""
    from estructo.analitico.vista import Apoio
    from estructo_ui.vista3d import analitico as an
    cena = type("C", (), {})()
    ap = Apoio((0.0, 0.0, 0.0), "mola", "N1", "P1")        # o registro de verdade: campo novo não quebra o teste
    for k, v in {"apoios": [ap], "tracos": [], "marcas": [], "paineis": [], "triedros": [], "setas": [],
                 "diafragma": []}.items():
        setattr(cena, k, v)
    cubo = an.atores(cena, an.OpcoesVista(camadas={"apoios"}, molas_em_cubo=True))["apoios"][0]
    assert cubo.GetProperty().GetColor() == pytest.approx((235 / 255, 208 / 255, 165 / 255))
    assert cubo.GetProperty().GetOpacity() == pytest.approx(0.45)
    assert cubo.GetMapper().GetInput().GetNumberOfPoints() == 24          # cubo, não esfera
    esfera = an.atores(cena, an.OpcoesVista(camadas={"apoios"}))["apoios"][0]
    assert esfera.GetMapper().GetInput().GetNumberOfPoints() > 24


def test_diagrama_de_viga_e_laje_sempre_vertical():
    """Pedido de 28/11/2026 10h30 («as linhas no diagrama são sempre verticais», como no TQS): viga e laje crescem em
    ±Z, seja qual for o eixo local do esforço; pilar no eixo local."""
    assert ve._direcao_do_desenho("viga", (0.0, 1.0, 0.0)) == (0.0, 0.0, 1.0)
    assert ve._direcao_do_desenho("laje", (0.0, 0.3, -0.9)) == (0.0, 0.0, -1.0)
    assert ve._direcao_do_desenho("viga", (0.0, 0.0, 2.0)) == (0.0, 0.0, 1.0)
    assert ve._direcao_do_desenho("pilar", (2.0, 0.0, 0.0)) == (1.0, 0.0, 0.0)


def test_escala_de_cores_nos_diagramas(qtbot):
    """A escala das flechas também pinta os diagramas (28/11/2026): na «Cinza» as cores do cheio são cinzas
    (r = g = b) e o botão do grupo Diagrama mostra a escala escolhida; a TQS continua a padrão."""
    j, p, b = _janela(qtbot)
    assert j.escala_cores == ve.ESCALA_PADRAO and j.acao_escala_diagrama.isEnabled()
    next(a for a in j.acoes_escala.actions() if a.data() == "cinza").trigger()
    assert j.acao_escala_diagrama.text() == "Cores: Cinza"
    cheio = j._atores["cheio"][0].GetMapper().GetInput().GetPointData().GetArray("faixa")
    for k in range(cheio.GetNumberOfTuples()):
        r, g, bb = cheio.GetTuple3(k)
        assert r == pytest.approx(g) == pytest.approx(bb)


def test_envoltoria_de_deslocamentos_desenha_a_forma_de_uma_combinacao_so():
    """Correção de 05/12/2026 (barras tortas na deformada do pórtico). Oráculo: as deformadas de cada combinação,
    pedidas uma a uma (`ve.cena` com a combinação, sem envoltória). Carga em X só no 1.º metro (o deslocamento cresce
    cedo) e carga em Y na barra inteira (cresce até o topo): a de maior |u| troca ao longo do pilar, como no edifício."""
    s = _pilar_isolado()
    b = s.barras[0]
    s = ct.com_hash(replace(s, casos=(ct.CasoAnalise("X", "ELS", "teste"), ct.CasoAnalise("Y", "ELS", "teste")),
                            cargas=(ct.CargaBarra("QX", "X", b.id, (2.0, 0.0, 0.0), (), (0.0, 1.0)),
                                    ct.CargaBarra("QY", "Y", b.id, (0.0, 1.0, 0.0), ()))))
    r = cm.resolver_casos(s)
    from estructo.fundacoes.blocos import cargas as cb
    combs = [cm.CombinacaoAnalise("CX", cb.ELU, (("X", 1.0),), "teste"),
             cm.CombinacaoAnalise("CY", cb.ELU, (("Y", 1.0),), "teste")]
    uma = {c.nome: ve.cena(s, r, c, "D", divisoes=6).diagramas[b.id].pontos for c in combs}
    maximos, minimos = vg.envoltorias(combs)
    env = ve.cena(s, r, maximos, "D", divisoes=6)
    pts = env.diagramas[b.id].pontos
    # pré-condição: a combinação de maior |u| muda ao longo da barra (é o que fazia o zigue-zague)
    quem = {max(uma, key=lambda n: uma[n][i].valor) for i in range(1, len(pts))}
    assert quem == {"CX", "CY"}
    # os números não mudam: |u| da envoltória estação a estação
    for i, p in enumerate(pts):
        assert p.valor == pytest.approx(max(uma[n][i].valor for n in uma), abs=1e-15)
    # a forma é a da combinação de maior |u| (CY, no topo) em todas as estações
    assert env.deformada_de == "CY"
    linha = env.diagramas[b.id].desenho(1000.0)
    for q, p in zip(linha, uma["CY"]):
        esperado = [p.base[k] + 1000.0 * p.valor * p.direcao[k] for k in range(3)]
        assert q == pytest.approx(esperado, abs=1e-12)
    # nos mínimos, a forma da combinação de menor pico (CX)
    assert ve.cena(s, r, minimos, "D", divisoes=6).deformada_de == "CX"
    # sem envoltória nada muda: a forma é a da própria combinação
    assert ve.cena(s, r, combs[0], "D", divisoes=6).deformada_de == ""


def test_cena_fisica_so_quando_o_modelo_3d_pede(qtbot, monkeypatch):
    """VE.8b (16/12/2026): na tela (montagem da cena noutra linha), o visualizador abre sem montar a cena física: o
    1º quadro não a espera e a câmera é a de `_enquadrar_barras` (a mesma de voltar ao pórtico pela troca de modelo).
    Ligar o «Modelo 3D» começa a montagem; quando ela chega, a câmera não muda."""
    from estructo.cena3d import Cena3D
    # como na tela (MS.4): fora da tela a vista põe False na cena; aqui fica True
    monkeypatch.setattr(Cena3D, "recorte_em_segundo_plano", property(lambda _s: True, lambda _s, _v: None))
    j, _p, _b = _janela(qtbot)
    cena = j.vista.cena
    j.vista.desenhar_agora()                         # o quadro «completo» não força a montagem
    assert cena.carga_pendente() and cena._carga[0] is None and not cena.recorte_pendente()

    def camera():
        c = j.vista.renderer.ren.GetActiveCamera()
        return c.GetPosition(), c.GetFocalPoint(), c.GetViewUp()
    aberta = camera()
    j.carregar()                                     # o que a troca de modelo faz
    assert camera() == aberta
    j.acao_solido.setChecked(True)
    assert not cena.carga_sob_demanda and cena.recorte_pendente()     # o relógio da vista começa a montagem
    j.vista._concluir_recorte()                      # a cena chegou
    assert not cena.carga_pendente() and cena.por_elemento
    assert camera() == aberta


def test_transparencia_do_modelo_3d_vale_em_todo_o_deslizante(qtbot):
    """Relato do Eng. Rodrigo (19/12/2026): «a transparência parou de funcionar». O deslizante do Modelo 3D ia até 98 %
    e a cena recusa opacidade abaixo de 0,05 (`OPACIDADE_MINIMA`): de 96 a 98 % o valor dava erro e nada mudava. Em
    todo o curso do deslizante a opacidade do sólido acompanha o valor (oráculo: opacidade = 1 − valor/100)."""
    from estructo.estilo3d import OPACIDADE_MINIMA
    j, _p, _b = _janela(qtbot)
    j.acao_solido.setChecked(True)
    s = j.transparencia
    assert 1.0 - s.maximum() / 100.0 >= OPACIDADE_MINIMA - 1e-12
    for v in (s.minimum(), 50, s.maximum() - 1, s.maximum()):
        s.setValue(v)
        assert j.vista.cena.opacidade_solido == pytest.approx(1.0 - v / 100.0)


# --- VE.14: resultados guardados fora das coletas de ciclos --------------------------------------------------------
def test_modelo_resolvido_e_arvore_sem_ciclos():
    """Oráculo: o próprio coletor do Python. Soltos, o modelo resolvido (snapshot, resultados dos casos, combinações) e
    o avaliador que a janela guarda com ele saem inteiros pela contagem de referências: a coleta completa seguinte
    não acha nenhum objeto em ciclo. É o que permite congelá-los sem prender lixo (VE.14)."""
    import gc
    automatica = gc.isenabled()
    gc.collect()
    gc.disable()
    try:
        _proj, _ed, _p, _b, s, r, combs = _portico_resolvido()
        dados = (s, r, combs, [], ve.avaliador(s, r))
        del s, r, combs, _proj, _ed, _p, _b
        gc.collect()                       # o lixo da montagem (não do resultado) sai aqui
        del dados
        assert gc.collect() == 0
    finally:
        if automatica:
            gc.enable()


def test_carregar_marca_o_congelamento_so_quando_resolve(qtbot, monkeypatch):
    """VE.14: cada modelo resolvido pela janela pede o congelamento (depois da próxima coleta completa); voltar a um
    modelo já guardado não pede de novo."""
    from estructo_ui import coleta_lixo
    pedidos: list[int] = []
    monkeypatch.setattr(coleta_lixo, "congelar_resultados", lambda: pedidos.append(1) or True)
    j, _p, _b = _janela(qtbot)
    n = len(pedidos)
    assert n >= 1
    j.carregar()                           # mesmo modelo, guardado: nada novo
    assert len(pedidos) == n


def test_faixa_enxuta_menus_que_ficam_abertos_e_grupos_do_contexto(qtbot):
    """Pedido do Eng. Rodrigo (20/12/2026: «muitos botões»): filtros e camadas em menus que não fecham ao desmarcar,
    com Marcar/Desmarcar todos; Flechas só na grelha, Fundação só no pórtico com fundação; opções só com a função
    ligada; Indeformada só nos deslocamentos."""
    from PySide6.QtWidgets import QScrollArea, QToolButton
    from estructo_ui.janelas.visualizador_esforcos import MenuFixo
    j, p, b = _janela(qtbot)
    faixa = j.findChild(QScrollArea, "faixaBotoesEsforcos")
    assert len(faixa.findChildren(QToolButton)) <= 34   # eram 61, contando os das opções; SE.7c: + 2, só com a fundação
    m = j.menu_elementos.defaultAction().menu()
    assert isinstance(m, MenuFixo)
    desmarcar = next(a for a in m.actions() if a.text() == "Desmarcar todos")
    desmarcar.trigger()
    assert not any(a.isChecked() for a in [*j.acoes_tipos.values(), *j.acoes_direcoes.values()])
    next(a for a in m.actions() if a.text() == "Marcar todos").trigger()
    assert all(a.isChecked() for a in [*j.acoes_tipos.values(), *j.acoes_direcoes.values()])
    w = j._widgets_grupos
    assert w["Flechas"][0].isHidden() and w["Opções das flechas"][0].isHidden()   # pórtico
    assert j.botoes["Indeformada"].isHidden()
    j.resultado.setCurrentIndex(j.resultado.findData("D"))
    assert not j.botoes["Indeformada"].isHidden()


def test_texto_dos_valores_nao_muda_a_legenda(qtbot):
    """VE.17 (Eng. Rodrigo, 20/12/2026): aumentar o «Texto» muda os valores dos diagramas, não a legenda de cores."""
    j, p, b = _janela(qtbot)

    def tamanhos():
        j.vista.desenhar_agora()                # o tamanho sai da altura da janela, no começo do quadro (VE.32)
        barra = j._atores["legenda"][0]
        return barra.GetLabelTextProperty().GetFontSize(), barra.GetTitleTextProperty().GetFontSize()

    antes = tamanhos()
    assert antes[0] == antes[1]
    barra = j._atores["legenda"][0]
    ren = j.vista.renderer.ren
    ren.GetRenderWindow().Render()              # VE.32: a legenda desta tela segue a altura da área gráfica
    assert barra.GetMaximumHeightInPixels() == ren.GetSize()[1] and barra.GetMaximumWidthInPixels() == round(0.24 * ren.GetSize()[1])
    j.texto.setValue(20)
    assert j.texto.value() == 20 and tamanhos() == antes


@pytest.mark.parametrize("altura", [500, 900, 1600, 2400])
def test_legenda_com_dois_tercos_da_altura_da_tela(altura):
    """VE.32 (Eng. Rodrigo, 24/12/2026): a barra de cores não encolhe na tela grande; a letra e a largura crescem com ela."""
    from vtkmodules.vtkCommonCore import vtkLookupTable
    from vtkmodules.vtkRenderingCore import vtkRenderer, vtkRenderWindow
    from estructo_ui.janelas.visualizador_esforcos import ajustar_legendas, barra_de_legenda
    lut = vtkLookupTable()
    lut.SetTableRange(-1.0, 1.0)
    lut.Build()
    ren, janela = vtkRenderer(), vtkRenderWindow()
    janela.SetOffScreenRendering(1)
    janela.SetSize(2 * altura, altura)
    janela.AddRenderer(ren)
    barra = barra_de_legenda(lut, "tf·m")
    ren.AddViewProp(barra)
    ren.AddObserver("StartEvent", lambda r, _e: ajustar_legendas(r))
    janela.Render()
    ret = [0] * 4
    barra.GetScalarBarRect(ret, ren)
    assert 0.55 <= ret[3] / altura <= 0.67                       # as faixas; o título vai em cima
    letra = barra.GetLabelTextProperty().GetFontSize() * janela.GetDPI() / 72.0
    assert letra == pytest.approx(0.025 * altura, abs=1.0)
