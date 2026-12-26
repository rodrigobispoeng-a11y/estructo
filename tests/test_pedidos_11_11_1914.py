"""J.18: pedidos de 11/11/2026 19h14–19h30 (copiar planta, filtro de seleção na caixa, brilho ciano do pilar, brilho
de abertura e furo de viga, anotação editável no modo fôrmas, barra do 3D, hachura de desenho)."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor

from estructo.modelo import comandos as cm
from tests.test_cortes_edicao import _janela, _pixel
from tests.test_vista_planta import _pav
from tools.exemplo_3d import edificio_exemplo


# ---- copiar planta (19h14) ---------------------------------------------------------------------------------------------
# Oráculo (manual): as vigas e lajes do Tipo vão para a planta imediatamente acima (pela cota) com os mesmos pontos;
# o número de vigas da de cima cresce pelo número de vigas do Tipo; apoios e contornos apontam para as cópias.

def test_copiar_planta_para_a_de_cima_nas_mesmas_coordenadas():
    ed = edificio_exemplo()
    tipo = _pav(ed, "Tipo")
    acima = cm.pavimento_acima(ed, tipo.id)
    assert acima is not None and acima.cota > tipo.cota
    assert all(p.cota <= tipo.cota or p.cota >= acima.cota for p in ed.pavimentos)
    nv, nl = len(acima.vigas), len(acima.lajes)
    dif = cm.copiar_planta(ed, tipo.id, ["Vigas", "Lajes"])
    cm.aplicar(ed, dif)
    assert len(acima.vigas) == nv + len(tipo.vigas) and len(acima.lajes) == nl + len(tipo.lajes)
    copias = acima.vigas[nv:]
    assert [v.pontos for v in copias] == [v.pontos for v in tipo.vigas]
    assert not {v.id for v in copias} & {v.id for v in tipo.vigas}
    ids_copias = {v.id for v in copias}
    for laje in acima.lajes[nl:]:
        assert all(i in ids_copias or i not in {v.id for v in tipo.vigas} for i in laje.vigas_contorno)


def _montar_relacoes():
    """Tipo com relações de verdade (o exemplo não as tem): apoios da V1 nos pilares de y = 0, contorno da laje, abertura
    na laje, furo na V1 e uma cota amarrada a uma face da V1 e a um pilar; a Cobertura vazia para receber a cópia."""
    from estructo.desenho.cotas import mapa_de_ancoras
    from estructo.modelo import Abertura, DesenhoPlanta, FuroViga, Obra, Projeto
    ed = edificio_exemplo()
    hist = cm.Historico(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    tipo, cob = _pav(ed, "Tipo"), _pav(ed, "Cobertura")
    for lista in ("vigas", "lajes", "aberturas", "furos_viga", "desenhos", "bordos"):
        getattr(cob, lista).clear()
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    pilares_y0 = [p.id for p in ed.pilares if abs(p.y) < 1e-9]
    v1.apoios = list(pilares_y0)
    vertical = next(v for v in tipo.vigas if abs(v.pontos[0][0] - v.pontos[1][0]) < 1e-9)
    laje = tipo.lajes[0]
    laje.vigas_contorno = [v1.id, vertical.id]
    cx = sum(q[0] for q in laje.contorno) / len(laje.contorno)
    cy = sum(q[1] for q in laje.contorno) / len(laje.contorno)
    tipo.aberturas.append(Abertura("A9", laje_id=laje.id, contorno=[(cx - .2, cy - .2), (cx + .2, cy - .2),
                                                                     (cx + .2, cy + .2), (cx - .2, cy + .2)]))
    tipo.furos_viga.append(FuroViga("F1", viga_id=v1.id, posicao=3.0, largura=0.15))
    m = mapa_de_ancoras(ed, tipo)
    kv = next(k for k in m if k.startswith(v1.id) and "f" in k.split("|")[1])
    kp = next(k for k in m if k.split("|")[0] in pilares_y0)
    tipo.desenhos.append(DesenhoPlanta("Cota linear", "CT1", pontos=[m[kv], m[kp], (m[kv][0], -1.0)],
                                       ancoras=[kv, kp]))
    return ed, hist, tipo, cob, v1, laje, kv, kp


def test_copiar_planta_leva_as_relacoes_para_as_copias():
    # Oráculo (manual): cada relação entre elementos copiados aponta para a cópia; o pilar (do edifício) que sobe com a
    # cópia continua sendo o mesmo; o nome repetido na planta de cima ganha um apóstrofo.
    from estructo.desenho.cotas import mapa_de_ancoras
    from estructo.modelo import Viga
    ed, hist, tipo, cob, v1, laje, kv, kp = _montar_relacoes()
    cob.vigas.append(Viga("V1", pontos=[(30.0, 30.0), (34.0, 30.0)]))     # longe de tudo, só para o nome repetir
    hist.executar(cm.copiar_planta(ed, tipo.id, list(cm.GRUPOS_COPIAR_PLANTA)))
    copia_v1 = next(v for v in cob.vigas if v.nome == "V1'")
    assert copia_v1.pontos == v1.pontos and copia_v1.id != v1.id
    assert copia_v1.apoios == v1.apoios                                  # pilares: os mesmos
    copia_laje = next(x for x in cob.lajes if x.nome == laje.nome)
    ids_cob = {v.id for v in cob.vigas}
    assert len(copia_laje.vigas_contorno) == 2 and set(copia_laje.vigas_contorno) <= ids_cob
    assert copia_v1.id in copia_laje.vigas_contorno
    assert cob.aberturas[0].laje_id == copia_laje.id
    assert cob.furos_viga[0].viga_id == copia_v1.id
    cota = next(d for d in cob.desenhos if d.nome == "CT1")
    assert cota.ancoras[0].split("|")[0] == copia_v1.id and cota.ancoras[1] == kp
    mc = mapa_de_ancoras(ed, cob)
    assert all(a in mc for a in cota.ancoras)
    hist.desfazer()
    assert len(cob.vigas) == 1 and not cob.lajes and not cob.furos_viga


def test_copiar_planta_com_excecao_de_repeticao_leva_a_definicao_base():
    # Revisão do J.18: a exceção da 2ª repetição do Tipo é da planta de origem; a cópia leva a viga base, sem ela.
    from estructo.modelo import pavimento_tipo as pt
    ed, hist, tipo, cob, v1, *_ = _montar_relacoes()
    hist.executar(pt.alterar_ocorrencia(ed, v1.id, tipo.id, 2, h=0.6))
    assert v1.excecoes
    hist.executar(cm.copiar_planta(ed, tipo.id, ["Vigas"]))
    copia = next(v for v in cob.vigas if v.nome == "V1")
    assert copia.excecoes == {} and copia.h == v1.h


def test_copiar_cota_solta_no_ponto_atual_quando_o_medido_nao_vai():
    # Revisão do J.18: cota amarrada à V1 (que fica) sai solta onde a V1 está agora (não nos pontos gravados antes de
    # a V1 andar); amarrada a pilar que não chega à planta de cima, também se solta.
    from estructo.desenho.cotas import mapa_de_ancoras, pontos_da_cota
    from estructo.modelo import DesenhoPlanta
    ed, hist, tipo, cob, v1, laje, kv, kp = _montar_relacoes()
    original = tipo.desenhos[-1]
    hist.executar(cm.mover(ed, [v1.id], 0.0, 0.5))
    atuais = pontos_da_cota(original, mapa_de_ancoras(ed, tipo))[0]
    hist.executar(cm.copiar_planta(ed, tipo.id, ["Textos, cotas e desenhos"]))
    copia = next(d for d in cob.desenhos if d.nome == "CT1")
    assert copia.ancoras[0] == ""
    assert copia.ancoras[1] == kp and kp in mapa_de_ancoras(ed, cob)   # o pilar morre na Cobertura: está lá
    assert copia.pontos[0] == pytest.approx(tuple(atuais[0]))
    assert copia.pontos[0][1] == pytest.approx(v1.pontos[0][1] + (atuais[0][1] - v1.pontos[0][1]))
    # Cobertura → Reservatório: o pilar do canto não sobe
    reserv = cm.pavimento_acima(ed, cob.id)
    mc = mapa_de_ancoras(ed, cob)
    p0 = next(p for p in ed.pilares if abs(p.x) < 1e-9 and abs(p.y) < 1e-9)
    assert reserv.id not in [q.id for q in __import__("estructo.modelo.elementos", fromlist=["x"]).plantas_do_pilar(
        ed, p0)]
    kc = next(k for k in mc if k.startswith(p0.id))
    hist.executar(cm.criar(ed, DesenhoPlanta("Cota linear", "CT9", pontos=[mc[kc], (5.0, 0.0), (0.0, -1.0)],
                                             ancoras=[kc, ""]), cob.id))
    hist.executar(cm.copiar_planta(ed, cob.id, ["Textos, cotas e desenhos"]))
    c9 = next(d for d in reserv.desenhos if d.nome == "CT9")
    assert c9.ancoras == ["", ""] and c9.pontos[0] == pytest.approx(tuple(mc[kc]))


def test_copiar_planta_nao_vale_para_pilares_e_ultima_recusa():
    # pedido de 11/11/2026 20h52: o Copiar planta não vale para pilares; nenhum pilar muda, nem o que morre na planta
    import copy
    ed = edificio_exemplo()
    ordem = sorted(ed.pavimentos, key=lambda p: p.cota)
    ultimo = ordem[-1]
    with pytest.raises(cm.ComandoRecusado):
        cm.copiar_planta(ed, ultimo.id, ["Vigas"])
    assert "Pilares" not in cm.GRUPOS_COPIAR_PLANTA
    assert all("Pilar" not in tipos for tipos in cm.GRUPOS_COPIAR_PLANTA.values())
    with pytest.raises(cm.ComandoRecusado):                 # o nome antigo não copia nada
        cm.copiar_planta(ed, ordem[0].id, ["Pilares"])
    pilar = next(p for p in ed.pilares if p.morre_pavimento_id and p.morre_pavimento_id != ultimo.id)
    planta = next(p for p in ordem if p.id == pilar.morre_pavimento_id)
    antes = copy.deepcopy(ed.pilares)
    for v in list(cm.pavimento_acima(ed, planta.id).vigas):     # sem colisão com as de cima
        cm.pavimento_acima(ed, planta.id).vigas.remove(v)
    dif = cm.copiar_planta(ed, planta.id, list(cm.GRUPOS_COPIAR_PLANTA))
    assert not dif.alterados and all(e.tipo != "Pilar" for e in dif.criados)
    cm.aplicar(ed, dif)
    assert ed.pilares == antes


def test_botao_copiar_planta_com_a_janela(qtbot, monkeypatch):
    # O Tipo copiado sobre a Cobertura repete as vigas que já estão lá: a consistência (C-02) recusa e nada muda.
    janela, _planta, ed, tipo = _janela(qtbot)
    acima = cm.pavimento_acima(ed, tipo.id)
    n = len(acima.vigas)
    monkeypatch.setattr(janela, "abrir_janela_copiar_planta", lambda j: ["Vigas"])
    janela.registro.executar("modelagem.copiar_planta")
    assert len(acima.vigas) == n
    # Sem as vigas da de cima, a cópia entra inteira e se desfaz num passo.
    for v in list(acima.vigas):
        acima.vigas.remove(v)
    acima.lajes.clear()
    janela.registro.executar("modelagem.copiar_planta")
    assert len(acima.vigas) == len(tipo.vigas)
    janela.pilha_desfazer.undo()
    assert len(acima.vigas) == 0


# ---- filtro de seleção na caixa (19h16) --------------------------------------------------------------------------------

def test_filtro_so_pilares_vale_na_caixa_e_no_clique(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    planta.enquadrar()
    janela.definir_filtro_selecao(("Pilares",))
    pegos = []
    planta.caixaSelecionou.connect(lambda ids, ad: pegos.extend(ids))
    planta._caixa = (_pixel(planta, -3.0, 13.0), False, "")
    planta.soltar_caixa(_pixel(planta, 17.0, -3.0))
    pilares = {p.id for p in ed.pilares}
    assert pegos and set(pegos) <= pilares
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    assert planta.elemento_em(_pixel(planta, 7.0, 0.0)) != v1.id
    janela.definir_filtro_selecao(("Pilares", "Vigas", "Lajes", "Fundações", "Cargas", "Cotas e textos"))
    assert planta.elemento_em(_pixel(planta, 7.0, 0.0)) == v1.id


# ---- brilho (19h17, 19h29, 19h30) --------------------------------------------------------------------------------------

def test_brilho_do_pilar_e_brilho_no_furo_e_na_abertura(qtbot):
    from estructo_ui.planta.vista import COR_BRILHO_PILAR
    janela, planta, ed, tipo = _janela(qtbot)
    planta.enquadrar()
    p1 = next(p for p in ed.pilares if abs(p.x) < 1e-9 and abs(p.y) < 1e-9)
    for _ in range(12):
        planta.zoom_em(_pixel(planta, 0.0, 0.0), 1.25)
    planta.atualizar_brilho(_pixel(planta, 0.0, 0.0))
    assert planta.brilho_id == p1.id
    # IU.F88 (14/12/2026, referência do TQS): o quadrado do pilar é branco (petróleo no fundo claro) e quase cheio
    from estructo_ui.planta.comum import ALFA_BRILHO_PILAR
    cor = planta.brilho.brush().color()
    assert cor.alpha() == ALFA_BRILHO_PILAR
    del COR_BRILHO_PILAR
    planta.enquadrar()
    planta.atualizar_brilho(_pixel(planta, 7.0, 0.0))
    assert planta.brilho.brush().color().alpha() != ALFA_BRILHO_PILAR       # a viga: como era
    from estructo.modelo import FuroViga
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    furo = FuroViga("F1", viga_id=v1.id, posicao=3.0, largura=0.15)
    janela._executar_dominio(cm.criar(ed, furo, tipo.id))
    contorno = planta.contornos_furo_viga[furo.id]
    cx = sum(q[0] for q in contorno) / len(contorno)
    cy = sum(q[1] for q in contorno) / len(contorno)
    for _ in range(10):
        planta.zoom_em(_pixel(planta, cx, cy), 1.25)
    planta.atualizar_brilho(_pixel(planta, cx, cy))
    assert planta.brilho_id == furo.id and planta.brilho.isVisible()
    if tipo.aberturas:
        ab = tipo.aberturas[0]
        planta.enquadrar()
        fig = next(f for f in planta.figuras if f.elemento_id == ab.id)
        ax = sum(q[0] for q in fig.contornos[0]) / len(fig.contornos[0])
        ay = sum(q[1] for q in fig.contornos[0]) / len(fig.contornos[0])
        planta.atualizar_brilho(_pixel(planta, ax, ay))
        assert planta.brilho_id == ab.id


# ---- barra do 3D (19h20) e anotação nas fôrmas (19h20: em test_esquema_vista) ----------------------------------------

def test_barra_3d_so_ferramentas_da_vista(qtbot):
    from estructo_ui.vista3d.widget import Vista3D
    v = Vista3D()
    qtbot.addWidget(v)
    v.carregar(edificio_exemplo())
    assert tuple(v.botoes_flutuantes) == ("vista", "visibilidade", "exibicao", "corte", "medir", "enquadrar")
    v.fechar()


# ---- hachura (19h27) ---------------------------------------------------------------------------------------------------

def test_hachura_so_no_modo_formas_por_retangulo_e_poligono(qtbot, monkeypatch):
    from estructo.modelo.elementos import validar_desenho
    janela, planta, ed, tipo = _janela(qtbot)
    assert not planta.modo_plotagem
    monkeypatch.setattr(janela, "perguntar_hachura", lambda: ("Cruzada", "#FF0000", 0.5))
    assert janela.iniciar_anotacao("hachura") and planta.comando == "hachura"
    assert planta.modo_plotagem                                     # 22/11/2026: o comando abre o modo fôrmas
    n = len(tipo.desenhos)
    planta.ponto_escolhido((1.0, 1.0))
    planta.ponto_escolhido((3.0, 2.0))
    assert planta.concluir_e_selecionar()
    h = tipo.desenhos[-1]
    assert len(tipo.desenhos) == n + 1 and h.tipo == "Hachura"
    assert h.pontos == [(1.0, 1.0), (3.0, 1.0), (3.0, 2.0), (1.0, 2.0)]        # retângulo pelos cantos opostos
    assert (h.padrao_hachura, h.cor, h.opacidade) == ("Cruzada", "#FF0000", 0.5)
    assert not validar_desenho(h, "h")
    item = planta.itens_desenho[h.id][0]
    from PySide6.QtCore import Qt
    # 22/11/2026 20h49: a tela traça as linhas do padrão do CAD (NET), com a cor e a transparência escolhidas
    padrao, = [f for f in item.childItems() if f.data(1) == "padrao_hachura"]
    assert item.brush().style() == Qt.BrushStyle.NoBrush
    assert padrao.pen().color().alphaF() == pytest.approx(0.5, abs=0.01) and padrao.pen().color().red() == 255
    janela.iniciar_anotacao("hachura")
    for q in ((5.0, 5.0), (7.0, 5.0), (6.0, 7.0)):
        planta.ponto_escolhido(q)
    assert planta.concluir_e_selecionar()
    assert tipo.desenhos[-1].pontos == [(5.0, 5.0), (7.0, 5.0), (6.0, 7.0)]
    janela.iniciar_anotacao("hachura")
    planta.ponto_escolhido((5.0, 5.0))
    assert not planta.concluir_e_selecionar()                       # um ponto só: continua pedindo


# ---- filtros de acesso rápido (19h49) ----------------------------------------------------------------------------------

def test_botoes_de_filtro_rapido_ligam_e_desligam(qtbot):
    from estructo_ui.janela_principal import TIPOS_SELECIONAVEIS
    janela, planta, ed, tipo = _janela(qtbot)
    for chave, nome in (("editar.filtro_pilares", "Pilares"), ("editar.filtro_vigas", "Vigas"),
                        ("editar.filtro_lajes", "Lajes"), ("editar.filtro_fundacoes", "Fundações"),
                        ("editar.filtro_cargas", "Cargas"), ("editar.filtro_cotas", "Cotas e textos")):
        botao = janela.ribbon.botoes[chave]
        janela.registro.executar(chave)
        assert janela.filtro_selecao == {nome} and botao.isCheckable() and botao.isChecked()
        assert all(not janela.ribbon.botoes[c].isChecked() for c in janela.ribbon.botoes
                   if c.startswith("editar.filtro_") and c != chave)
        janela.registro.executar(chave)                       # de novo: volta a todos
        assert janela.filtro_selecao == set(TIPOS_SELECIONAVEIS) and not botao.isChecked()
    janela.registro.executar("editar.filtro_pilares")
    janela.definir_filtro_selecao(("Pilares", "Vigas"))       # pelo menu: o botão desmarca
    assert not janela.ribbon.botoes["editar.filtro_pilares"].isChecked()


def test_so_anotacao_titulo_da_laje_e_marcas_de_nivel():
    # Revisão do J.18: mexer no título da laje com contorno e nas marcas de nível é anotação; o ponto da laje sem
    # contorno é o que a faz existir (C-08), então é modelagem.
    import copy
    from estructo.modelo import Laje
    com = Laje("L1", contorno=[(0, 0), (4, 0), (4, 4), (0, 4)], ponto_titulo=(2.0, 2.0))
    sem = Laje("L2", ponto_titulo=(2.0, 2.0))

    def dif(laje, **campos):
        depois = copy.deepcopy(laje)
        for k, v in campos.items():
            setattr(depois, k, v)
        return cm.Diferenca("x", "e", alterados=(cm.Entrada(laje.id, "Laje", "p", antes=laje, depois=depois),))
    assert cm.so_anotacao(dif(com, ponto_titulo=(1.0, 1.0)))
    assert cm.so_anotacao(dif(com, marcas_nivel=[(1.0, 1.0)]))
    assert not cm.so_anotacao(dif(sem, ponto_titulo=(1.0, 1.0)))
    assert not cm.so_anotacao(dif(com, contorno=[(0, 0), (5, 0), (5, 4), (0, 4)]))


def test_copiar_planta_para_o_pavimento_escolhido_na_coluna(qtbot, monkeypatch):
    """Pedido de 23/11/2026: a janela tem uma coluna com o pavimento de destino (padrão: o de cima); a cópia vai para o
    escolhido, inclusive abaixo; o destino não pode ser a própria planta."""
    from estructo_ui.janelas.copiar_planta import JanelaCopiarPlanta
    janela, _planta, ed, tipo = _janela(qtbot)
    ordem = sorted(ed.pavimentos, key=lambda p: p.cota)
    abaixo = ordem[ordem.index(tipo) - 1]
    with pytest.raises(cm.ComandoRecusado):
        cm.copiar_planta(ed, tipo.id, ["Vigas"], tipo.id)
    vistas = {}

    def escolher(j):
        vistas["itens"] = [j.lista_destino.item(i).text() for i in range(j.lista_destino.count())]
        vistas["padrao"] = j.destino()
        for i in range(j.lista_destino.count()):
            if j.lista_destino.item(i).text() == abaixo.nome:
                j.lista_destino.setCurrentRow(i)
        return ["Vigas"]
    monkeypatch.setattr(janela, "abrir_janela_copiar_planta", escolher)
    abaixo.vigas.clear()
    abaixo.lajes.clear()
    janela.registro.executar("modelagem.copiar_planta")
    assert tipo.nome not in vistas["itens"] and vistas["itens"][0] == ordem[-1].nome     # de cima para baixo
    assert vistas["padrao"] == cm.pavimento_acima(ed, tipo.id).id
    assert len(abaixo.vigas) == len(tipo.vigas)
    janela.pilha_desfazer.undo()
    assert abaixo.vigas == []
    j = JanelaCopiarPlanta("A", "B", None, [("b", "B")], "b")
    qtbot.addWidget(j)
    j.lista_destino.setCurrentRow(-1)
    assert not j.barra.botao_aplicar.isEnabled()
