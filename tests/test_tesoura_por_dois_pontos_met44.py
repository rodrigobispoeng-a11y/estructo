"""MET.44: a tesoura por dois pontos marcados no 3D, com o painel aberto depois do segundo. As medidas esperadas são contas à mão com a geometria do galpão de
`test_macros_metalicas_met20d`: pórticos de 12 m a cada 5 m, pilares de 6 m."""
import copy
import math

import pytest
from test_macros_metalicas_met20d import H, VAO, _galpao

from estructo.aplicacoes import tesoura_por_pontos as tp
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj

A, B = (0.0, 0.0, H), (VAO, 0.0, H)


def _valores(**outros):
    return {**cj.padroes(cj.TESOURA), **outros}


def _barras(e, a, b, **outros):
    return cj.gerar(tp.macro(e, a, b, _valores(**outros)), e.barras_metalicas, **cj.entorno(e))


# --- a macro pelos dois pontos ----------------------------------------------------------------------------------------
def test_entre_pilares_repete_nos_porticos_iguais():
    _p, e = _galpao()
    v = tp.pelos_apoios(e, A, B, _valores())
    assert (v["quantidade"], abs(v["afastamento"])) == (4, 5.0)
    ys = {round(x.inicio[1], 6) for x in cj.gerar(tp.macro(e, A, B, v), e.barras_metalicas, **cj.entorno(e)).values()}
    assert ys == {0.0, 5.0, 10.0, 15.0}                     # para dentro do galpão, e não para fora


def test_do_ultimo_portico_repete_para_dentro():
    _p, e = _galpao()
    a, b = (VAO, 15.0, H), (0.0, 15.0, H)
    c = tp.macro(e, a, b, tp.pelos_apoios(e, a, b, _valores()))
    assert {round(x.inicio[1], 6) for x in cj.gerar(c, e.barras_metalicas, **cj.entorno(e)).values()} == {0.0, 5.0, 10.0, 15.0}


@pytest.mark.parametrize("a, b", [((3.0, 0.0, 6.0), (9.0, 0.0, 6.0)), ((1.0, 2.0, 8.0), (4.0, 6.0, 8.0))])
def test_fora_dos_pilares_sai_uma_so(a, b):
    _p, e = _galpao()
    assert tp.pelos_apoios(e, a, b, _valores(quantidade=4))["quantidade"] == 1


def test_a_ordem_dos_cliques_nao_muda_a_tesoura():
    _p, e = _galpao()
    ida, volta = (tp.macro(e, *q, _valores()) for q in ((A, B), (B, A)))
    assert (ida.pontos, ida.u, ida.normal) == (volta.pontos, volta.u, volta.normal)
    # a de uma água sobe para o segundo: 0,50 no primeiro e 0,50 + 10 % de 12 m no outro
    b = _barras(e, B, A, contorno=cj.UMA_AGUA)["BS1"]
    assert {(round(x[0], 6), round(x[2], 6)) for x in (b.inicio, b.fim)} == {(12.0, 6.5), (0.0, 7.7)}


def test_no_espaco_de_vies_em_planta():
    _p, e = _galpao()
    a, b = (1.0, 2.0, 8.0), (4.0, 6.0, 8.0)                  # 3-4-5: vão de 5 m
    barras = _barras(e, a, b)
    pontas = [q for x in barras.values() for q in (x.inicio, x.fim)]
    assert all(abs(4.0 * (x - 1.0) - 3.0 * (y - 2.0)) < 1e-6 for x, y, _z in pontas)          # todas no plano dos dois pontos
    assert max(z for *_xy, z in pontas) == pytest.approx(8.0 + 0.5 + 0.10 * 2.5)
    assert {barras["BI1"].inicio, barras["BI1"].fim} == {a, b}


def test_nao_repete_onde_falta_o_pilar_de_um_dos_apoios():
    """Um pilar só no oitão, no meio do vão: a tesoura dele até o canto não tem onde se apoiar nos outros pórticos."""
    _p, e = _galpao()
    meio = copy.deepcopy(e.pilares[0])
    meio.id, meio.nome, meio.x, meio.y = "oitao", "P99", VAO / 2, 0.0
    e.pilares.append(meio)
    assert tp.porticos(e, A, (VAO / 2, 0.0, H))[0] == 1 and tp.porticos(e, A, B)[0] == 4


def test_cotas_diferentes_pedem_banzos_paralelos():
    _p, e = _galpao()
    a, b = (0.0, 0.0, 6.0), (12.0, 0.0, 7.5)
    v = tp.pelos_apoios(e, a, b, _valores(trelicado="Fink"))
    assert v["contorno"] == cj.PARALELOS and v["trelicado"] in cj.opcoes(cj.TESOURA, "trelicado", v)
    barras = cj.gerar(tp.macro(e, a, b, {**v, "quantidade": 1}), e.barras_metalicas, **cj.entorno(e))
    assert (barras["BI1"].inicio, barras["BI1"].fim) == (a, b)
    assert barras["BS1"].inicio == pytest.approx((0.0, 0.0, 6.5)) and barras["BS1"].fim == pytest.approx((12.0, 0.0, 8.0))
    assert tp.pelos_apoios(e, a, b, _valores(contorno=cj.UMA_AGUA))["contorno"] == cj.UMA_AGUA


def test_apoios_na_mesma_vertical_nao_tem_previa():
    _p, e = _galpao()
    assert tp.previa(e, A, (0.0, 0.0, 9.0), _valores()) == [] == tp.previa(e, A, (0.3, 0.0, H), _valores())
    assert len(tp.previa(e, A, B, _valores())) == 20        # 9 montantes, 8 diagonais e 3 banzos, uma tesoura só


# --- na tela ----------------------------------------------------------------------------------------------------------
@pytest.fixture
def tela(qtbot):
    from PySide6.QtCore import QPoint, Qt

    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    p, e = _galpao()
    j.definir_projeto(p)
    w = j.abrir_macro_metalica(cj.TESOURA)
    qtbot.waitExposed(w)
    w.quadro.grab()

    def clicar(ponto):
        q = w.quadro_3d._t(ponto)
        qtbot.mouseClick(w.quadro_3d, Qt.MouseButton.LeftButton, pos=QPoint(round(q.x()), round(q.y())))
    return j, e, w, clicar


def test_dois_cliques_no_topo_dos_pilares_abrem_o_painel(tela):
    j, e, w, clicar = tela
    assert w.em_3d and w.painel.isHidden() and w.rotulo_instrucao.text().startswith("Marque os dois apoios da tesoura em qualquer lugar")
    clicar(A)
    assert w.quadro_3d.marcados == [A] and w.painel.isHidden()
    clicar(B)
    assert not w.painel.isHidden() and not e.barras_metalicas                # aberto, e nada criado ainda
    assert "vão de 12,00 m, na cota 6,00" in w.painel.como.text()
    assert w.painel.valores()["quantidade"] == 4 and len(w.quadro_3d.previa) == 80
    w.painel.campos["quantidade"].setValue(1)
    w.painel.campos["altura"].definir_valor(1.0)
    w.painel._ao_mudar()
    assert len(w.quadro_3d.previa) < 80 and w.painel.botao_aplicar.text() == "Criar"
    w.painel.botao_aplicar.click()
    [c] = e.conjuntos_metalicos
    assert w.em_3d and w.macro is c and c.parametros["altura"] == 1.0 and c.pontos == [A, B]
    assert w.painel.botao_aplicar.text() == "Aplicar" and w.quadro_3d.previa == [] and w.selecao == set(c.barras.values())
    # ajustar sem sair do 3D, e desfazer a criação fecha o painel
    w.painel.campos["altura"].definir_valor(1.5)
    w.painel._ao_mudar()
    assert w.quadro_3d.previa
    w.painel.botao_aplicar.click()
    assert w.em_3d and e.conjuntos_metalicos[0].parametros["altura"] == 1.5
    j.desfazer_modelo()
    j.desfazer_modelo()
    w.recarregar()
    assert not e.conjuntos_metalicos and w.painel.isHidden() and w.quadro_3d.previa == []


def test_esc_volta_a_marcar_e_outros_dois_pontos_trocam_os_apoios(tela):
    _j, e, w, clicar = tela
    clicar(A)
    clicar(B)
    w.painel.campos["painel"].definir_valor(2.0)
    w.painel._ao_mudar()
    for p in ((0.0, 5.0, H), (VAO, 5.0, H)):
        clicar(p)
    assert w.apoios == ((0.0, 5.0, H), (VAO, 5.0, H)) and w.painel.valores()["painel"] == 2.0
    w._esc()
    assert w.painel.isHidden() and not w.apoios and w.quadro_3d.previa == [] and w.tipo_da_macro == cj.TESOURA
    clicar(A)
    w._esc()
    assert w.quadro_3d.marcados == [] and w.tipo_da_macro == cj.TESOURA
    w._esc()
    assert w.quadro_3d.ferramenta == "selecionar" and not w.tipo_da_macro and not e.conjuntos_metalicos


def test_trocar_os_apoios_guarda_o_que_o_usuario_escolheu_e_larga_o_que_o_programa_pos(tela):
    _j, _e, w, clicar = tela
    clicar(A)
    clicar(B)
    w.painel.campos["quantidade"].setValue(2)
    w.painel._ao_mudar()
    for p in (A, (VAO, 0.0, H + 2.0)):                       # o segundo, dois metros acima, por engano
        w.quadro_3d.marcar(p)
    v = w.painel.valores()
    assert v["contorno"] == cj.PARALELOS and v["quantidade"] == 2
    for p in (A, B):
        clicar(p)
    v = w.painel.valores()
    assert v["contorno"] == cj.DUAS_AGUAS and v["quantidade"] == 2
    w._esc()
    w.usar(cj.TESOURA)                                        # começar de novo esquece a repetição escolhida
    for p in (A, B):
        clicar(p)
    assert w.painel.valores()["quantidade"] == 4


def test_pontos_digitados_em_cotas_diferentes(tela):
    _j, e, w, _clicar = tela
    for texto in ("2;1;9", "8;9;10,5"):                      # 6-8-10: vão de 10 m
        w.coordenada.setText(texto)
        w._ponto_digitado()
    assert "vão de 10,00 m em planta, da cota 9,00 à 10,50" in w.painel.como.text()
    assert w.painel.valores()["contorno"] == cj.PARALELOS and w.painel.botao_aplicar.isEnabled()
    w.painel.campos["contorno"].definir_valor(cj.DUAS_AGUAS)
    w.painel._ao_mudar()
    assert not w.painel.botao_aplicar.isEnabled() and "mesma cota" in w.painel.resumo.text()
    w.painel.campos["contorno"].definir_valor(cj.PARALELOS)
    w.painel._ao_mudar()
    w.painel.botao_aplicar.click()
    [c] = e.conjuntos_metalicos
    assert c.pontos == [(2.0, 1.0, 9.0), (8.0, 9.0, 10.5)] and math.hypot(*c.normal) == pytest.approx(1.0)


def test_apoio_em_cima_do_outro_pede_outro_segundo_ponto(tela):
    _j, _e, w, clicar = tela
    clicar(A)
    w.quadro_3d.marcar((0.0, 0.0, 9.0))
    assert w.painel.isHidden() and w.quadro_3d.marcados == [A]
    clicar(B)
    assert w.apoios == (A, B)


def test_trocar_de_ferramenta_ou_de_vista_larga_os_apoios(tela):
    _j, _e, w, clicar = tela
    clicar(A)
    clicar(B)
    w.usar("barra")
    assert w.painel.isHidden() and not w.apoios and w.quadro_3d.previa == []
    w.usar(cj.TESOURA)
    clicar(A)
    clicar(B)
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Pilares P1, P2"))
    assert not w.em_3d and not w.apoios and w.painel.isVisible()           # na vista plana, o painel antes dos pontos, como era
    assert w.quadro_plano.ferramenta == "macro"
    w.abrir_3d()
    assert w.painel.isHidden() and w.quadro_3d.ferramenta == "macro"


def test_clicar_na_tesoura_no_3d_abre_os_valores_dela(tela):
    _j, e, w, clicar = tela
    clicar(A)
    clicar(B)
    w.painel.botao_aplicar.click()
    w._peca_clicada_3d(e.pilares[0].id, False)
    assert w.macro is None and w.painel.isHidden() and len(w.quadro_3d.previa) == 1          # só a da cópia do pilar, a 6 m dele
    w._peca_clicada_3d(e.conjuntos_metalicos[0].barras["1|BS1"], False)
    assert w.macro is e.conjuntos_metalicos[0] and not w.painel.isHidden()
    w._nos_escolhidos([w.quadro_3d.conteudo.nos[0].ponto], False)
    assert w.macro is None and w.painel.isHidden() and not w.painel_nos.isHidden()


def test_com_a_janela_aberta_a_tesoura_fica_na_vista_em_uso(tela):
    j, _e, w, _clicar = tela
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Pilares P1, P2"))
    assert j.abrir_macro_metalica(cj.TESOURA) is w and not w.em_3d


def test_a_macro_do_3d_e_a_mesma_da_vista_plana():
    """O mesmo par de apoios pelos dois caminhos dá as mesmas barras."""
    _p, e = _galpao()
    outro = copy.deepcopy(e)
    v = tp.pelos_apoios(e, A, B, _valores())
    cm.aplicar(e, cj.lancar(e, tp.macro(e, B, A, v)))
    cm.aplicar(outro, cj.lancar(outro, cj.ConjuntoMetalico("TS1", cj.TESOURA, [A, B], (1.0, 0.0, 0.0), (0.0, -1.0, 0.0), [], {**v, "afastamento": -5.0})))
    assert sorted((b.nome, b.inicio, b.fim, b.perfil, round(b.angulo, 9)) for b in e.barras_metalicas) == \
        sorted((b.nome, b.inicio, b.fim, b.perfil, round(b.angulo, 9)) for b in outro.barras_metalicas)
