"""LP.1b: editor de lajes protendidas do pavimento (janela, Criar RPU, Inserir RTE, consistência, desfazer)."""
from __future__ import annotations

import math

import pytest
from PySide6.QtCore import QPointF, Qt

from estructo.modelo import protensao_lajes as pl


@pytest.fixture
def editor(qtbot):
    from tools.exemplo_3d import projeto_exemplo
    from estructo_ui.janelas.lajes_protendidas import JanelaLajesProtendidas
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes)
    pav.protendido = True
    j = JanelaLajesProtendidas(proj, ed, pav.id)
    qtbot.addWidget(j)
    j.show()
    qtbot.waitExposed(j)
    return j


def _clicar(qtbot, area, x, y, botao=Qt.MouseButton.LeftButton):
    qtbot.mouseClick(area.canvas.viewport(), botao, pos=area.para_tela(x, y).toPoint())


def test_abas_do_eaglpro_e_modo_planta(editor):
    assert [editor.faixa.tabText(i) for i in range(editor.faixa.count())] == ["Geral", "Planta", "Elevação", "Perfil", "Cabos"]
    assert editor.faixa.tabText(editor.faixa.currentIndex()) == "Planta"
    assert editor.botoes["criar_rpu"].isEnabled() and editor.botoes["gerar_cabos"].isEnabled()   # LP.5
    assert editor.botoes["inserir_cabo"].isEnabled() and editor.botoes["vista_espacial"].isEnabled()   # LP.5b, LP.8


def test_criar_rpu_pelos_pontos_com_os_dados_da_proxima_e_desfazer(editor, qtbot):
    """Dados da próxima RPU (largura 300 cm, alinhada à esquerda) → clique em 2 pontos e Enter: a RPU nasce no
    pavimento com esses dados e a linha clicada; Ctrl+Z tira."""
    pav = editor.pavimento
    x0, y0, x1, y1 = (min(p[0] for la in pav.lajes for p in la.contorno), min(p[1] for la in pav.lajes for p in la.contorno),
                      max(p[0] for la in pav.lajes for p in la.contorno), max(p[1] for la in pav.lajes for p in la.contorno))
    editor.proxima.largura, editor.proxima.alinhamento = 3.0, "Esquerda"
    editor.area.definir_snaps(set())               # sem capturas: o ponto clicado vai ao centímetro
    editor.criar_rpu()
    a = (round(x0 + 1.0, 2), round((y0 + y1) / 2, 2))
    b = (round(x1 - 1.0, 2), a[1])
    _clicar(qtbot, editor.area, *a)
    _clicar(qtbot, editor.area, *b)
    qtbot.keyClick(editor.area, Qt.Key.Key_Return)
    assert len(pav.rpus) == 1
    r = pav.rpus[0]
    assert r.nome == "RPU 1" and r.largura == 3.0 and r.alinhamento == "Esquerda"
    px = 1.5 / editor.area._escala + 0.01          # um pixel e meio da tela, mais o centímetro do ponto
    assert r.pontos[0] == pytest.approx(a, abs=px) and r.pontos[1] == pytest.approx(b, abs=px)
    assert editor.proxima.nome == "RPU 2"
    editor.desfazer()
    assert pav.rpus == []


def test_rte_pelo_contorno_da_rpu_e_consistencia(editor, qtbot):
    """«C» e um clique na RPU: RTE com o contorno dela e 100 %. Consistência limpa; a divisão em 60 % acusa erro."""
    pav = editor.pavimento
    la = pav.lajes[0]
    xs, ys = [p[0] for p in la.contorno], [p[1] for p in la.contorno]
    meio_y = (min(ys) + max(ys)) / 2
    assert editor.criar_rpu_com([(min(xs) + 0.5, meio_y), (max(xs) - 0.5, meio_y)])
    r = pav.rpus[0]
    editor.inserir_rte()
    qtbot.keyClick(editor.area, Qt.Key.Key_C)
    _clicar(qtbot, editor.area, (min(xs) + max(xs)) / 2, meio_y)
    assert len(pav.rtes) == 1 and pav.rtes[0].divisao == {r.id: 100.0}
    assert editor.consistencia() == []
    assert "000 aviso(s) / 000 erro(s)" in editor.rodape.text()
    editor._executar_dif(__import__("estructo.modelo.comandos", fromlist=["x"]).alterar(
        editor.edificio, pav.rtes[0].id, divisao={r.id: 60.0}))
    assert [g for g, _, _ in editor.consistencia()] == ["erro"]
    assert editor.mensagens.count() == 1


def test_dialogo_dados_rpu_devolve_unidades_internas(editor):
    d = editor.dados_rpu()
    d.largura.setValue(250.0)
    d.bordas["borda_direita"].buttons()[1].setChecked(True)
    v = d.valores()
    assert v["largura"] == pytest.approx(2.5) and v["borda_direita"] == "Inteiro"
    assert v["cobrimento_superior"] == pytest.approx(0.035) and v["perda_estimada"] == pytest.approx(0.15)
    d.accept()
    assert editor.proxima.largura == pytest.approx(2.5)


def test_abre_pela_janela_principal_no_pavimento_atual(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    from tools.exemplo_3d import projeto_exemplo
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(projeto_exemplo())
    ed = j._edificio_de_trabalho()
    pav = next(p for p in ed.pavimentos if p.lajes)
    j.pavimento_atual = pav.id
    editor = j.abrir_lajes_protendidas()
    assert editor is not None and editor.pavimento is pav
    assert editor.criar_rpu_com([pav.lajes[0].contorno[0], pav.lajes[0].contorno[1]])
    pilha = j.pilha_da_chave((ed.id, pav.id))
    assert pilha.canUndo()                     # pela pilha do projeto, a do pavimento do editor
    pilha.undo()
    assert pav.rpus == []
    editor.close()


def test_planta_de_referencia_igual_a_do_editor_de_armaduras_de_lajes(editor):
    """O fundo é o documento da planta das lajes (forma das vigas e pilares e nome das lajes), nos níveis do editor
    de armaduras de lajes, sem armaduras."""
    from estructo.aplicacoes import laje_desenho as ld
    doc = editor.area.doc
    assert doc.aplicacao["tipo"] == ld.TIPO
    niveis = {o.nivel for o in doc.objetos}
    assert {ld.N_FORMA, ld.N_PILAR, ld.N_NOME} <= niveis and ld.N_FERRO not in niveis
    nomes = {o.anotacao.texto for o in doc.objetos if o.nivel == ld.N_NOME}
    assert {la.nome for la in editor.pavimento.lajes} <= nomes


def _rpu_no_meio(editor, direcao="Principal"):
    pav = editor.pavimento
    la = pav.lajes[0]
    xs, ys = [p[0] for p in la.contorno], [p[1] for p in la.contorno]
    my = round((min(ys) + max(ys)) / 2, 2)
    editor.escolher_direcao(direcao)
    editor.proxima.largura, editor.proxima.alinhamento = 2.0, "Central"
    assert editor.criar_rpu_com([(round(min(xs) + 0.5, 2), my), (round(max(xs) - 0.5, 2), my)])
    return pav.rpus[-1]


def test_rpus_por_direcao_independentes(editor):
    """Rodrigo, 05/12/2026: RPUs lançadas por direção, uma de cada vez, de forma independente."""
    a = _rpu_no_meio(editor, "Principal")
    assert a.direcao == "Principal" and editor.area.rpus_visiveis() == [a]
    b = _rpu_no_meio(editor, "Secundária")
    assert b.direcao == "Secundária" and editor.area.rpus_visiveis() == [b]
    assert editor.area.selecionada is b
    editor.escolher_direcao("Principal")
    assert editor.area.rpus_visiveis() == [a] and editor.area.selecionada is None
    assert editor.botoes["direcao_principal"].isChecked() and not editor.botoes["direcao_secundaria"].isChecked()


def test_grips_de_comprimento_desvio_e_largura(editor, qtbot):
    """Rodrigo, 05/12/2026: a RPU escolhida mostra grips para o comprimento e a largura; os pontos intermediários
    (desvios) também se movem."""
    editor.area.definir_snaps(set())
    r = _rpu_no_meio(editor)
    (x0, y), (x1, _) = r.pontos
    editor.area.selecionada = r
    tipos = {t for _p, t, _i in editor.area.grips(r)}
    assert tipos == {"ponta", "largura"}
    # comprimento: a ponta final anda na direção do trecho, mesmo puxada para fora dele
    vp = editor.area.canvas.viewport()
    qtbot.mousePress(vp, Qt.MouseButton.LeftButton, pos=editor.area.para_tela(x1, y).toPoint())
    qtbot.mouseMove(vp, pos=editor.area.para_tela(x1 - 1.0, y + 0.4).toPoint())
    qtbot.mouseRelease(vp, Qt.MouseButton.LeftButton, pos=editor.area.para_tela(x1 - 1.0, y + 0.4).toPoint())
    r = editor.pavimento.rpus[-1]
    assert r.pontos[1] == pytest.approx((x1 - 1.0, y), abs=1.5 / editor.area._escala + 0.01)
    # largura (central): o grip de cima puxado 0,5 m para fora → 2,0 + 2·0,5 = 3,0 m
    editor.area.selecionada = r
    (gx, gy), _t, _i = next(g for g in editor.area.grips(r) if g[1] == "largura" and g[2] == 1)
    assert gy == pytest.approx(y + 1.0)
    qtbot.mousePress(vp, Qt.MouseButton.LeftButton, pos=editor.area.para_tela(gx, gy).toPoint())
    qtbot.mouseMove(vp, pos=editor.area.para_tela(gx, gy + 0.5).toPoint())
    qtbot.mouseRelease(vp, Qt.MouseButton.LeftButton, pos=editor.area.para_tela(gx, gy + 0.5).toPoint())
    r = editor.pavimento.rpus[-1]
    assert r.largura == pytest.approx(3.0, abs=3.0 / editor.area._escala + 0.01)
    editor.desfazer()
    assert editor.pavimento.rpus[-1].largura == pytest.approx(2.0)


def test_desvio_da_rpu_pelo_grip(editor):
    """RPU com 3 pontos: o do meio é desvio e anda para o ponto levado."""
    r = _rpu_no_meio(editor)
    (x0, y), (x1, _) = r.pontos
    assert editor.criar_rpu_com([(x0, y), ((x0 + x1) / 2, y + 1.0), (x1, y)])
    r = editor.pavimento.rpus[-1]
    assert [t for _p, t, _i in editor.area.grips(r)][:3] == ["ponta", "desvio", "ponta"]
    campos = editor.area.campos_do_grip(r, "desvio", 1, ((x0 + x1) / 2, y - 0.5))
    assert campos["pontos"][1] == pytest.approx(((x0 + x1) / 2, y - 0.5))


def test_ponto_da_rpu_com_captura_na_forma(editor, qtbot):
    """Com as capturas ligadas, o clique perto do canto de um pilar vai ao canto (capturas do editor de armaduras)."""
    from estructo.aplicacoes import laje_desenho as ld
    editor.area.definir_snaps({"Extremidade"})
    pilar = next(o for o in editor.area.doc.objetos if o.nivel == ld.N_PILAR and o.primitiva is not None)
    canto = tuple(pilar.primitiva.pontos[0])
    editor.criar_rpu()
    alvo = editor.area.para_tela(*canto)
    vp = editor.area.canvas.viewport()
    qtbot.mouseMove(vp, pos=(alvo + __import__("PySide6.QtCore", fromlist=["x"]).QPointF(3, 2)).toPoint())
    qtbot.mouseClick(vp, Qt.MouseButton.LeftButton, pos=(alvo + __import__("PySide6.QtCore", fromlist=["x"]).QPointF(3, 2)).toPoint())
    assert editor.area.pontos[-1] == pytest.approx(canto, abs=1e-6)


def test_renumerar_rpus_como_as_vigas_do_modelador(editor):
    """Horizontais de cima para baixo (esquerda → direita), depois verticais da esquerda para a direita, nas duas
    direções juntas; Ctrl+Z desfaz. Oráculo à mão: lançadas na ordem A (horizontal embaixo), B (vertical à direita),
    C (horizontal em cima), D (vertical à esquerda) → C = RPU 1, A = RPU 2, D = RPU 3, B = RPU 4."""
    pav = editor.pavimento
    editor.escolher_direcao("Principal")
    editor.criar_rpu_com([(1.0, 2.0), (8.0, 2.0)])                 # A
    editor.escolher_direcao("Secundária")
    editor.criar_rpu_com([(9.0, 1.0), (9.0, 9.0)])                 # B
    editor.escolher_direcao("Principal")
    editor.criar_rpu_com([(1.0, 8.0), (8.0, 8.0)])                 # C
    editor.escolher_direcao("Secundária")
    editor.criar_rpu_com([(2.0, 1.0), (2.0, 9.0)])                 # D
    a, b, c, d = pav.rpus
    editor.area.selecionada = None
    assert editor.renumerar()
    assert (c.nome, a.nome, d.nome, b.nome) == ("RPU 1", "RPU 2", "RPU 3", "RPU 4")
    assert not editor.renumerar()                                  # já na ordem
    editor.desfazer()
    assert (a.nome, b.nome, c.nome, d.nome) == ("RPU 1", "RPU 2", "RPU 3", "RPU 4")


def test_diagramas_em_planta_pela_direcao_ativa(editor):
    """LP.2: Geral › Visualizar › Diagramas mostra os momentos por metro das barras de laje da grelha na direção
    ativa, no padrão do editor de armaduras de lajes (`lajes.visualizar.diagramas`: mesmos trechos, valores e cores;
    escolha do Eng. Rodrigo de 06/12/2026 01h20 UTC), sem os valores 0,00 e com o texto afastado da linha.
    Principal = barras em x (texto horizontal), Secundária = barras em y (texto vertical); desligar apaga."""
    import math

    from estructo.lajes import visualizar as lv
    from estructo_ui.janelas.faixas_lajes import _m, _um
    assert editor.botoes["ver_diagramas"].isEnabled() and "maximo_minimo" not in editor.botoes
    editor.alternar_diagramas()
    assert editor.area.sobreposicao_ativa("diagramas") and editor.botoes["ver_diagramas"].isChecked()
    ids = [la.id for la in editor.pavimento.lajes]
    for direcao, eixo, ang in ((pl.DIRECOES[0], "x", 0.0), (pl.DIRECOES[1], "y", math.pi / 2)):
        editor.escolher_direcao(direcao)
        ref = lv.diagramas(editor.grelha(), ids, eixo, _m, _um())          # o padrão do editor de armaduras
        s = lv.diagramas(editor.grelha(), ids, eixo, _m, _um(), False, omitir_zero=True)
        assert s.linhas == ref.linhas
        assert {c for _p, c in s.linhas} == {lv.COR_POSITIVO, lv.COR_NEGATIVO}
        # os mesmos valores, menos os que arredondam a 0,00 (não escritos no editor de protendidas)
        assert [t[0] for t in s.textos] == [t[0] for t in ref.textos
                                            if t[0].removeprefix("-")[:4] != "0,00"] and s.textos
        assert len(s.textos) < len(ref.textos)          # no exemplo há valores nulos: o filtro age
        for _texto, _p, a, _h, cor in s.textos:
            assert cor == lv.COR_TEXTO and a == pytest.approx(ang)
        # texto afastado da linha da barra (regra de 22/11/2026), para cima da leitura: +y nas barras em x, −x em y
        a = lv.diagramas(editor.grelha(), ids, eixo, _m, _um(), afastamento=0.05)
        dx, dy = (0.0, 0.05) if eixo == "x" else (-0.05, 0.0)
        assert [c for t in a.textos for c in t[1]] == pytest.approx(
            [c for t in ref.textos for c in (t[1][0] + dx, t[1][1] + dy)])
        assert "ciano positivo, vermelho negativo" in editor.rodape.text()
        assert f"barras em {eixo}" in editor.rodape.text()
    editor.alternar_diagramas()
    assert not editor.area.sobreposicao_ativa("diagramas") and not editor.botoes["ver_diagramas"].isChecked()


def test_rpu_selecionada_com_brilho_branco_no_contorno(editor):
    """A RPU escolhida fica na cor dela (verde, recém-lançada) e ganha um brilho branco, mais largo, por baixo do contorno (Eng.
    Rodrigo, 06/12/2026 01h20 UTC: o ciano da seleção se confundia com o positivo dos diagramas)."""
    from estructo_ui.janelas import lajes_protendidas as jl
    pav = editor.pavimento
    la = pav.lajes[0]
    xs, ys = [p[0] for p in la.contorno], [p[1] for p in la.contorno]
    meio_y = (min(ys) + max(ys)) / 2
    assert editor.criar_rpu_com([(min(xs) + 0.5, meio_y), (max(xs) - 0.5, meio_y)])
    r = pav.rpus[0]
    sobre = jl.Sobreposicao()
    editor.area._rpu(sobre, r, False)
    assert all(len(l) == 2 and l[1] == jl.VERDE_RPU for l in sobre.linhas)
    sel = jl.Sobreposicao()
    editor.area._rpu(sel, r, True)
    brilho = [l for l in sel.linhas if len(l) == 3]
    contorno = pl.contorno(r)
    assert brilho == [(list(contorno) + [contorno[0]], jl.BRILHO, jl.LARGURA_BRILHO_PX)]
    assert sel.linhas[0] == brilho[0]                    # por baixo: desenhado antes do contorno
    assert [l for l in sel.linhas if len(l) == 2] == sobre.linhas


def test_modo_elevacao_da_rpu(editor, qtbot):
    """LP.3a: Geral › Modo › Elevação mostra a RPU escolhida sobre o diagrama extraído da grelha (todas as
    combinações na lista, a quase permanente de saída), o perfil parabólico, o painel e os avisos do número de cabos
    como o EAGLPRO; o número de cabos é o de `lajes.elevacao_rpu` com as combinações quase permanentes."""
    from estructo.lajes import elevacao_rpu as el
    from estructo.lajes import esforcos_rpu as er
    assert editor.botoes["modo_elevacao"].isEnabled() and editor.botoes["detalhar_rpu"].isEnabled()
    assert editor.botoes["parabola"].isEnabled()             # LP.3c: comandos do perfil ligados
    r = _rpu_no_meio(editor)
    editor.area.selecionada = r
    assert editor.modo_elevacao()
    assert editor.pilha.currentWidget() is editor.elevacao
    assert editor.faixa.tabText(editor.faixa.currentIndex()) == "Elevação"
    g = editor.grelha()
    nomes = [c.nome for c in g.combinacoes]
    # LP.4b: depois das da grelha, as especiais; sem hiperestático calculado, só a ATOPRO (o peso próprio no ato)
    assert [editor.combinacao.itemText(i) for i in range(editor.combinacao.count())] == [*nomes, "ATOPRO"]
    assert editor.combinacao.currentText() == "QP1"
    env = er.envoltoria_da_rpu(g, editor.pavimento, r, finalidade=None)
    det = editor.criterios_detalhamento(editor.criterios_protensao())     # LP.3c: traçado pelos critérios
    ref = el.da_envoltoria(r, editor.pavimento, er.envoltoria_da_rpu(g, editor.pavimento, r,
                                                                      finalidade="quase permanente"), env,
                           detalhamento=det, apoios=editor.apoios_do_perfil(r, det, env.s[0]))
    ev = editor.elevacao.ev
    assert (ev.n_adotado, ev.n_esforcos, [(p.tipo, p.s) for p in ev.pontos]) == (
        ref.n_adotado, ref.n_esforcos, [(p.tipo, p.s) for p in ref.pontos])
    assert ev.h == pytest.approx(0.10) and ev.n_adotado >= 1
    assert editor.mensagens.item(0).text().startswith("*** Aviso: Número de cabos pré-dimensionados")
    assert editor.elevacao.momentos() == pytest.approx(env.por_metro(nomes.index("QP1")))
    k = nomes.index("QP1")
    assert editor.elevacao.picos() == (pytest.approx([v[k] for v in env.pico_max]),
                                       pytest.approx([v[k] for v in env.pico_min]))
    linhas = editor.elevacao.linhas_do_painel()
    assert linhas[0] == "Combinação: QP1" and f"Cabos      = {ev.n_adotado}" in linhas
    editor.combinacao.setCurrentIndex(0)
    assert editor.elevacao.momentos() == pytest.approx(env.por_metro(0))
    editor.elevacao.grab()                                        # desenha sem erro
    editor.modo_planta()
    assert editor.pilha.currentWidget() is editor.area and editor.botoes["modo_planta"].isChecked()


def test_rpu_verde_ao_lancar_e_azul_depois_de_editada(editor, qtbot):
    """Como o EAGLPRO (Eng. Rodrigo, 06/12/2026 21h05 UTC): a RPU nasce verde; o duplo clique abre a elevação dela e,
    de volta à planta, ela fica azul (editada). Ctrl+Z desfaz a marca; a assinatura do «Detalhar todas» não muda."""
    from estructo.lajes import detalhar_rpus as dr
    from estructo_ui.janelas import lajes_protendidas as jl

    def cor(r):
        sobre = jl.Sobreposicao()
        editor.area._rpu(sobre, r, False)
        return {l[1] for l in sobre.linhas}

    r = _rpu_no_meio(editor)
    assert not pl.rpu_editada(r) and cor(r) == {jl.VERDE_RPU}
    antes = dr.assinatura(r)
    editor.area.alterarPedido.emit(r)                              # o duplo clique na RPU
    assert editor.pilha.currentWidget() is editor.elevacao and editor.rpu_elevacao is r
    assert not r.editada                                           # só ao sair da elevação
    editor.modo_planta()
    r = next(x for x in editor.pavimento.rpus if x.id == r.id)
    assert r.editada and pl.rpu_editada(r) and cor(r) == {jl.AZUL}
    assert dr.assinatura(r) == antes
    editor.desfazer()
    r = next(x for x in editor.pavimento.rpus if x.id == r.id)
    assert not r.editada and cor(r) == {jl.VERDE_RPU}
    # perfil editado ou «Detalhar todas» também contam como editada
    assert pl.rpu_editada(pl.RegiaoProtensaoUniforme(perfil=[(0.0, 5.0, 0.0)]))
    assert pl.rpu_editada(pl.RegiaoProtensaoUniforme(detalhe={"assinatura": "x"}))


def test_detalhar_outra_rpu_pelo_clique_na_planta(editor, qtbot):
    """«Detalhar outra RPU»: volta à planta e o clique numa RPU abre a elevação dela; sem RPU, fica na planta."""
    assert not editor.modo_elevacao() and editor.pilha.currentWidget() is editor.area
    assert "Não há RPU" in editor.rodape.text()
    r = _rpu_no_meio(editor)
    editor.detalhar_outra_rpu()
    assert editor.pilha.currentWidget() is editor.area and "clique na RPU" in editor.rodape.text()
    meio = r.pontos[0][0] + 1.0, r.pontos[0][1]
    _clicar(qtbot, editor.area, *meio)
    assert editor.pilha.currentWidget() is editor.elevacao and editor.rpu_elevacao is r


def test_arrastar_ponto_do_cabo_refaz_o_mcab(editor, qtbot):
    """Rodrigo, 06/12/2026: mudar a excentricidade do cabo muda na hora o diagrama do cabo (Mcab)."""
    r = _rpu_no_meio(editor)
    editor.area.selecionada = r
    assert editor.modo_elevacao()
    v = editor.elevacao
    v.resize(1400, 700)
    ev = v.ev
    k = next(i for i, p in enumerate(ev.cabo.elevacao) if 0 < i < len(ev.cabo.elevacao) - 1)
    pt = ev.cabo.elevacao[k]
    s = pt.x / 100.0
    antes = ev.mcab_do_cabo(s)
    q = v.quadros()["perfil"]
    _b, _a, _h, py = v._geometria_perfil(q)
    de = QPointF(v.x_de(s, q), py(pt.z)).toPoint()
    assert v.ponto_no_pixel(QPointF(de)) == k
    qtbot.mousePress(v, Qt.MouseButton.LeftButton, pos=de)
    qtbot.mouseMove(v, pos=de + __import__("PySide6.QtCore", fromlist=["QPoint"]).QPoint(0, -12))
    qtbot.mouseRelease(v, Qt.MouseButton.LeftButton)
    assert ev.cabo.elevacao[k].z != pytest.approx(pt.z)
    assert ev.mcab_do_cabo(s) != pytest.approx(antes)
    assert "Mcab refeito" in editor.rodape.text()


def test_dados_da_secao_no_modo_elevacao(editor, qtbot):
    """Botão «Dados da seção» (Rodrigo, 06/12/2026): sem RPU detalhada não abre; com ela, lista os trechos de seção e
    mostra as propriedades por metro da laje de 10 cm do exemplo (A = 1000 cm²/m, ycg = 5 cm, I = 100·10³/12)."""
    assert editor.botoes["dados_secao"].isEnabled()
    assert editor.dialogo_secao() is None
    r = _rpu_no_meio(editor)
    editor.area.selecionada = r
    assert editor.modo_elevacao()
    d = editor.dialogo_secao()
    qtbot.addWidget(d)
    assert d.trecho.count() == len(editor.elevacao.ev.trechos_de_secao()) >= 1
    assert d.campos["area"].text() == "1000,00" and d.campos["ycg"].text() == "5,0"
    assert d.campos["inercia"].text() == "8333" and d.campos["largura"].text() == "200"
    d.grab()


def test_modo_tensoes_da_elevacao(editor, qtbot):
    """LP.3b: Elevação › Visualizar › Tensões troca o diagrama de momentos pelas tensões nas fibras (as de
    `ElevacaoRpu.tensoes` com o momento médio da combinação), com os limites da finalidade (D-1154) e o aviso dos
    limites excedidos; Esforços volta aos momentos."""
    from estructo.lajes import elevacao_rpu as el
    r = _rpu_no_meio(editor)
    editor.area.selecionada = r
    assert editor.botoes["elev_tensoes"].isEnabled()
    assert editor.modo_diagrama("tensoes")
    v = editor.elevacao
    assert v.modo == "tensoes" and editor.botoes["elev_tensoes"].isChecked()
    assert not editor.botoes["elev_esforcos"].isChecked()
    assert set(v.quadros()) == {"sup", "perfil", "inf", "valores", "painel"}
    assert v.fck == pytest.approx(editor.edificio.fck_do_pavimento(editor.pavimento))
    assert v.finalidade() == "quase permanente"
    assert v.limites() == el.limites_de_tensao("quase permanente", v.fck)
    # critérios configuráveis (Central, «lajes_prot_*»): sobrescrita no edifício muda o limite da combinação
    from estructo.modelo import Criterio
    editor.projeto.criterios = list(getattr(editor.projeto, "criterios", ()) or ()) + [
        Criterio("lajes_prot_tracao_qp", 1.0, "edifício", editor.edificio.id)]
    assert editor.criterios_protensao()["tracao_qp"] == 1.0
    editor.mostrar_elevacao(r)
    assert v.limites() == pytest.approx((0.6 * v.fck, el.fctk_inf(v.fck)))
    sup, inf = v.tensoes()
    s, m = v.env.s, v.momentos_de_projeto()
    mx, mn = v.picos()
    assert m == pytest.approx(el.momentos_de_projeto(v.momentos(), mx, mn, "Máximo", "Médio"))
    # D-1510: a tensão usa a força do cabo NO PONTO (P∞(x)), como o TQS
    from estructo.lajes import detalhar_rpus as dt
    px = dt.forca_no_ponto(v.ev, dt.forcas_da_combinacao(v.ev, r, v.finalidade(), v.criterios), s[3])
    assert (sup[3], inf[3]) == pytest.approx(v.ev.tensoes(s[3], m[3], px))
    pa = [v.ev.tensao_media(x, v.forca_no_ponto(x)) for x in s]          # painel: P(x)/S varia ao longo da RPU
    from estructo_ui.janelas.elevacao_rpu import _fmt
    assert min(pa) < max(pa)
    assert f" Mínima = {_fmt(min(pa))} MPa" in v.linhas_do_painel()
    assert f" Máxima = {_fmt(max(pa))} MPa" in v.linhas_do_painel()
    textos = [editor.mensagens.item(i).text() for i in range(editor.mensagens.count())]
    assert ("*** Aviso: limite(s) de tensões excedido(s) na combinação QP1." in textos) == v.excedidos()
    assert any(l.startswith("Tensões: (+) tração") for l in v.linhas_do_painel())
    v.grab()
    assert editor.modo_diagrama("esforcos") and v.modo == "esforcos" and "momentos" in v.quadros()


def test_modo_perdas_da_elevacao(editor, qtbot):
    """LP.3b: Elevação › Visualizar › Perdas mostra a força ao longo da RPU (atrito, t = 0, t = ∞) de
    `elevacao_rpu.perdas_da_rpu` com os critérios da Central (μ, k, acomodação, Ep) e o alongamento."""
    from estructo.lajes import elevacao_rpu as el
    r = _rpu_no_meio(editor)
    editor.area.selecionada = r
    assert editor.botoes["elev_perdas"].isEnabled() and editor.modo_diagrama("perdas")
    v = editor.elevacao
    assert v.modo == "perdas" and editor.botoes["elev_perdas"].isChecked()
    c = editor.criterios_protensao()
    pr = v.perdas()
    ref = el.perdas_da_rpu(v.ev, r, c["mu"], c["k"], c["acomodacao"], c["ep"])
    assert pr.p_t0 == pytest.approx(ref.p_t0) and pr.alongamentos == pytest.approx(ref.alongamentos)
    # D-1271: diferidas = a perda estimada sobre a força de t = 0, ponto a ponto (a listagem de perdas do TQS), e o Pinf
    # da elevação = (1 − perda) × a maior força de t = 0 (o «Pinf» do painel do EAGLPRO)
    assert pr.p_inf == pytest.approx([p * (1.0 - r.perda_estimada) for p in pr.p_t0])
    assert max(pr.p_inf) == pytest.approx(v.ev.n_adotado * v.ev.pinf)
    assert any(l.startswith("C. atrito  = 0,08") for l in v.linhas_do_painel())
    v.grab()


def test_modo_armaduras_da_elevacao(editor, qtbot):
    """LP.3b2: Elevação › Visualizar › Armaduras mostra a passiva por metro nas fibras pela envoltória das combinações
    de ELU (momentos de projeto), a de `elevacao_rpu.armaduras_da_rpu` com os critérios da Central (cobrimentos e fyk
    da passiva), e o painel como o do EAGLPRO (γ do hiperestático, «c Pass.», feixes, Pinf)."""
    from estructo.lajes import elevacao_rpu as el
    r = _rpu_no_meio(editor)
    editor.area.selecionada = r
    assert editor.botoes["elev_armaduras"].isEnabled() and editor.modo_diagrama("armaduras")
    v = editor.elevacao
    assert v.modo == "armaduras" and editor.botoes["elev_armaduras"].isChecked()
    assert not editor.combinacao.isEnabled()                    # usa a envoltória de ELU, não a combinação da lista
    assert set(v.quadros()) == {"sup", "perfil", "inf", "valores", "painel"}
    elu = [k for k, f in enumerate(v.finalidades) if f == "ELU"]
    assert elu
    mx, mn = v.envoltoria_de_projeto("ELU")
    m0 = el.momentos_de_projeto(v.env.por_metro(elu[0]), [x[elu[0]] for x in v.env.pico_max],
                                [x[elu[0]] for x in v.env.pico_min])
    assert all(a >= b - 1e-9 for a, b in zip(mx, m0)) and all(a <= b + 1e-9 for a, b in zip(mn, m0))
    c = editor.criterios_protensao()
    assert (c["c_passiva_sup"], c["c_passiva_inf"], c["fyk_passiva"]) == (3.5, 3.5, 500.0)
    arm = v.armaduras()
    ref = el.armaduras_da_rpu(v.ev, r, mx, mn, v.fck)
    assert arm.as_inf == pytest.approx(ref.as_inf) and arm.as_min_sup == pytest.approx(ref.as_min_sup)
    assert v.armaduras() is arm                                  # guardado entre os desenhos
    linhas = v.linhas_do_painel()
    assert any(l.startswith("c Pass. Sup.= 3,5 cm") for l in linhas)
    assert any(l.startswith("GamaH (des.)= 1,2") for l in linhas)
    textos = [editor.mensagens.item(i).text() for i in range(editor.mensagens.count())]
    assert any(t_.startswith("Modo de visualização: Armaduras (envoltória ELU") for t_ in textos)
    v.grab()


def test_modo_fissuracao_da_elevacao(editor, qtbot):
    """LP.3b2: Elevação › Visualizar › Fissuração mostra wk (mm) nas fibras pela envoltória frequente com a passiva do
    ELU (`elevacao_rpu.fissuracao_da_rpu`), limite wk = 0,20 mm e ηb = 1,5 dos critérios; aviso se passar do limite."""
    from estructo.lajes import elevacao_rpu as el
    r = _rpu_no_meio(editor)
    editor.area.selecionada = r
    assert editor.botoes["elev_fissuracao"].isEnabled() and editor.modo_diagrama("fissuracao")
    v = editor.elevacao
    assert v.modo == "fissuracao" and editor.botoes["elev_fissuracao"].isChecked()
    f = v.fissuracao()
    assert f is not None and f.lim == pytest.approx(0.20)
    mx, mn = v.envoltoria_de_projeto("frequente")
    lim_t = el.limites_de_tensao("frequente", v.fck)[1]
    a = el.fissuracao_da_rpu(v.ev, mx, v.armaduras(), v.fck, lim_t)
    assert f.wk_inf == pytest.approx([max(x, y) for x, y in zip(a.wk_inf, el.fissuracao_da_rpu(
        v.ev, mn, v.armaduras(), v.fck, lim_t).wk_inf)])
    textos = [editor.mensagens.item(i).text() for i in range(editor.mensagens.count())]
    assert any("abertura de fissuras acima" in t_ for t_ in textos) == (max(f.wk_sup + f.wk_inf) > 0.20 + 1e-9)
    assert any(l.startswith("wk lim     = 0,20 mm") for l in v.linhas_do_painel())
    v.grab()


def test_comandos_do_perfil_gravam_na_rpu_com_desfazer(editor, monkeypatch):
    """LP.3c: cada comando do grupo «Perfil do cabo» grava o perfil na RPU (comando de domínio): a elevação passa a
    usar o gravado; Ctrl+Z volta; «Recalcular perfil» apaga o gravado e refaz pelos critérios. Nova RPU sai com
    2 cordoalhas por cabo (padrão do TQS, critério lajes_prot_cordoalhas_por_cabo)."""
    r = _rpu_no_meio(editor)
    assert r.cordoalhas_por_cabo == 2
    editor.area.selecionada = r
    assert editor.modo_elevacao()
    ev = editor.elevacao.ev
    x = round(ev.comprimento / 3.0, 2)
    monkeypatch.setattr(editor, "_pedir", lambda *_a, **_k: [x, -0.5])     # laje de 10 cm: e máx = 0,715 cm
    editor.excentricidade_ponto()
    assert r.perfil and any(abs(p[0] - 100.0 * x) < 1e-6 for p in r.perfil)
    assert editor.elevacao.ev.excentricidade(x) == pytest.approx(-0.005, abs=1e-6)
    assert any("Perfil editado" in a for a in editor.elevacao.ev.avisos)
    editor.desfazer()
    assert r.perfil == [] and not any(abs(p.x - 100.0 * x) < 1e-6 for p in editor.elevacao.ev.cabo.elevacao)
    editor.refazer()
    assert r.perfil
    # parábola e apagar precisam de um ponto escolhido
    editor.elevacao._ponto_ativo = None
    editor._no_ponto("parabola")
    assert "Clique num ponto" in editor.rodape.text()
    editor.elevacao._ponto_ativo = 1
    n = len(r.perfil)
    editor._no_ponto("apagar")
    assert len(r.perfil) == n - 1
    editor.recalcular_perfil()
    assert r.perfil == []


def test_perfil_pelos_apoios_da_projecao_dos_pilares(editor):
    """Com o critério padrão «Projeção dos pilares», a RPU no meio da laje (sem pilar na faixa) tem só as pontas e um
    ponto baixo; com a RPU em y = 4,5 de 2 m (faixa y ∈ [3,5; 5,5] sobre P5–P8 do exemplo), os pilares internos P6 e
    P7 viram apoios (as vigas V5 e V6 atravessadas no mesmo lugar juntam-se a eles)."""
    editor.escolher_direcao("Principal")
    editor.proxima.largura, editor.proxima.alinhamento = 2.0, "Central"
    assert editor.criar_rpu_com([(-0.05, 4.5), (14.05, 4.5)])
    r = editor.pavimento.rpus[-1]
    editor.area.selecionada = r
    assert editor.modo_elevacao()
    tipos = [p.tipo for p in editor.elevacao.ev.pontos]
    assert tipos.count("apoio") == 2
    apoios = [p.s for p in editor.elevacao.ev.pontos if p.tipo == "apoio"]
    assert apoios == pytest.approx([4.55, 9.55], abs=0.06)       # P6 em x = 4,5 e P7 em x = 9,5 (s = x + 0,05)


def test_detalhar_todas_pela_janela_com_relatorio_e_desfazer(editor, qtbot):
    """LP.3c2: Planta › Detalhar todas abre a janela com as 3 opções do TQS (padrão «Apenas as alteradas») e grava o
    detalhamento em todas as RPUs num comando só (um Ctrl+Z desfaz); o relatório geral cita cada RPU."""
    from estructo.lajes import detalhar_rpus as dt
    from estructo_ui.janelas.lajes_protendidas_dialogos import DialogoDetalharTodas, DialogoRelatorio
    assert editor.botoes["detalhar_todas"].isEnabled()
    r1 = _rpu_no_meio(editor)
    r2 = _rpu_no_meio(editor, "Secundária")
    d = DialogoDetalharTodas(editor)
    assert d.opcao() == dt.PADRAO and "alteradas" in d.explicacao.text()
    d.grupo.button(2).setChecked(True)
    assert "hiperestático" in d.explicacao.text()
    res = editor.executar_detalhar_todas(1, mostrar=False)
    assert [r.situacao for r in res.rpus] == ["inicializada", "inicializada"]
    assert r1.detalhe["n"] >= 1 and r2.detalhe["n"] >= 1
    assert "RPU 1" in editor.texto_relatorio and "RPU 2" in editor.texto_relatorio
    rel = DialogoRelatorio(editor.texto_relatorio, editor)
    import tempfile, pathlib
    caminho = rel.salvar(pathlib.Path(tempfile.mkdtemp()) / "DETTOD.TXT")
    assert caminho.read_text(encoding="utf-8") == editor.texto_relatorio
    editor.desfazer()
    assert r1.detalhe == {} and r2.detalhe == {}


def test_catalogar_e_importar_perfil_na_elevacao(editor):
    """LP.3c2: Catalogar grava o perfil da RPU no catálogo do edifício; Importar aplica (espelhado) na RPU detalhada;
    remover sai do catálogo com desfazer."""
    from estructo_ui.janelas.lajes_protendidas_dialogos import DialogoCatalogo
    r = _rpu_no_meio(editor)
    editor.area.selecionada = r
    assert editor.modo_elevacao()
    assert editor.catalogar()
    cat = editor.edificio.perfis_cabos
    assert len(cat) == 1 and cat[0].nome.endswith("_RPU 1") and cat[0].comprimento > 0
    assert editor.catalogar() and editor.edificio.perfis_cabos[1].nome.endswith("(2)")
    d = DialogoCatalogo(editor.edificio.perfis_cabos, editor, remover=editor._remover_do_catalogo)
    assert d.escolhido() is cat[0] and d.tabela.rowCount() == 2
    d.vista.grab()
    d.tabela.selectRow(1)
    d.remover()
    assert len(editor.edificio.perfis_cabos) == 1
    editor.desfazer()
    assert len(editor.edificio.perfis_cabos) == 2
    assert editor.aplicar_do_catalogo(cat[0], espelhar=True, transladar=0.2)
    assert r.perfil and "importado" in editor.rodape.text()


def test_editar_diagramas_e_altura_da_laje(editor, monkeypatch):
    """LP.3c2: Alterar ponto do diagrama (combinação mostrada) grava a edição na RPU e o momento da estação passa a
    ser o dado; Restaurar volta; Altura da laje troca a seção no trecho; h = 0 volta à das lajes."""
    r = _rpu_no_meio(editor)
    editor.area.selecionada = r
    assert editor.modo_elevacao()
    ev = editor.elevacao.ev
    x = round(ev.comprimento / 2.0, 2)
    monkeypatch.setattr(editor, "_pedir", lambda *_a, **_k: [x, 0.123])
    from estructo import unidades as un
    assert editor.editar_diagrama("alterar")
    assert len(r.edicoes_diagrama) == 1 and r.edicoes_diagrama[0]["combinacao"] == editor.combinacao.currentText()
    env = editor.elevacao.env
    i = min(range(len(env.s)), key=lambda j: abs(env.s[j] - env.s[0] - x))
    um = editor.elevacao._um()
    assert editor.elevacao.momentos()[i] == pytest.approx(un.para_interna(0.123, "momento", um))
    assert any("Diagramas editados" in a for a in editor.elevacao.ev.avisos)
    assert editor.editar_diagrama("reducao") and len(r.edicoes_diagrama) == 2
    editor.restaurar_diagramas()
    assert r.edicoes_diagrama == []
    monkeypatch.setattr(editor, "_pedir", lambda *_a, **_k: [0.0, ev.comprimento, 25.0])
    editor.altura_laje()
    assert r.alturas == [(0.0, round(ev.comprimento, 4), 0.25)]
    assert all(sc.altura == pytest.approx(0.25) for sc in editor.elevacao.ev.secoes)
    monkeypatch.setattr(editor, "_pedir", lambda *_a, **_k: [0.0, ev.comprimento, 0.0])
    editor.altura_laje()
    assert r.alturas == []


def test_calcular_hiperestatico_pela_janela_e_diagrama_hiper(editor, monkeypatch):
    """LP.4: Planta › Calcular hiperestático (confirmação como no EAGLPRO) grava o hiperestático nas RPUs num comando
    só, reprocessa a grelha com o caso e as combinações com γp e libera a combinação «HIPER» dos diagramas em planta
    (Geral › Combinação); Ctrl+Z desfaz."""
    from PySide6.QtWidgets import QMessageBox

    from estructo.lajes import hiperestatico as hp
    from estructo.lajes import visualizar as lv
    from estructo_ui.janelas.faixas_lajes import _m, _um
    assert editor.botoes["hiperestatico"].isEnabled()
    r1 = _rpu_no_meio(editor)
    editor.grelha()
    assert [editor.combinacao_planta.itemText(i) for i in range(editor.combinacao_planta.count())] == \
        ["Envoltória ELU"]
    perguntas = []
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: perguntas.append(a[2]) or QMessageBox.StandardButton.No)
    editor.calcular_hiperestatico()
    assert perguntas and "não detalhada" in perguntas[0] and not r1.hiperestatico_calculado
    res = editor.executar_hiperestatico()
    assert r1.hiperestatico_calculado and r1.hiperestatico["s"] and res.rpus[0].nome == r1.nome
    g = editor.grelha()
    assert hp.CASO in g.resultados and "Hiperestático calculado" in editor.rodape.text()
    assert editor.combinacao_planta.findText(hp.COMBINACAO_HIPER) == 1
    editor.alternar_diagramas()
    editor.combinacao_planta.setCurrentIndex(1)
    ids = [la.id for la in editor.pavimento.lajes]
    ref = lv.diagramas(g, ids, "x", _m, _um(), False, omitir_zero=True, combinacoes=[hp.combinacao_hiper()])
    assert editor.area.sobreposicao_ativa("diagramas") and ref.linhas and "HIPER" in editor.rodape.text()
    editor.desfazer()
    assert not r1.hiperestatico_calculado and r1.hiperestatico == {}


def test_ato_hiper_e_alivio_na_planta_e_na_elevacao(editor):
    """LP.4b: depois do «Calcular hiperestático», a lista da Geral leva HIPER, ATOPRO (e a favorável) e ALÍVIO; o modo
    Elevação leva as mesmas no fim da lista. Na ATOPRO o Mcab é o do ato (Mcab0 com γp·P(t = 0)) e o modo Tensões usa
    os limites do ato (0,7·fckj e 1,2·fctk,inf,j, critérios «lajes_prot_*_ato»)."""
    from estructo.lajes import elevacao_rpu as el
    from estructo.lajes import hiperestatico as hp
    r1 = _rpu_no_meio(editor)
    editor.executar_hiperestatico()
    itens = [editor.combinacao_planta.itemText(i) for i in range(editor.combinacao_planta.count())]
    assert itens == ["Envoltória ELU", hp.COMBINACAO_HIPER, hp.COMBINACAO_ATO, hp.COMBINACAO_ATO + hp.FAVORAVEL,
                     hp.COMBINACAO_ALIVIO]
    editor.alternar_diagramas()
    editor.combinacao_planta.setCurrentIndex(4)
    assert editor.area.sobreposicao_ativa("diagramas") and "ALÍVIO" in editor.rodape.text()
    assert editor.mostrar_elevacao(r1)
    v = editor.elevacao
    lista = [editor.combinacao.itemText(i) for i in range(editor.combinacao.count())]
    assert lista[-4:] == itens[1:]
    editor.combinacao.setCurrentIndex(lista.index(hp.COMBINACAO_ATO))
    assert v.no_ato() and v.finalidade() == hp.FINALIDADE_ATO
    c = editor.criterios_protensao()
    pc = v.p_combinacao()
    assert pc == pytest.approx(float(c["gama_p_ato"]) * el.forca_no_ato(v.ev, r1, v.criterios), rel=1e-9)
    assert any(l.startswith("Mcab0 = P0") for l in v.linhas_do_painel())
    assert editor.modo_diagrama("tensoes")
    assert v.limites() == pytest.approx((0.7 * float(c["fckj"]), 1.2 * el.fctm(float(c["fckj"]))))
    sup, inf = v.tensoes()
    s, m = v.env.s, v.momentos_de_projeto()
    # D-1510: no ato, γp·P(t = 0)(x) no ponto (o pc do Mcab0 é o máximo)
    from estructo.lajes import detalhar_rpus as dt
    px = dt.forca_no_ponto(v.ev, dt.forcas_da_combinacao(v.ev, r1, v.finalidade(), v.criterios), s[2])
    assert px <= pc * (1 + 1e-9)
    assert (sup[2], inf[2]) == pytest.approx(v.ev.tensoes(s[2], m[2], px))
    assert any(l.startswith("fckj") for l in v.linhas_do_painel())
    v.grab()
    editor.combinacao.setCurrentIndex(lista.index(hp.COMBINACAO_HIPER))
    assert v.p_combinacao() is None and v.limites() == (None, None)
    assert editor.modo_diagrama("esforcos")
    assert "hiperestático de protensão (P∞)" in v.linhas_do_painel()[1]
    # HIPER e ALÍVIO: a curva verde é o isostático M1 = P∞·e (tracejada), não o Mcab
    assert v.isostatico() and v.rotulo_curva_do_cabo() == "M1"
    assert v.curva_do_cabo()[5] == pytest.approx(v.ev.p_por_metro * v.ev.excentricidade(v.env.s[5]))
    v.grab()


# --- LP.5: cabos em planta (aba Cabos) --------------------------------------------------------------------------------
def test_gerar_todos_os_cabos_desenho_dica_e_desfazer(editor, qtbot, monkeypatch):
    """«Gerar todos»: os cabos de cada RPU nascem no pavimento com o número da RPU, o número de cabos da elevação e a
    ancoragem dela; aparecem em planta com a ancoragem e a dica; regerar pergunta; um Ctrl+Z volta tudo."""
    from estructo.lajes import detalhar_rpus as dt
    from PySide6.QtWidgets import QMessageBox
    r = _rpu_no_meio(editor)
    assert editor.gerar_cabos(confirmar=False)
    pav = editor.pavimento
    _env, ev, _c = dt.elevacao_completa(editor.grelha(), editor.edificio, pav, r, editor.criterios_protensao(),
                                        especiais=False)
    assert len(pav.cabos_laje) == ev.n_adotado
    assert {c.numero for c in pav.cabos_laje} == {pl.numero_da_rpu(r)} and all(c.rpu_id == r.id for c in pav.cabos_laje)
    assert editor.botoes["ver_cabos"].isChecked() and editor.area.cabos_visiveis() == pav.cabos_laje
    itens = editor.area.__dict__["_sobreposicoes"]["cabos"]
    assert len(itens) >= 2 * len(pav.cabos_laje)                     # linha e pelo menos uma ancoragem por cabo
    dica = editor.area.dica_do_cabo(pav.cabos_laje[0])
    assert dica.startswith(f"Cabo {pl.numero_da_rpu(r)} (1) Horiz Compr") and "Ancor AP" in dica
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.No)
    assert not editor.gerar_cabos()                                  # «Você quer regerar todos os cabos?» → Não
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    antigos = [c.id for c in pav.cabos_laje]
    assert editor.gerar_cabos()
    assert len(pav.cabos_laje) == len(antigos) and not set(antigos) & {c.id for c in pav.cabos_laje}
    editor.desfazer()
    assert [c.id for c in pav.cabos_laje] == antigos
    editor.alternar_cabos()
    assert not editor.botoes["ver_cabos"].isChecked() and editor.area.cabos_visiveis() == []
    editor.alternar_cabos()
    editor.area.grab()


def test_inverter_e_inserir_ancoragem_pela_selecao_por_linha(editor, qtbot):
    """Inverter ancoragens com «L» (dois cliques numa linha que corta os cabos) e Enter; Inserir passiva pelo clique
    perto da ponta ativa; Ctrl+Z desfaz cada comando."""
    r = _rpu_no_meio(editor)
    editor.gerar_cabos(confirmar=False)
    pav = editor.pavimento
    assert all((c.ancoragem_inicio, c.ancoragem_fim) == ("Ativa", "Passiva") for c in pav.cabos_laje)
    meio = pl._ponto_medio(r.pontos)
    editor.comando_cabos("inverter")
    assert editor.area.modo == "cabos"
    qtbot.keyClick(editor.area, Qt.Key.Key_L)
    _clicar(qtbot, editor.area, meio[0], meio[1] - r.largura)
    _clicar(qtbot, editor.area, meio[0], meio[1] + r.largura)
    assert len(editor.area.escolha_cabos) == len(pav.cabos_laje)
    qtbot.keyClick(editor.area, Qt.Key.Key_Return)
    assert all((c.ancoragem_inicio, c.ancoragem_fim) == ("Passiva", "Ativa") for c in pav.cabos_laje)
    assert all(c.alongamento_fim > 0 and c.alongamento_inicio == 0 for c in pav.cabos_laje)
    editor.desfazer()
    assert all(c.ancoragem_inicio == "Ativa" for c in pav.cabos_laje)
    c0 = pav.cabos_laje[0]
    editor.aplicar_aos_cabos("passiva", [(c0, c0.pontos[0])])
    assert (c0.ancoragem_inicio, c0.ancoragem_fim) == ("Passiva", "Passiva")
    editor.aplicar_aos_cabos("ativa", [(c0, c0.pontos[-1])])
    assert c0.ancoragem_fim == "Ativa"


def test_alterar_dados_dos_cabos_e_parametros(editor, monkeypatch):
    """«Dados de Cabos» (captura 31 do EAGLPRO) altera os cabos escolhidos; os Parâmetros de cabos mostram as duas
    direções; apagar a RPU leva os cabos junto."""
    from PySide6.QtWidgets import QDialog
    r = _rpu_no_meio(editor)
    editor.gerar_cabos(confirmar=False)
    pav = editor.pavimento
    cabos = pav.cabos_laje[:2]
    d = editor.dialogo_dados_cabos(cabos)
    assert d.cordoalhas.value() == cabos[0].cordoalhas
    d.cordoalhas.setValue(4)
    d.al_fim.setValue(15.0)
    v = d.valores()
    assert v["cordoalhas"] == 4 and v["alongamento_fim"] == 150.0
    assert v["forca_p0"] == pytest.approx(cabos[0].forca_p0, rel=1e-3)
    monkeypatch.setattr(editor, "dialogo_dados_cabos", lambda cs: d)
    monkeypatch.setattr(d, "exec", lambda: QDialog.DialogCode.Accepted)
    assert editor.aplicar_aos_cabos("alterar", [(c, c.pontos[0]) for c in cabos])
    assert [c.cordoalhas for c in pav.cabos_laje[:3]] == [4, 4, r.cordoalhas_por_cabo]
    assert any("Gerar todos" in m for _g, _i, m in pl.consistencia(pav))     # cabo diferente da RPU: aviso
    b = _rpu_no_meio(editor, "Secundária")
    p = editor.parametros_de_cabos()
    p.duas.setChecked(True)
    p.accept()
    assert editor.area.parametros_cabos["duas_direcoes"] and len(editor.area.cabos_visiveis()) == len(pav.cabos_laje)
    editor.area.selecionada = r
    editor.apagar()
    assert pav.cabos_laje == [] and b in pav.rpus


def test_cabos_seguem_a_seta_da_rpu_no_editor(editor):
    """Regra do Eng. Rodrigo (06/12/2026): a seta da RPU marca a ponta ativa e os cabos a seguem; trocar a ancoragem
    da RPU (aqui para «Duplamente ativa») leva os cabos junto (salvo o invertido), num comando só, e com os alongamentos da elevação."""
    r = _rpu_no_meio(editor)
    assert editor.gerar_cabos(confirmar=False)
    pav = editor.pavimento
    assert all((c.ancoragem_inicio, c.ancoragem_fim) == ("Ativa", "Passiva") for c in pav.cabos_laje)
    seta = editor.area._simbolo_ancoragem((0.0, 0.0), (1.0, 0.0), 2.0, 20.0, True)
    assert len(seta) == 4                                            # a seta (triângulo) fica na ponta ativa
    assert editor.aplicar_aos_cabos("inverter", [(pav.cabos_laje[0], pav.cabos_laje[0].pontos[0])])
    invertido = pav.cabos_laje[0].id
    assert editor.alterar_rpu(r, {"ancoragem": "Duplamente ativa"})
    for c in pav.cabos_laje:
        esperado = ("Passiva", "Ativa") if c.id == invertido else ("Ativa", "Ativa")
        assert (c.ancoragem_inicio, c.ancoragem_fim) == esperado
    outro = next(c for c in pav.cabos_laje if c.id != invertido)
    assert outro.alongamento_inicio > 0.0 and outro.alongamento_fim > 0.0
    editor.desfazer()
    assert next(x for x in pav.rpus if x.id == r.id).ancoragem == "Ativa à esquerda"
    assert all((c.ancoragem_inicio, c.ancoragem_fim) == ("Passiva", "Ativa") if c.id == invertido
               else ("Ativa", "Passiva") for c in pav.cabos_laje)



def test_numero_do_cabo_no_meio_do_feixe(editor, monkeypatch):
    """Regra do Eng. Rodrigo (06/12/2026): a nomenclatura do feixe (número da RPU) fica no meio do cabo."""
    r = _rpu_no_meio(editor)
    assert editor.gerar_cabos(confirmar=False)
    pegos = {}
    monkeypatch.setattr(editor.area, "mostrar_sobreposicao", lambda nome, sobre: pegos.__setitem__(nome, sobre))
    editor.area._escala = 400.0                                    # px/m: o número cabe entre os cabos
    editor.area.desenhar_cabos()
    numeros = [(p, t) for t, p, *_ in pegos["cabos"].textos if t == f"F{pl.numero_da_rpu(r)}"]   # «F1» (06/12)
    assert len(numeros) == len(editor.pavimento.cabos_laje)
    for (p, _t), c in zip(numeros, sorted(editor.pavimento.cabos_laje, key=lambda c: c.indice)):
        meio = pl._ponto_medio(c.pontos)
        assert p[0] == pytest.approx(meio[0]) and abs(p[1] - meio[1]) < 0.05


def test_duplo_clique_na_rpu_entra_na_elevacao(editor):
    """Pedido do Eng. Rodrigo (06/12/2026): duplo clique numa RPU na planta entra direto na elevação dela, já
    calculada; os dados da RPU ficam no «Alterar RPU»."""
    r = _rpu_no_meio(editor)
    editor.modo_planta()
    editor.area.alterarPedido.emit(r)                       # o que o duplo clique da planta emite
    assert editor.pilha.currentWidget() is editor.elevacao and editor.rpu_elevacao is r
    assert editor.elevacao.ev is not None and editor.rodape.text().startswith(f"Elevação de {r.nome}")


def test_menu_do_botao_direito_na_rpu(editor):
    """Pedido do Eng. Rodrigo (06/12/2026): botão direito numa RPU abre um menu com Mover, Copiar, Apagar,
    Propriedades e Abrir elevação; mover leva os cabos da RPU junto e desfaz num passo; copiar cria outra RPU."""
    r = _rpu_no_meio(editor)
    editor.modo_planta()
    textos = [a[0] for a in editor.acoes_do_objeto(r) if a is not None]
    assert textos == ["Mover", "Copiar", "Apagar", "Propriedades…", "Abrir elevação"]
    antes = list(r.pontos)
    # mover pelo modo da planta: ponto de base e destino
    editor.area.selecionada = r
    editor.iniciar_translacao("mover")
    assert editor.area.modo == "mover"
    editor.area.pontos = [(0.0, 0.0)]
    editor.area.pontos.append((0.5, 0.25))
    editor.area.concluir()
    assert r.pontos == [(x + 0.5, y + 0.25) for x, y in antes] and not r.hiperestatico_calculado
    editor.desfazer()
    r = next(x for x in editor.pavimento.rpus if x.id == r.id)
    assert r.pontos == antes
    n = len(editor.pavimento.rpus)
    assert editor.transladar_rpu(r, 0.0, 1.0, copiar=True)
    assert len(editor.pavimento.rpus) == n + 1
    copia = editor.area.selecionada
    assert copia.id != r.id and copia.nome != r.nome and copia.pontos == [(x, y + 1.0) for x, y in antes]
    assert not editor.transladar_rpu(r, 0.0, 0.0)            # sem deslocamento, nada muda


# --- LP.5b: edição dos cabos em planta --------------------------------------------------------------------------------
def test_inserir_cabo_avulso_pelos_pontos_com_os_dados_do_proximo(editor, qtbot):
    """«Dados cabo» + «Inserir cabo» (EAGLPRO): 3 cliques e Enter fazem um cabo avulso (sem RPU, número livre) com os
    dados do próximo cabo; Ctrl+Z tira."""
    pav = editor.pavimento
    la = pav.lajes[0]
    xs, ys = [p[0] for p in la.contorno], [p[1] for p in la.contorno]
    d = editor.dados_do_proximo_cabo()
    d.cordoalhas.setValue(4)
    d.accept()
    assert editor.proximo_cabo.cordoalhas == 4
    editor.area.definir_snaps(set())
    editor.inserir_cabo()
    assert editor.area.modo == "cabo"
    y = round((min(ys) + max(ys)) / 2, 2)
    for x in (min(xs) + 0.5, (min(xs) + max(xs)) / 2, max(xs) - 0.5):
        _clicar(qtbot, editor.area, round(x, 2), y)
    qtbot.keyClick(editor.area, Qt.Key.Key_Return)
    assert len(pav.cabos_laje) == 1
    c = pav.cabos_laje[0]
    assert c.rpu_id == "" and c.numero == 1 and c.cordoalhas == 4 and len(c.pontos) == 3 and c.direcao == "Principal"
    assert editor.area.selecionada is c and "Avulso" in editor.rodape.text() + editor.area.dica_do_cabo(c)
    editor.desfazer()
    assert pav.cabos_laje == []


def test_inserir_ponto_grip_e_intermediaria_no_cabo(editor, qtbot):
    """Inserir ponto (clique no cabo e Enter) cria um vértice; o grip do cabo escolhido arrasta o vértice; Inserir e
    Remover intermediária; um Ctrl+Z por comando."""
    _rpu_no_meio(editor)
    assert editor.gerar_cabos(confirmar=False)
    pav = editor.pavimento
    c = next((k for k in pav.cabos_laje if len(k.pontos) == 2), pav.cabos_laje[0])
    meio = pl._ponto_medio(c.pontos)
    editor.comando_cabos("ponto")
    _clicar(qtbot, editor.area, *meio)
    qtbot.keyClick(editor.area, Qt.Key.Key_Return)
    assert len(c.pontos) >= 3 and c.alinhamento_editado
    n = len(c.pontos)
    editor.area.selecionada = c
    k = min(range(len(c.pontos)), key=lambda i: math.dist(c.pontos[i], meio))
    # 0,10 m de lado cabe no limite de 1/12 do grip (LP.6, regra de 06/12/2026; meio-cabo com mais de 1,2 m)
    campos = editor.area.campos_do_grip(c, "vertice", k, (meio[0], meio[1] + 0.1))
    editor._grip_solto(c, campos)
    assert c.pontos[k] == pytest.approx((meio[0], meio[1] + 0.1), abs=0.02)
    editor.desfazer()
    assert len(c.pontos) == n
    assert editor.aplicar_aos_cabos("intermediaria", [(c, meio), (c, c.pontos[0])])   # a da ponta não entra
    assert len(c.intermediarias) == 1
    assert editor.aplicar_aos_cabos("remover_intermediaria", [(c, meio)]) and c.intermediarias == []
    editor.area.grab()


def test_desviar_e_interferencia_nas_duas_direcoes(editor):
    """Duas RPUs cruzadas: Gerar todos (com o desvio em furos e pilares), o «Desviar» manual, e os Parâmetros
    «Círculo/Interferência» e «Sobreposição» desenham as marcas; os cruzamentos têm as alturas das elevações."""
    from estructo.lajes import edicao_cabos as ec
    _rpu_no_meio(editor)
    pav = editor.pavimento
    la = pav.lajes[0]
    xs, ys = [p[0] for p in la.contorno], [p[1] for p in la.contorno]
    mx = round((min(xs) + max(xs)) / 2, 2)
    editor.escolher_direcao("Secundária")
    assert editor.criar_rpu_com([(mx, round(min(ys) + 0.5, 2)), (mx, round(max(ys) - 0.5, 2))])
    assert editor.gerar_cabos(confirmar=False)
    assert {c.direcao for c in pav.cabos_laje} == {"Principal", "Secundária"}
    assert all(c.alturas for c in pav.cabos_laje)
    todas = ec.interferencias(pav.cabos_laje)
    assert any(i.tipo in (ec.CRUZAMENTO, ec.INTERFERENCIA) for i in todas)
    p = editor.parametros_de_cabos()
    p.duas.setChecked(True)
    p.interferencia.setChecked(True)
    p.sobreposicao.setChecked(True)
    p.accept()
    assert editor.area.parametros_cabos["interferencia"] and editor.area.parametros_cabos["sobreposicao"]
    editor.desviar_cabos()                         # já desviados no Gerar todos: nada novo ou só confirma
    editor.area.grab()


def test_vista_espacial_abre_os_cabos_na_janela_3d(editor, qtbot):
    """LP.8: Cabos › Vista espacial abre direto (sem janela de opções; Eng. Rodrigo, 07/12/2026: o 3D gira e a
    geometria é sempre a real) os cabos das duas direções na janela 3D única: uma barra «cordoalha» por cordoalha, as
    ancoragens e as pontas para o macaco como peças de vista, o concreto do pavimento como hospedeiro; sem cabos, só
    o aviso."""
    from estructo.lajes import cabos_3d as c3
    from estructo_ui.janelas import lajes_protendidas as lp
    assert editor.vista_espacial() is None                             # sem cabos: só o aviso
    assert "Gerar todos" in editor.rodape.text()
    _rpu_no_meio(editor)
    assert editor.gerar_cabos(confirmar=False)
    pav = editor.pavimento
    j = editor.vista_espacial()                                        # filha do editor (fecha com ele)
    nc = sum(c.cordoalhas for c in pav.cabos_laje)
    assert len(j.sessao.barras) == nc and all(b.uso == "cordoalha" for b in j.sessao.barras)
    assert {p.elemento_id for p in j.pecas} >= {"ancoragens", "pontas"}
    assert j.sessao.hospedeiros and "cordoalhas" in editor.rodape.text()
    assert j.motivo_sem_aceitar == "" and j.windowTitle().endswith(f"Cabos de {pav.nome}")
    cam = j.vista.renderer.camera()
    assert lp.VISTA_ESPACIAL == (-1.0, -1.0, 1.0)
    assert cam.posicao[0] < cam.alvo[0] and cam.posicao[1] < cam.alvo[1] and cam.posicao[2] > cam.alvo[2]   # −x/−y
    assert c3.PONTA_ATIVA == pytest.approx(0.90) and editor.ponta_vista_espacial == pytest.approx(0.90)   # critério, m
    assert not hasattr(editor, "pedir_vista_espacial")
    assert "Sem a passiva detalhada" in editor.rodape.text() and editor.colisoes_passiva == []   # LP.8b
    j.close()


def test_vista_espacial_com_a_passiva_gravada(editor, qtbot):
    """LP.8b: com as plantas positiva e negativa gravadas no edifício, a vista espacial mostra a passiva do pavimento
    junto dos cabos; a sessão de colisão só traz itens que tocam um cabo (o foco), e os choques cabo × passiva são os
    de `colisao_passiva.colisoes`, resumidos no rodapé."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.lajes import colisao_passiva as cpa
    ed, pav = editor.edificio, editor.pavimento
    docs, _ = ld.documentos(editor.projeto, ed, grelhas={}, pavimentos={pav.id})
    ed.documentos.extend(docs)
    _rpu_no_meio(editor)
    assert editor.gerar_cabos(confirmar=False)
    j = editor.vista_espacial()
    nc = sum(c.cordoalhas for c in pav.cabos_laje)
    cabos = {b.id for b in j.sessao.barras if b.uso == "cordoalha"}
    passivas = [b for b in j.sessao.barras if b.uso != "cordoalha"]
    assert len(cabos) == nc and passivas and all(b.so_choque for b in passivas)
    assert j.sessao.foco == frozenset(cabos)
    assert all(set(getattr(i, "ids", ())) & cabos for i, _p in j.sessao.itens)
    c1 = {tuple(sorted(i.ids)) for i, _p in j.sessao.itens if getattr(i, "classe", "") == "C1"
          and not set(i.ids) <= cabos}
    assert c1 == {tuple(sorted((c.cordoalha, c.barra))) for c in editor.colisoes_passiva}
    texto = editor.rodape.text()
    if editor.colisoes_passiva:
        assert "choques cabo × passiva" in texto and cpa.resumo(cpa.agrupar(editor.colisoes_passiva)[0][2]) in texto
    else:
        assert "sem choque com os cabos" in texto
    j.close()

