"""MET.34 na tela: as ferramentas da barra Ajuste, no plano e no 3D, pelos cliques."""
from __future__ import annotations

import math

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from test_macros_de_ligacao_met28 import g  # noqa: F401
from test_recorte_no_encontro_met34 import W200, W310, barra

from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo_ui.vista_trabalho import ajuste as aju
from estructo_ui.vista_trabalho import quadro as qd
from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho


@pytest.fixture
def j(g, qtbot):  # noqa: F811
    def executar(dif) -> bool:
        try:
            g.h.executar(dif)
        except cm.ComandoRecusado:
            return False
        janela.aplicar(dif)
        return True
    g.apoio = barra(g, "L1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    g.chega = barra(g, "T1", (23.0, 0.5, 10.0), (23.0, 4.0, 10.0), W200)
    janela = JanelaVistaTrabalho(g.projeto, g.e, executar)
    qtbot.addWidget(janela)
    janela.resize(1500, 950)
    janela.show()
    janela.usar(qd.SELECIONAR)
    janela.abrir_3d()
    janela.quadro_3d._camera()  # noqa: SLF001
    janela.g = g
    return janela


def clicar(j, ponto):
    """Um clique no 3D em cima do ponto do edifício."""
    q = j.quadro._ponto_na_tela(ponto)  # noqa: SLF001
    QTest.mouseClick(j.quadro, Qt.MouseButton.LeftButton, pos=QPointF(q).toPoint())


def achar(j, ident):
    return cm.localizar(j.edificio, ident)[3]


def test_estender_pelo_clique_perto_da_ponta(j):
    j.usar(aju.ESTENDER)
    assert j.papel == aju.LIMITE and j.painel_nos.isHidden() and not j.painel_ajuste.isHidden()
    clicar(j, (21.5, 0.0, 10.0))
    assert j.escolhido[aju.LIMITE] == [j.g.apoio.id] and j.papel == aju.PECAS
    clicar(j, (23.0, 1.3, 10.0))
    assert achar(j, j.g.chega.id).ponta_inicio == pytest.approx(0.5 - 0.0029) and achar(j, j.g.chega.id).ponta_fim == 0.0
    j.painel_ajuste.ate.definir_valor(aju.DISTANCIA)
    j.painel_ajuste.distancia.definir_valor(0.25)
    j._campos_do_ajuste()  # noqa: SLF001
    assert j.painel_ajuste.papeis() == (aju.PECAS,)
    clicar(j, (23.0, 3.6, 10.0))
    assert achar(j, j.g.chega.id).ponta_fim == pytest.approx(0.25)
    j.usar(qd.SELECIONAR)
    assert j.painel_ajuste.isHidden() and j.ajuste == "" and j.quadro_3d.previa == []


def test_scu_na_peca_e_enrijecedor(j):
    j.usar(aju.SCU)
    j.mudar_scu("peca")
    clicar(j, (21.5, 0.0, 10.0))
    assert j.scu.origem == pytest.approx((21.5, 0.0, 10.0), abs=0.05) and abs(j.scu.normal[0]) == pytest.approx(1.0)
    j.mudar_scu("girarX", math.radians(20))
    assert j.quadro_3d.scu is j.scu and j.quadro_3d.scu_em_uso
    j.usar(aju.ENRIJECER)
    clicar(j, (24.5, 0.0, 10.0))
    assert j.escolhido[aju.PECAS] == [j.g.apoio.id] and len(j.quadro_3d.previa) >= 8 and "2 chapas" in j.painel_ajuste.resumo.text()
    assert j.aplicar_ajuste()
    [x] = [x for x in j.edificio.ligacoes_metalicas if x.tipo == lgm.ENRIJECEDORES]
    assert abs(x.parametros["inclina_altura"]) == pytest.approx(math.radians(20)) and x.parametros["posicao"] == pytest.approx(1000 * (j.scu.origem[0] - 20.0))
    j.usar(qd.SELECIONAR)
    assert j.quadro_3d.scu is j.scu and not j.quadro_3d.scu_em_uso                   # fica à vista fora dos eixos do edifício
    j.usar(aju.SCU)
    j.mudar_scu("edificio")
    j.usar(qd.SELECIONAR)
    assert j.quadro_3d.scu is None


def test_scu_por_tres_pontos(j):
    j.usar(aju.SCU)
    j.mudar_scu("pontos")
    assert j.quadro.ferramenta == qd.AJUSTE_3
    for p in ((20.0, 0.0, 10.0), (26.0, 0.0, 10.0), (23.0, 4.0, 10.0)):
        j.quadro.marcar(p)
    assert j.scu.origem == (20.0, 0.0, 10.0) and j.scu.u == (1.0, 0.0, 0.0) and j.scu.v == (0.0, 1.0, 0.0)


def test_copiar_por_dois_pontos_e_espelhar(j):
    j.definir_selecao({j.g.chega.id})
    j.usar(aju.COPIAR)
    assert j.escolhido[aju.PECAS] == [j.g.chega.id] and j.papel == aju.PONTOS
    j.quadro.marcar((23.0, 0.5, 10.0))
    j.quadro.marcar((24.0, 0.5, 11.0))
    assert [c.valor() for c in j.painel_ajuste.vetor] == [1.0, 0.0, 1.0] and j.quadro_3d.previa == [((24.0, 0.5, 11.0), (24.0, 4.0, 11.0))]
    n = len(j.edificio.barras_metalicas)
    assert j.aplicar_ajuste() and j.edificio.barras_metalicas[-1].inicio == (24.0, 0.5, 11.0)
    j.usar(aju.ESPELHAR)
    j.painel_ajuste.plano.definir_valor(aju.YZ)
    j.scu = j.scu.__class__("SCU", (30.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
    j._campos_do_ajuste()  # noqa: SLF001
    assert j.painel_ajuste.papeis() == (aju.PECAS,) and j.painel_ajuste.botao.isEnabled()
    assert j.aplicar_ajuste() and len(j.edificio.barras_metalicas) == n + 2
    assert j.edificio.barras_metalicas[-1].inicio == (37.0, 0.5, 10.0)


def test_copiar_com_ajuste_pela_sequencia(j):
    c = ps.ChapaMetalica("C9", origem=(21.0, 0.0, 10.0), u=(0.0, 1.0, 0.0), v=(0.0, 0.0, 1.0), espessura=10.0,
                         contorno=[(0.0029, -0.1453), (0.0825, -0.1453), (0.0825, 0.1453), (0.0029, 0.1453)])
    j.edificio.chapas_metalicas.append(c)
    j.recarregar()
    j.definir_selecao({c.id})
    j.usar(aju.COM_AJUSTE)
    assert j.escolhido[aju.PECAS] == [c.id] and j.papel == aju.REFERENCIA
    j._peca_clicada(j.g.apoio.id, False)  # noqa: SLF001
    assert j.papel == aju.DESTINOS and not j.painel_ajuste.botao.isEnabled()
    j._peca_clicada(j.g.chega.id, False)  # noqa: SLF001
    assert j.painel_ajuste.resumo.text().startswith("1 chapa") and len(j.quadro_3d.previa) == 4
    assert j.aplicar_ajuste()
    n = j.edificio.chapas_metalicas[-1]
    zs = [n.ponto(*p)[2] for p in n.contorno]                                        # W 200 × 15,0: meia altura menos a mesa, 100 − 5,2
    assert (min(zs), max(zs)) == pytest.approx((10 - 0.0948, 10 + 0.0948))
    assert {round(n.ponto(*p)[1], 6) for p in n.contorno} == {1.5}                   # a 1 m do começo


def test_recorte_no_encontro_pela_barra_ajuste(j):
    achar(j, j.g.chega.id).ponta_inicio = 0.4                                        # a ponta a 100 da outra
    j.recarregar()
    j.usar(lgm.ENCONTRO)
    j._peca_clicada(j.g.chega.id, False)  # noqa: SLF001
    j._peca_clicada(j.g.apoio.id, False)  # noqa: SLF001
    assert j.quadro_3d.previa, j.painel_ligacao.resumo.text()
    assert "1 peça cortada" in j.painel_ligacao.resumo.text()
    assert j.aplicar_ligacao()
    [x] = j.edificio.ligacoes_metalicas
    assert x.tipo == lgm.ENCONTRO and x.pecas == [j.g.chega.id, j.g.apoio.id]
    # escolher as mesmas duas de novo abre o corte, para mudar ou apagar
    j.usar(lgm.ENCONTRO)
    j.definir_selecao(())
    j._peca_clicada(j.g.chega.id, False)  # noqa: SLF001
    j._peca_clicada(j.g.apoio.id, False)  # noqa: SLF001
    assert j.ligacao is not None and j.ligacao.id == x.id and not j.painel_ligacao.isHidden()
    j.apagar_ligacao()
    assert not j.edificio.ligacoes_metalicas


def test_as_ferramentas_tambem_no_plano(j):
    from estructo.modelo import vistas_trabalho as vt
    j.abrir_vista(vt.VistaTrabalho("P", (0.0, 0.0, 10.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)))
    j.quadro.grab()                                                                  # enquadra
    j.usar(aju.ESTENDER)
    clicar(j, (21.5, 0.0, 10.0))
    assert j.escolhido[aju.LIMITE] == [j.g.apoio.id], (j.quadro._escala, [x.peca.nome for x in j.quadro.conteudo.pecas if x.situacao != "fora"])
    clicar(j, (23.0, 1.0, 10.0))
    assert achar(j, j.g.chega.id).ponta_inicio == pytest.approx(0.5 - 0.0029), j.statusBar().currentMessage()
    assert j.quadro.grab().toImage().width() > 0


# --- MET.34b ------------------------------------------------------------------------------------------------------------
def test_girar_e_copiar_em_volta(j):
    j.definir_selecao({j.g.chega.id})
    j.usar(aju.GIRAR)
    p, n = j.painel_ajuste, len(j.edificio.barras_metalicas)
    assert j.papel == aju.PONTOS and p.papeis() == (aju.PECAS, aju.PONTOS) and not p.botao.isEnabled() and p.botao.text() == "Girar"
    j.quadro.marcar((23.0, 0.0, 10.0))                                              # um ponto basta: no 3D o eixo é o vertical por ele
    assert j.papel == aju.PECAS and p.botao.isEnabled()
    assert j.quadro_3d.previa == [(pytest.approx((22.5, 0.0, 10.0)), pytest.approx((19.0, 0.0, 10.0)))]           # 90°, anti-horário
    p.copias.setValue(3)
    p.distribuir.definir_valor(aju.VOLTA)
    j._campos_do_ajuste()  # noqa: SLF001
    assert p.botao.text() == "Copiar" and p.passo_do_giro() == pytest.approx(1.5707963) and len(j.quadro_3d.previa) == 3
    assert j.aplicar_ajuste() and len(j.edificio.barras_metalicas) == n + 3
    assert j.edificio.barras_metalicas[-1].fim == pytest.approx((27.0, 0.0, 10.0))
    # em pé: em torno do Y do SCU, que é o do edifício; trocar para dois pontos pede os pontos de novo
    p.copias.setValue(0)
    p.eixo.definir_valor(aju.EM_Y)
    j._campos_do_ajuste()  # noqa: SLF001
    assert p.papeis() == (aju.PECAS,) and j.quadro_3d.previa == [(pytest.approx((10.0, 0.5, -23.0)), pytest.approx((10.0, 4.0, -23.0)))]
    p.eixo.definir_valor(aju.EIXO_2)
    j._campos_do_ajuste()  # noqa: SLF001
    assert j.papel == aju.PONTOS and j.quadro.ferramenta == qd.AJUSTE_2


# --- MET.42: recorte na ponta e corte no SCU ----------------------------------------------------------------------------
def test_recorte_na_ponta_pelo_clique(j):
    assert j.acoes[lgm.NA_PONTA].isEnabled()
    j.usar(lgm.NA_PONTA)
    clicar(j, (23.0, 3.6, 10.0))                              # perto do fim da barra
    assert j.painel_ligacao.valores()["ponta"] == lgm.NO_FIM and j.quadro_3d.previa and j.painel_ligacao.botao_aplicar.isEnabled()
    clicar(j, (23.0, 0.9, 10.0))                              # e na mesma peça, a outra ponta
    assert j.painel_ligacao.valores()["ponta"] == lgm.NO_INICIO and j.selecao == {j.g.chega.id}
    assert j.aplicar_ligacao()
    [x] = j.edificio.ligacoes_metalicas
    assert (x.tipo, x.pecas, x.recortes[0][1][1]) == (lgm.NA_PONTA, [j.g.chega.id], pytest.approx(0.5))
    j.usar(lgm.NA_PONTA)
    clicar(j, (23.0, 0.9, 10.0))                              # a ponta que já tem o recorte se abre
    assert j.ligacao is not None and j.ligacao.id == x.id and j.tipo_da_ligacao == ""
    j.usar(lgm.NA_PONTA)
    clicar(j, (23.0, 3.6, 10.0))                              # a outra recebe um novo
    assert j.aplicar_ligacao() and len(j.edificio.ligacoes_metalicas) == 2


def test_cortar_no_scu_pela_barra(j):
    j.usar(aju.SCU)
    j.mudar_scu("peca")
    clicar(j, (23.0, 3.0, 10.0))
    j.mudar_scu("girarX", math.radians(30))
    onde = j.scu.origem[1]
    j.usar(aju.CORTAR)
    assert j.quadro_3d.scu is j.scu and not j.painel_ajuste.botao.isEnabled()
    clicar(j, (23.0, 1.5, 10.0))
    assert j.escolhido[aju.PECAS] == [j.g.chega.id] and j.quadro_3d.previa and j.painel_ajuste.resumo.text() == "1 perfil."
    assert j.painel_ajuste.botao.text() == "Cortar"
    j.painel_ajuste.botao.click()
    [x] = j.edificio.ligacoes_metalicas
    assert x.parametros["ponta"] == lgm.NO_FIM and x.parametros["recuo"] == pytest.approx(1000 * (4.0 - onde), abs=0.01)
    assert abs(math.degrees(x.parametros["inclina_altura"])) == pytest.approx(30.0, abs=1e-4)


# --- MET.42d: abertura na alma --------------------------------------------------------------------------------------------
def test_abertura_na_alma_pelo_clique(j):
    assert j.acoes[lgm.ABERTURA].isEnabled()
    j.usar(lgm.ABERTURA)
    q = QPointF(j.quadro._ponto_na_tela((22.0, 0.0, 10.0)))  # noqa: SLF001
    j._passou((q.x(), q.y()))  # noqa: SLF001
    j._mostrar_fantasma()  # noqa: SLF001
    linhas, ponto, texto = j.quadro_3d.editor.fantasma
    assert linhas and ponto[0] == pytest.approx(22.0, abs=0.05) and "Não cabe" not in texto
    clicar(j, (22.0, 0.0, 10.0))
    assert j.selecao == {j.g.apoio.id} and j.quadro_3d.previa and "1 abertura na alma" in j.painel_ligacao.resumo.text()
    assert j.aplicar_ligacao()
    [x] = j.edificio.ligacoes_metalicas
    assert (x.tipo, x.pecas, len(x.aberturas)) == (lgm.ABERTURA, [j.g.apoio.id], 1)
    assert x.parametros["de"] == lgm.NO_INICIO and x.parametros["posicao"] == pytest.approx(2000.0, abs=50.0)
    j.usar(lgm.ABERTURA)
    clicar(j, (25.0, 0.0, 10.0))                              # outro ponto da mesma peça: uma nova, com os valores de antes
    assert j.ligacao is None and j.aplicar_ligacao() and len(j.edificio.ligacoes_metalicas) == 2
    j.usar(lgm.ABERTURA)
    clicar(j, (22.0, 0.0, 10.0))                              # em cima da primeira: ela se abre para mudar
    assert j.ligacao is not None and j.ligacao.id == x.id and j.tipo_da_ligacao == ""


def test_o_clique_escolhe_a_abertura_que_esta_embaixo_do_cursor(j):
    b = j.g.apoio.id
    por = lambda **k: j.executor(lgm.lancar(j.edificio, gl.candidatas(  # noqa: E731
        j.edificio, lgm.ABERTURA, [b], {**lgm.padroes(lgm.ABERTURA), "de": lgm.NO_INICIO, "diametro": 80.0, **k})))
    por(posicao=2000.0, excentricidade=-70.0)
    j.usar(lgm.ABERTURA)
    clicar(j, (22.0, 0.0, 10.07))                             # acima da que existe: é uma nova
    assert j.ligacao is None and j.tipo_da_ligacao == lgm.ABERTURA and j.painel_ligacao.valores()["posicao"] == pytest.approx(2000.0, abs=50.0)
    por(posicao=2000.0, excentricidade=70.0)
    baixo, cima = j.edificio.ligacoes_metalicas
    por(posicao=2900.0)
    for onde, x in (((22.0, 0.0, 10.07), cima), ((22.0, 0.0, 9.93), baixo), ((22.92, 0.0, 10.0), j.edificio.ligacoes_metalicas[2])):
        j.usar(lgm.ABERTURA)
        clicar(j, onde)
        assert j.ligacao is not None and j.ligacao.id == x.id


def test_abertura_na_alma_que_nao_cabe_avisa(j):
    j.usar(lgm.ABERTURA)
    clicar(j, (20.0, 0.0, 10.0))                              # na ponta da peça
    assert not j.painel_ligacao.botao_aplicar.isEnabled() or not j.aplicar_ligacao()
    assert not j.edificio.ligacoes_metalicas
