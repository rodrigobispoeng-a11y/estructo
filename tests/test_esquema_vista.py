"""J.14b Esquema de plotagem na planta: estados modelador, verificação (Ctrl+Shift+V) e fôrmas (Ctrl+P).

Oráculos: o esquema padrão (D-64) e as contas do traço: em fôrmas a caneta tem a espessura impressa do nível em mm de
papel (1:50 → 0,35 mm = 0,0175 m) e o traço "Tracejada" (3 mm e 1,5 mm de papel) vale 3/0,35 e 1,5/0,35 larguras."""
import pytest
from PySide6.QtGui import QColor

from tests.test_cortes_edicao import _janela


def _v1(tipo):
    return next(v for v in tipo.vigas if v.nome == "V1")


def _nos(planta):
    return [i for i in planta.cena.items() if i.data(1) == "nos_viga"]


def _eixos(planta):
    return [i for i in planta.cena.items() if i.data(1) == "eixo"]


def test_verificacao_mostra_os_nos_e_volta(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    assert planta.estado_plotagem == "modelador" and not _nos(planta) and _eixos(planta)
    assert janela.registro.atalho("ver.verificacao") == "Ctrl+Shift+V"
    janela.registro.executar("ver.verificacao")
    assert planta.estado_plotagem == "verificacao" and _nos(planta) and _eixos(planta)
    assert any(i.data(1) == "apoio" for i in planta.cena.items())
    janela.registro.executar("ver.verificacao")
    assert planta.estado_plotagem == "modelador" and not _nos(planta)


def test_formas_pena_impressa_sem_eixo_e_sem_edicao(qtbot):
    from estructo import planta as pl
    from estructo.modelo import DesenhoPlanta
    from estructo.modelo import comandos as cm
    janela, planta, ed, tipo = _janela(qtbot)
    ed.esquema_plotagem = {"partes": {"Viga": {"face": {"formas": {"estilo_linha": "Tracejada"}}}}}
    janela.registro.executar("ver.plotagem")
    assert planta.modo_plotagem and planta.fundo_pintado() == QColor("#FFFFFF")
    assert not _eixos(planta) and not _nos(planta) and not any(i.data(1) == "apoio" for i in planta.cena.items())
    linhas = next(i for i in planta.itens[_v1(tipo).id] if i.data(1) == "linhas_viga")
    caneta = linhas.pen()
    largura = pl.altura_no_modelo(0.35, planta.escala_vista)              # nível 2 da viga: 0,35 mm
    assert not caneta.isCosmetic() and caneta.widthF() == pytest.approx(largura)
    assert caneta.color() == QColor("#000000")
    assert caneta.dashPattern() == pytest.approx([3.0 / 0.35, 1.5 / 0.35], rel=1e-6)
    # pedido de 11/11/2026 19h20: nas fôrmas a anotação se edita; a modelagem, não
    n = len(tipo.desenhos)
    assert janela._executar_dominio(cm.criar(ed, DesenhoPlanta("Texto", "T1", pontos=[(1.0, 1.0)]), tipo.id))
    assert len(tipo.desenhos) == n + 1
    v1 = _v1(tipo)
    assert janela._executar_dominio(cm.alterar(ed, v1.id, deslocamento_titulo=(0.5, 0.5)))   # posição do título
    nv = len(tipo.vigas)
    assert not janela._executar_dominio(cm.mover(ed, [v1.id], 0.0, 1.0))
    assert len(tipo.vigas) == nv and _v1(tipo).pontos[0][1] == 0.0
    assert "não edita" in janela.statusBar().currentMessage()
    janela.registro.executar("ver.plotagem")
    assert not planta.modo_plotagem and _eixos(planta)


def test_esquema_do_edificio_muda_a_cor_na_tela(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    planta.definir_fundo_escuro(True)
    ed.esquema_plotagem = {"partes": {"Viga": {"face": {"modelador": {"nivel": 1, "espessura_px": 3}}}}}
    planta.redesenhar()
    caneta = next(i for i in planta.itens[_v1(tipo).id] if i.data(1) == "linhas_viga").pen()
    assert caneta.color() == QColor("#FF0000") and caneta.isCosmetic() and caneta.widthF() == 3.0


def test_face_oculta_da_viga_tracejada_nas_formas(qtbot):
    # T.10f (Eng. Rodrigo 06/12/2026, Ronaldo V301): a face rente ao fundo da laje (viga invertida) sai tracejada, com a
    # parte própria «oculta» do esquema: nível 2 (0,35 mm) e traço «Tracejada» (3 e 1,5 mm de papel); no DXF, a layer
    # da parte (VIGA-OCULTA), com o nível 201 do TQS.
    from dataclasses import replace

    from estructo import planta as pl
    from estructo.desenho import config_dwg as cd
    from estructo_ui.planta.exportar_dxf import PARTE_DO_PAPEL
    janela, planta, ed, tipo = _janela(qtbot)
    janela.registro.executar("ver.plotagem")
    figs = [replace(f, arestas_ocultas=(((0.0, 0.1), (2.0, 0.1)),)) if f.elemento_id == _v1(tipo).id else f
            for f in planta.figuras]
    planta.redesenhar(figs)
    oculta = next(i for i in planta.itens[_v1(tipo).id] if i.data(1) == "linhas_viga_oculta")
    caneta = oculta.pen()
    assert caneta.widthF() == pytest.approx(pl.altura_no_modelo(0.35, planta.escala_vista))
    assert caneta.dashPattern() == pytest.approx([3.0 / 0.35, 1.5 / 0.35], rel=1e-6)
    assert PARTE_DO_PAPEL["linhas_viga_oculta"] == "oculta"
    camada = cd.padrao().layer("Viga", "oculta")
    assert (camada.layer, camada.nivel_tqs, camada.tipo_linha) == ("VIGA-OCULTA", 201, cd.TIPOS_LINHA_DWG["Tracejada"])
