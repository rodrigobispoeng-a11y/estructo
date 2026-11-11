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
    cm.desfazer(ed, dif) if hasattr(cm, "desfazer") else None


def test_copiar_planta_pilar_continua_na_de_cima_e_ultima_recusa():
    ed = edificio_exemplo()
    ordem = sorted(ed.pavimentos, key=lambda p: p.cota)
    ultimo = ordem[-1]
    with pytest.raises(cm.ComandoRecusado):
        cm.copiar_planta(ed, ultimo.id, ["Vigas"])
    pilar = next(p for p in ed.pilares if p.morre_pavimento_id and p.morre_pavimento_id != ultimo.id)
    planta = next(p for p in ordem if p.id == pilar.morre_pavimento_id)
    acima = cm.pavimento_acima(ed, planta.id)
    dif = cm.copiar_planta(ed, planta.id, ["Pilares"])
    cm.aplicar(ed, dif)
    assert pilar.morre_pavimento_id == acima.id
    assert pilar.lances[-1].pavimento_id == acima.id and (pilar.lances[-1].b, pilar.lances[-1].h) == (
        pilar.lances[-2].b, pilar.lances[-2].h)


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

def test_brilho_ciano_so_no_pilar_e_brilho_no_furo_e_na_abertura(qtbot):
    from estructo_ui.planta.vista import COR_BRILHO_PILAR
    janela, planta, ed, tipo = _janela(qtbot)
    planta.enquadrar()
    p1 = next(p for p in ed.pilares if abs(p.x) < 1e-9 and abs(p.y) < 1e-9)
    for _ in range(12):
        planta.zoom_em(_pixel(planta, 0.0, 0.0), 1.25)
    planta.atualizar_brilho(_pixel(planta, 0.0, 0.0))
    assert planta.brilho_id == p1.id
    cor = planta.brilho.brush().color()
    assert (cor.red(), cor.green(), cor.blue()) == (QColor(COR_BRILHO_PILAR).red(), QColor(COR_BRILHO_PILAR).green(),
                                                    QColor(COR_BRILHO_PILAR).blue())
    planta.enquadrar()
    planta.atualizar_brilho(_pixel(planta, 7.0, 0.0))
    assert planta.brilho.brush().color().rgb() != QColor(COR_BRILHO_PILAR).rgb()       # a viga: como era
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
    assert tuple(v.botoes_flutuantes) == ("vista", "visibilidade", "corte", "medir", "enquadrar")
    v.fechar()


# ---- hachura (19h27) ---------------------------------------------------------------------------------------------------

def test_hachura_so_no_modo_formas_por_retangulo_e_poligono(qtbot, monkeypatch):
    from estructo.modelo.elementos import validar_desenho
    janela, planta, ed, tipo = _janela(qtbot)
    assert not janela.iniciar_anotacao("hachura")                  # fora do modo fôrmas
    janela.registro.executar("ver.plotagem")
    monkeypatch.setattr(janela, "perguntar_hachura", lambda: ("Cruzada", "#FF0000", 0.5))
    assert janela.iniciar_anotacao("hachura") and planta.comando == "hachura"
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
    assert item.brush().style() == Qt.BrushStyle.CrossPattern and item.brush().color().alphaF() == pytest.approx(0.5, abs=0.01)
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
                        ("editar.filtro_lajes", "Lajes"), ("editar.filtro_fundacoes", "Fundações")):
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
