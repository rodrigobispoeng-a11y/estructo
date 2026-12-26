"""Seleção e edição das marcações da vista 3D (pedido do Eng. Rodrigo de 04/12/2026: «selecionar anotações e nuvens de
revisão na vista 3D, para deletar, ou mudar a posição»): clique escolhe, arrasto move, grips mudam os pontos, Delete
apaga, Esc solta, Ctrl+Z desfaz. Oráculos de geometria calculados à mão nos comentários."""
from __future__ import annotations

import math

import pytest

from estructo.desenho import marcacao_tela as mt


# --- geometria pura ----------------------------------------------------------------------------------------------------
def test_distancia_ao_segmento_projeta_e_limita_as_pontas():
    # segmento (0,0)-(10,0): (5,3) projeta no meio → 3; (13,4) passa da ponta (10,0) → hypot(3,4) = 5
    assert mt.distancia_segmento((5, 3), (0, 0), (10, 0)) == pytest.approx(3.0)
    assert mt.distancia_segmento((13, 4), (0, 0), (10, 0)) == pytest.approx(5.0)
    assert mt.distancia_segmento((1, 1), (2, 2), (2, 2)) == pytest.approx(math.sqrt(2))   # segmento degenerado
    # duas polilinhas: (5,3) está a 3 da 1ª e a 1 da 2ª [(0,4)-(10,4)] → 1; sem traço → ∞
    assert mt.distancia_tracos((5, 3), [[(0, 0), (10, 0)], [(0, 4), (10, 4)]]) == pytest.approx(1.0)
    assert mt.distancia_tracos((5, 3), []) == math.inf


def test_grips_da_nuvem_nos_quatro_cantos_e_alvos_cruzados():
    g = mt.grips("Nuvem", [(10, 20), (50, 80)])
    assert [p for p, _ in g] == [(10, 20), (50, 20), (50, 80), (10, 80)]
    # o canto (x de b, y de a) arrastado (+5, −7): b.x 50 → 55 e a.y 20 → 13; o resto fica
    assert mt.arrastar([(10, 20), (50, 80)], g[1][1], 5, -7) == [(10, 13), (55, 80)]
    # o canto (x de a, y de b): a.x 10 → 15 e b.y 80 → 73
    assert mt.arrastar([(10, 20), (50, 80)], g[3][1], 5, -7) == [(15, 20), (50, 73)]


def test_grips_da_seta_linha_e_texto_nas_pontas_e_desenho_sem_grip():
    for tipo in ("Seta", "Linha", "Texto"):
        g = mt.grips(tipo, [(0, 0), (30, 40)])
        assert [p for p, _ in g] == [(0, 0), (30, 40)]
        assert mt.arrastar([(0, 0), (30, 40)], g[1][1], 2, 3) == [(0, 0), (32, 43)]
    assert mt.grips("Desenho", [(0, 0), (1, 1), (2, 2)]) == []
    # a marcação inteira anda: todos os pontos nos dois eixos
    assert mt.arrastar([(0, 0), (1, 1), (2, 2)], mt.todos_os_alvos(3), 10, -1) == [(10, -1), (11, 0), (12, 1)]


def test_grip_pega_a_ate_a_folga_e_o_mais_perto():
    g = mt.grips("Linha", [(0, 0), (8, 0)])
    assert mt.FOLGA_GRIP_PX == pytest.approx(6.5)            # GRIP_PX 9 da planta: 9/2 + 2
    assert mt.grip_no_ponto((6.5, 0), g) == 1                # 6,5 de (0,0) e 1,5 de (8,0): o mais perto
    assert mt.grip_no_ponto((0, 6.5), g) == 0
    assert mt.grip_no_ponto((0, 6.6), g) is None
    assert mt.grip_no_ponto((20, 0), g) is None


# --- tela -------------------------------------------------------------------------------------------------------------
@pytest.fixture
def janela(qtbot):
    from estructo.modelo import arquivo
    from estructo_ui.vista3d.janela import JanelaVista3D
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    j = JanelaVista3D(projeto.edificios[0])
    qtbot.addWidget(j)
    j.resize(1200, 800)
    j.show()
    qtbot.waitExposed(j)
    j.vista.desenhar_agora()
    return j


def _nuvem(janela, cx, cy, w=60, h=40):
    v = janela.vista
    v.comecar_marcacao(cx - w, cy - h)
    return v.terminar_marcacao(cx + w, cy + h)


def _meio(v):
    largura, altura = v.renderer.ren.GetSize()
    return largura // 2, altura // 2                          # pixels inteiros, como os do mouse


def test_clique_na_linha_da_nuvem_escolhe_e_no_vazio_solta(janela):
    v = janela.vista
    janela.marcar(True)
    cx, cy = _meio(v)
    m = _nuvem(janela, cx, cy)
    c = v.marcacoes()
    # a linha da nuvem passa pela borda do retângulo (os arcos saem até meio arco para fora): borda de baixo
    assert c.marcacao_no_pixel(cx, cy - 40) is m
    assert c.marcacao_no_pixel(cx, cy) is None              # o miolo fica livre para outra nuvem dentro
    janela.marcar(False)                                      # fora da Marcação: o clique da seleção escolhe
    v.clicar(cx, cy - 40, False)
    assert v.marcacao_selecionada() is m
    v.desenhar_agora()
    assert len(c.grips()) == 4 and len(c._atores) == 2 + 4 * 2   # halo, nuvem e os quatro grips (cheio e borda)
    assert v.atalho_apagar_marcacao.isEnabled() and v.atalho_esc_marcacao.isEnabled()
    v.clicar(cx, cy, False)                                   # clique fora: solta
    assert v.marcacao_selecionada() is None and not v.atalho_apagar_marcacao.isEnabled()


def test_delete_apaga_a_escolhida_e_ctrl_z_traz_de_volta(janela):
    v = janela.vista
    janela.marcar(True)
    cx, cy = _meio(v)
    a = _nuvem(janela, cx - 150, cy)
    b = _nuvem(janela, cx + 150, cy)
    v.selecionar_marcacao(a)
    v.atalho_apagar_marcacao.activated.emit()
    assert v.marcacoes().marcacoes == [b] and v.marcacao_selecionada() is None
    assert v.atalho_desfazer_marcacao.isEnabled()
    v.atalho_desfazer_marcacao.activated.emit()
    assert [m.id for m in v.marcacoes().marcacoes] == [a.id, b.id]
    v.desfazer_marcacao()                                     # desfaz a criação de b, depois a de a
    v.desfazer_marcacao()
    assert v.marcacoes().marcacoes == [] and not v.atalho_desfazer_marcacao.isEnabled()


def test_arrasto_move_a_nuvem_inteira_e_um_ctrl_z_volta(janela):
    v = janela.vista
    janela.marcar(True)
    cx, cy = _meio(v)
    m = _nuvem(janela, cx, cy)
    c = v.marcacoes()
    antes = list(m.pontos)
    # na Marcação, apertar sobre a linha escolhe e arrasta (não desenha outra nuvem)
    assert v.pegar_marcacao(cx, cy - 40)
    v.arrastar_marcacao(cx + 30, cy - 60)
    v.soltar_marcacao(cx + 50, cy - 20)
    assert len(c.marcacoes) == 1 and v.marcacao_selecionada() is m
    for p, (x, y) in zip(m.pontos, ((cx - 60 + 50, cy - 40 + 20), (cx + 60 + 50, cy + 40 + 20))):
        assert c.na_tela(p) == pytest.approx((x, y), abs=1.0)
    v.desfazer_marcacao()                                     # um Ctrl+Z desfaz o arrasto inteiro
    assert [k for p in c.marcacoes[0].pontos for k in p] == pytest.approx([k for p in antes for k in p])


def test_grip_do_canto_muda_so_o_canto_da_nuvem(janela):
    v = janela.vista
    janela.marcar(True)
    cx, cy = _meio(v)
    m = _nuvem(janela, cx, cy)
    v.selecionar_marcacao(m)
    c = v.marcacoes()
    # canto (x de b, y de a) = (cx + 60, cy − 40): arrastado (+20, −10) → b.x = cx + 80 e a.y = cy − 50
    assert v.pegar_marcacao(cx + 60, cy - 40)
    v.soltar_marcacao(cx + 80, cy - 50)
    assert c.na_tela(m.pontos[0]) == pytest.approx((cx - 60, cy - 50), abs=1.0)
    assert c.na_tela(m.pontos[1]) == pytest.approx((cx + 80, cy + 40), abs=1.0)


def test_texto_escolhido_pelo_proprio_texto_e_grip_na_ponta_da_chamada(janela):
    v = janela.vista
    janela.marcar(True)
    janela.barra_marcacao.escolher("Texto")
    v.pedir_texto = lambda: "Conferir viga"
    cx, cy = _meio(v)
    v.comecar_marcacao(cx, cy)
    m = v.terminar_marcacao(cx + 80, cy + 60)
    c = v.marcacoes()
    x0, y0, x1, y1 = c._caixa_texto(m)
    assert c.marcacao_no_pixel((x0 + x1) / 2, (y0 + y1) / 2) is m      # clique em cima das letras
    v.selecionar_marcacao(m)
    assert v.pegar_marcacao(cx, cy)                                     # grip da ponta da chamada
    v.soltar_marcacao(cx - 30, cy + 10)
    assert c.na_tela(m.pontos[0]) == pytest.approx((cx - 30, cy + 10), abs=1.0)
    assert c.na_tela(m.pontos[1]) == pytest.approx((cx + 80, cy + 60), abs=1.0)   # o texto fica


def test_esc_da_marcacao_solta_a_escolhida_antes_de_concluir(janela):
    v = janela.vista
    janela.marcar(True)
    cx, cy = _meio(v)
    m = _nuvem(janela, cx, cy)
    v.selecionar_marcacao(m)
    assert not v.atalho_esc_marcacao.isEnabled()              # na Marcação o Esc é da janela (um atalho só)
    janela.esc_marcacao.activated.emit()
    assert v.marcacao_selecionada() is None and janela.barra_marcacao.isVisible()
    janela.esc_marcacao.activated.emit()
    assert not janela.barra_marcacao.isVisible()


def test_lixeira_desfaz_e_captura_leva_sem_historico(janela):
    v = janela.vista
    janela.marcar(True)
    cx, cy = _meio(v)
    _nuvem(janela, cx, cy)
    v.limpar_marcacoes()
    assert v.marcacoes().marcacoes == []
    v.desfazer_marcacao()
    assert len(v.marcacoes().marcacoes) == 1
    v.limpar_marcacoes(registrar=False)                        # a captura levou as marcações para a anotação
    assert v.marcacoes().historico == [] and not v.atalho_desfazer_marcacao.isEnabled()


def test_medicao_solta_a_marcacao_escolhida(janela):
    v = janela.vista
    janela.marcar(True)
    cx, cy = _meio(v)
    m = _nuvem(janela, cx, cy)
    janela.marcar(False)
    v.selecionar_marcacao(m)
    v.definir_modo_medicao("Distância") if "Distância" in v.modos_medicao else v.definir_modo_medicao(
        next(iter(v.modos_medicao)))
    assert v.marcacao_selecionada() is None
    assert not (v.atalho_esc_marcacao.isEnabled() and v.atalho_esc_medicao.isEnabled())
    assert not v.pegar_marcacao(cx, cy - 40)                   # medindo: o clique é ponto da medição
