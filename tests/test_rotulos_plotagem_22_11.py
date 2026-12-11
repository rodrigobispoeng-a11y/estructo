"""Pedidos do Eng. Rodrigo de 21/11/2026 23h (Cuiabá):

- bloco em planta: título, dimensão em planta, HF (altura), NE (número de estacas) e Ø (diâmetro da estaca) (e, desde
  10/12/2026, a cota de arrasamento CA, D-1603);
- na plotagem, traço dos títulos 0,3 mm e das dimensões 0,2 mm (tela e DXF);
- o DXF fiel à plotagem: cubetas com os cantos arredondados também no arquivo.

Oráculo do bloco (Q.2b2, à mão): 4 estacas D = 0,50 com eixos a ±0,75 e contorno a ±1,15 → 230/230, NE=4 Ø=50."""
import pytest

from estructo import planta as pl
from estructo.fundacoes.blocos import arranjos as ar
from estructo.modelo import blocos as bl

from tests.test_bloco_q2b2 import _caso


def _bloco():
    _proj, ed, fund = _caso([(5.0, 2.0)])
    b = bl.bloco_sob_pilares(ed, fund.id, ["P1"], ar.CATALOGO[4][0], 0.5, nome="B1")
    fund.blocos.append(b)
    return ed, fund, b


def test_rotulo_do_bloco():
    ed, fund, b = _bloco()
    (f,) = [x for x in pl.figuras_da_planta(ed, fund.id) if x.tipo == "Bloco"]
    assert f.titulo == "B1" and f.dimensao == "230/230"
    # D-1603 (Eng. Rodrigo, 10/12/2026): e a cota de arrasamento embaixo. À mão: planta 0,00 − HF 0,90 + embutimento
    # 0,05 = −0,85; estacas sem comprimento → sem a cota da ponta
    assert b.altura == pytest.approx(0.90) and b.embutimento == pytest.approx(0.05)
    assert f.dimensao_superior == f"HF={round(b.altura * 100)}\nNE=4 Ø=50\nCA=-0.85m"
    assert f.posicao_rotulo == pytest.approx((6.15, 3.15))        # canto superior direito, por fora


def test_traco_dos_textos_na_plotagem(qtbot):
    from estructo_ui.planta.vista import ESPESSURA_DIMENSAO_MM, ESPESSURA_TITULO_MM, VistaPlanta
    assert (ESPESSURA_TITULO_MM, ESPESSURA_DIMENSAO_MM) == (0.30, 0.20)
    ed, fund, b = _bloco()
    v = VistaPlanta()
    qtbot.addWidget(v)
    v.carregar(ed, fund.id)
    assert v.rotulos[b.id].espessura_papel is None                 # tela: 1 px, como antes
    v.definir_estado_plotagem("formas")
    titulo = v.rotulos[b.id]
    assert titulo.espessura_papel == (0.30, pl.ALTURAS_TEXTO_MM["titulo"])
    dim, sup = v.rotulos_dim[b.id]
    assert dim.espessura_papel == sup.espessura_papel == (0.20, pl.ALTURA_TEXTO_MM)


def test_dxf_com_traco_dos_textos_e_linhas_do_bloco(qtbot):
    from estructo_ui.planta.exportar_dxf import exportar_planta_formas
    from estructo_ui.planta.vista import VistaPlanta
    ed, fund, b = _bloco()
    v = VistaPlanta()
    qtbot.addWidget(v)
    v.carregar(ed, fund.id)
    doc, _rel = exportar_planta_formas(v)
    textos = {e.dxf.text: e.dxf.lineweight for e in doc.modelspace().query("TEXT")}
    assert textos["B1"] == 30 and textos["230/230"] == 20
    assert textos["NE=4 Ø=50"] == 20 and f"HF={round(b.altura * 100)}" in textos    # uma linha por TEXT


def test_dxf_cubeta_com_cantos_arredondados(janela_planta):
    from PySide6.QtCore import QPointF

    from estructo.geometria import poligonos as pg
    from estructo_ui import enchimentos_planta as ench
    from estructo_ui.planta.exportar_dxf import exportar_planta_formas
    from tests.test_enchimentos_lajes import ITEM
    janela, planta, _ed, tipo = janela_planta
    laje = max(tipo.lajes, key=lambda x: pg.area(x.contorno) if len(x.contorno) >= 3 else 0)
    janela._enchimento = (ITEM, 0.05, 0.0)
    janela._selecionar_do_3d(frozenset({laje.id}))
    assert ench.iniciar_distribuir(janela) and planta.botao_direito(QPointF(10, 10))
    doc, _rel = exportar_planta_formas(planta)
    (bloco,) = [b for b in doc.blocks if b.name.startswith("CUBETA")][:1]
    for pol in bloco.query("LWPOLYLINE"):
        assert len(pol) > 4 * 4                                      # cada canto em vários segmentos, não chanfro


from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture)


def test_simbolo_da_estaca():
    """Figuras do Eng. Rodrigo de 21/11/2026 23h26. r = 1, variante 0 (metade de cima): leque de 180/7,5 + 1 = 25
    raios do centro ao arco (as duas bordas incluídas), cruz por fora até 1,35 e, no eixo de baixo (fora do setor),
    traço-ponto de 0,1 a 0,95. Nada passa de 1,35 do centro."""
    import math
    arestas = pl.simbolo_da_estaca(0.0, 0.0, 1.0, 0)
    raios = [t for t in arestas if t[0] == (0.0, 0.0)]
    assert len(raios) == 25 and all(math.hypot(*t[1]) == pytest.approx(1.0) and t[1][1] >= -1e-9 for t in raios)
    for d in ((1.35, 0.0), (-1.35, 0.0), (0.0, 1.35), (0.0, -1.35)):
        assert any(b == pytest.approx(d) for _a, b in arestas)
    assert any(a == pytest.approx((0.0, -0.10)) and b == pytest.approx((0.0, -0.45)) for a, b in arestas)
    assert not any(a == pytest.approx((0.0, 0.10)) for a, _b in arestas)        # no setor o eixo é o raio cheio
    assert max(math.hypot(*p) for t in arestas for p in t) == pytest.approx(1.35)
    # arco tracejado embaixo: há folgas (nenhum segmento do arco cruza 180° + 10° = 190°, primeira folga)
    arco = [t for t in arestas if all(abs(math.hypot(*p) - 1.0) < 1e-9 for p in t)]
    angulo = lambda p: math.degrees(math.atan2(p[1], p[0])) % 360      # noqa: E731
    assert not any(min(angulo(a), angulo(b)) < 185.0 < max(angulo(a), angulo(b)) for a, b in arco)


def test_variantes_por_diametro():
    """Diâmetros diferentes no edifício: do menor ao maior, metade de cima, de baixo, da esquerda, da direita e os
    quatro quadrantes; depois recomeça."""
    import math
    assert pl.variante_da_estaca(0.40, (0.30, 0.40, 0.50)) == 1
    assert pl.variante_da_estaca(0.30, (0.30, 0.40)) == 0
    assert pl.variante_da_estaca(0.90, tuple(0.1 * k for k in range(1, 10))) == 0          # a nona recomeça
    for v, quadrante in ((4, (1, 1)), (5, (-1, 1)), (6, (-1, -1)), (7, (1, -1))):
        raios = [t[1] for t in pl.simbolo_da_estaca(0, 0, 1.0, v) if t[0] == (0.0, 0.0)]
        assert len(raios) == 13
        assert all(p[0] * quadrante[0] >= -1e-9 and p[1] * quadrante[1] >= -1e-9 for p in raios)
    ed, fund, b = _bloco()
    assert pl.diametros_das_estacas(ed) == (0.5,)


def test_variante_na_figura_com_dois_blocos():
    """Dois blocos com Ø 50 e Ø 40 no edifício: o de Ø 40 (menor) com a metade de cima hachurada, o de Ø 50 com a de
    baixo."""
    import dataclasses
    ed, fund, b = _bloco()
    b2 = bl.bloco_sob_pilares(ed, fund.id, ["P1"], ar.CATALOGO[4][0], 0.5, nome="B2")
    b2.estacas = [dataclasses.replace(e, diametro=0.40) for e in b2.estacas]
    fund.blocos.append(b2)
    figs = {f.titulo: f for f in pl.figuras_da_planta(ed, fund.id) if f.tipo == "Bloco"}
    for nome, bloco, sinal in (("B1", b, -1), ("B2", b2, 1)):
        centros = {(round(cx, 9), round(cy, 9)) for _e, (cx, cy) in bl.estacas_na_planta(bloco)}
        raios = [(t[0], t[1]) for t in figs[nome].arestas if (round(t[0][0], 9), round(t[0][1], 9)) in centros]
        assert raios and all((q[1] - c[1]) * sinal >= -1e-9 for c, q in raios)


def test_arranjo_na_fundacao_so_dos_pilares_sem_posicao_gravada(qtbot):
    """23h29/23h37: o arranjo calculado na vista (plotagem) só traz o pilar que nasce no bloco e ainda não tem a
    posição gravada; com ela gravada, nada."""
    from estructo_ui.planta.vista import VistaPlanta
    ed, fund, b = _bloco()
    assert pl.fundacao_de_cada_pilar(pl.figuras_da_planta(ed, fund.id)) == {"P1": b.id}
    v = VistaPlanta()
    qtbot.addWidget(v)
    v.carregar(ed, fund.id)
    v.definir_estado_plotagem("formas")
    novos = v.arranjo_na_fundacao()
    assert set(novos) == {"P1"}
    ed.pilares[0].deslocamento_titulo_nascimento = novos["P1"]
    v.redesenhar()
    assert v.arranjo_na_fundacao() == {}


def test_ctrl_p_grava_o_arranjo_e_vale_no_modelador(qtbot):
    """Pedido de 21/11/2026 23h37: o Ctrl+P arranja o título do pilar que nasce no bloco (logo abaixo do rótulo dele,
    alinhado à esquerda) e grava no modelo (`deslocamento_titulo_nascimento`); voltando ao modelador, o título fica
    lá; um segundo Ctrl+P não mexe no que já está gravado; Ctrl+Z desfaz. Só a planta em que o pilar nasce muda."""
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    proj, ed, fund = _caso([(5.0, 2.0)])
    b = bl.bloco_sob_pilares(ed, fund.id, ["P1"], ar.CATALOGO[4][0], 0.5, nome="B1")
    fund.blocos.append(b)
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    janela.abrir_modelador(("pavimento", ed.id, fund.id))
    planta = janela.abas_centrais.currentWidget().plantas["Planta"]
    pilar = ed.pilares[0]
    assert pilar.deslocamento_titulo_nascimento is None
    janela.alternar_plotagem()
    desl = pilar.deslocamento_titulo_nascimento
    assert desl is not None and pilar.deslocamento_titulo is None
    blo = planta.rotulos[b.id]
    esquerda = blo.sceneBoundingRect().united(blo.mapRectToScene(blo.childrenBoundingRect())).left()
    assert planta.rotulos["P1"].sceneBoundingRect().left() == pytest.approx(esquerda, abs=1e-6)
    janela.alternar_plotagem()                                       # modelador: o título fica onde foi
    (fig,) = [f for f in planta.figuras if f.elemento_id == "P1" and f.camada == "ativo"]
    assert fig.campo_titulo == "deslocamento_titulo_nascimento" and planta.campo_do_titulo("P1") == fig.campo_titulo
    tipo = ed.pavimentos[1]
    (no_tipo,) = [f for f in pl.figuras_da_planta(ed, tipo.id) if f.elemento_id == "P1" and f.camada == "ativo"]
    assert no_tipo.campo_titulo == "deslocamento_titulo" and not no_tipo.titulo_movido     # o Tipo não muda
    janela.alternar_plotagem()
    assert pilar.deslocamento_titulo_nascimento == desl              # segundo Ctrl+P: nada a refazer


def test_bloco_com_a_hachura_da_sapata():
    """D-1621 (Eng. Rodrigo, 10/12/2026: «adicione hachura na planta como blocos de fundação, igual a hachura de
    sapata»): a figura do bloco leva o topo como face «clara», que a plotagem pinta de cinza com o concreto."""
    ed, fund, b = _bloco()
    (fig,) = [f for f in pl.figuras_da_planta(ed, fund.id) if f.elemento_id == b.id and f.camada == "ativo"]
    assert fig.faces == ((fig.contornos[0], "clara"),)
def test_planta_da_folha_leva_o_arranjo_do_ctrl_p_sem_gravar(qtbot):
    """D-1549 (Eng. Rodrigo, 10/12/2026, locação da OBRA-1: «Alinhe os títulos de pilares com os títulos de blocos»,
    «O ctrl + p no modelador já faz esse alinhamento»): a planta da folha (vista fora da tela, `arranjar_fundacao`)
    sai com o título do pilar alinhado à esquerda com o rótulo do bloco, embaixo dele, e o modelo não muda."""
    from estructo_ui.planta.vista import VistaPlanta
    ed, fund, b = _bloco()
    v = VistaPlanta()
    qtbot.addWidget(v)
    v.arranjar_fundacao = True
    v.carregar(ed, fund.id)
    v.definir_estado_plotagem("formas")
    blo, pil = v.rotulos[b.id], v.rotulos["P1"]
    caixa_b = blo.sceneBoundingRect().united(blo.mapRectToScene(blo.childrenBoundingRect()))
    assert pil.sceneBoundingRect().left() == pytest.approx(caixa_b.left(), abs=1e-6)
    assert pil.sceneBoundingRect().center().y() > caixa_b.bottom() - 1e-6 or \
        pil.sceneBoundingRect().center().y() < caixa_b.top() + 1e-6           # fora do rótulo do bloco
    assert ed.pilares[0].deslocamento_titulo_nascimento is None
    (resto,) = v.arranjo_na_fundacao().values()      # já arranjado na cena: o Ctrl+P não teria o que mover
    assert resto == pytest.approx((0.0, 0.0), abs=1e-9)


def test_bloco_tracejado_sem_hachura_d1741(qtbot, monkeypatch):
    """D-1741 (Eng. Rodrigo, 10/12/2026 23h21 UTC: «na planta de locação de estacas, o bloco sai tracejado e sem
    hachura»): no estilo com o contorno do bloco tracejado (o da folha da locação das estacas, D-1603) as faces cinza da
    D-1621 e o contorno cheio traçado por cima delas não entram; na planta de fôrmas de sempre continuam."""
    from estructo.desenho import estilos_plotagem as es
    from estructo_ui.planta.vista import VistaPlanta
    monkeypatch.setitem(es.PADROES, "Teste D-1741", {"Bloco.contorno": {"estilo_linha": "Tracejada"},
                                                     "Bloco.preenchimento": {"visivel": False}})

    def papeis(estilo):
        ed, fund, _b = _bloco()
        v = VistaPlanta()
        qtbot.addWidget(v)
        if estilo:
            v.estilo_plotagem_escolhido = estilo
        v.carregar(ed, fund.id)
        v.definir_estado_plotagem("formas")
        return {i.data(1) for i in v.cena.items()}
    assert {"face_sapata", "borda_por_cima"} <= papeis(None)
    assert not {"face_sapata", "borda_por_cima"} & papeis("Teste D-1741")
