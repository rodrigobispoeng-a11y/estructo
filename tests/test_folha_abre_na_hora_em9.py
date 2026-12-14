"""EM.9 (13/12/2026, Eng. Rodrigo: «abrir uma planta no editor leva alguns segundos [...] deixar quase instantâneo?»):
o desenho de cada documento da folha guardado já convertido para o Qt (o molde), copiado na aba; o carimbo do template
e a tarja guardados uma vez; e uma linha de fundo que prepara os moldes das folhas antes de a aba pedir.

Oráculo: o caminho de antes do EM.9 (`desenho_vista._grupo_pelo_ezdxf`: o ezdxf desenhando numa cena temporária do Qt,
com o atalho dos blocos do EM.6). O grupo copiado do molde tem de sair com os mesmos itens, na mesma ordem (tipo,
caneta, pincel e geometria exatos) e a mesma imagem, pixel a pixel. A folha inteira das obras reais foi conferida assim
na medida (OBRA-3, 36 folhas; OBRA-7), com as imagens das folhas iguais às da main.
"""
from __future__ import annotations

import threading

import pytest

from tests.test_em6_blocos_uma_vez import _assinatura as _assinatura_em6
from tests.test_em6_blocos_uma_vez import _dxf, _imagem


def _assinatura(item):
    """A do EM.6 com a classe do Qt que desenha (GD.17, 15/12/2026: a cópia é feita com os itens do próprio Qt): a
    linha sai como o caminho do mesmo segmento, e o caminho ou polígono do ezdxf sem padrão de hachura como o do Qt
    (o `paint` deles nesse caso é o do Qt). Caneta, pincel, geometria e ordem continuam exatos; a imagem também."""
    from PySide6.QtWidgets import QGraphicsLineItem
    (nome, cor, largura, cosmetica, pincel), forma = _assinatura_em6(item)
    if isinstance(item, QGraphicsLineItem):
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QPainterPath
        nome, pincel = "QGraphicsPathItem", (Qt.BrushStyle.NoBrush, "#000000")
        forma = [(x, y, t.value) for (x, y), t in zip(forma, (QPainterPath.ElementType.MoveToElement,
                                                             QPainterPath.ElementType.LineToElement))]
    elif nome in ("_CosmeticPath", "_CosmeticPolygon") and pincel[0].name in ("NoBrush", "SolidPattern"):
        nome = "QGraphicsPathItem" if nome == "_CosmeticPath" else "QGraphicsPolygonItem"
    return (nome, cor, largura, cosmetica, pincel), forma


def _desenho_completo():
    """Blocos com giro, tracejado e hachura com padrão (do EM.6) mais texto, MTEXT, sólido, círculo, ponto e polilinha
    com largura: todos os tipos de item que o fundo do ezdxf cria (linha, caminho, caminho cheio, polígono, ponto)."""
    doc = _dxf(tracejado=True)
    msp = doc.modelspace()
    msp.add_text("V101 (20x50)", height=25, dxfattribs={"insert": (100, -300), "layer": "TEXTO"})
    msp.add_mtext("N1 3ø12,5 C=450\\PN2 2ø10", dxfattribs={"char_height": 20, "insert": (900, -300)})
    msp.add_solid([(0, -600), (200, -600), (0, -500), (200, -500)], dxfattribs={"layer": "HACHURA"})
    msp.add_circle((500, -550), 40, dxfattribs={"layer": "FERRO", "color": 1})
    msp.add_point((700, -550))
    msp.add_lwpolyline([(800, -600), (1200, -600)], dxfattribs={"const_width": 8})
    return doc


def _semente(monkeypatch):
    """O ezdxf sorteia um deslocamento da origem das linhas da hachura com padrão a cada desenho (EM.8): o oráculo e
    o molde, desenhados um depois do outro, saem com o mesmo sorteio."""
    import random

    from ezdxf.render import hatching
    monkeypatch.setattr(hatching, "random", random.Random(13))


class _Doc:
    def __init__(self, id_="d", revisao=0):
        self.id, self.revisao, self.objetos, self.aplicacao = id_, revisao, (), {}


class _Edificio:
    documentos = ()


@pytest.fixture
def desenho(monkeypatch):
    from estructo_ui.folha import desenho_vista as dv
    doc = _desenho_completo()
    chamadas = []
    monkeypatch.setattr(dv, "dxf_da_vista", lambda *a, **k: chamadas.append(1) or doc)
    monkeypatch.setattr(dv, "chave_do_documento", lambda d, c=None, e=None: (d.id, d.revisao, id(e)))
    dv.esquecer_moldes()
    yield dv, chamadas
    dv.esquecer_moldes()


def test_copia_do_molde_igual_ao_desenho_do_ezdxf(qapp, desenho, monkeypatch):
    dv, _ = desenho
    _semente(monkeypatch)
    oraculo = dv._grupo_pelo_ezdxf(_Doc(), edificio=_Edificio())
    _semente(monkeypatch)
    copia = dv.grupo_do_documento(_Doc(), edificio=_Edificio())
    a, b = oraculo.childItems(), copia.childItems()
    tipos = {type(i).__name__ for i in a}
    assert {"QGraphicsLineItem", "QGraphicsPathItem", "_CosmeticPath", "_CosmeticPolygon", "_Point"} <= tipos
    assert {"QGraphicsPathItem", "QGraphicsPolygonItem", "_Point"} <= {type(i).__name__ for i in b}
    assert "QGraphicsLineItem" not in {type(i).__name__ for i in b}              # GD.17: linhas como caminhos
    assert len(a) == len(b) > 100
    for x, y in zip(a, b):
        assert _assinatura(x) == _assinatura(y)                   # exato: o molde é o mesmo desenho, não refeito
    assert _imagem(oraculo) == _imagem(copia)


def test_reabrir_copia_sem_passar_pelo_dxf(qapp, desenho):
    dv, chamadas = desenho
    ed = _Edificio()
    g1 = dv.grupo_do_documento(_Doc(), edificio=ed)
    g2 = dv.grupo_do_documento(_Doc(), edificio=ed)
    assert len(chamadas) == 1                                     # o DXF lido e desenhado uma vez só
    assert len(g1.childItems()) == len(g2.childItems())
    assert not set(map(id, g1.childItems())) & set(map(id, g2.childItems()))   # cada aba com os seus itens
    dv.grupo_do_documento(_Doc(revisao=1), edificio=ed)           # documento mudou: desenha de novo
    assert len(chamadas) == 2


def test_orcamento_tira_o_usado_ha_mais_tempo(qapp, desenho, monkeypatch):
    dv, chamadas = desenho
    ed = _Edificio()
    dv.grupo_do_documento(_Doc("a"), edificio=ed)
    peso = dv._peso_guardado
    monkeypatch.setattr(dv, "ORCAMENTO_BYTES", int(peso * 2.5))
    dv.grupo_do_documento(_Doc("b"), edificio=ed)
    dv.grupo_do_documento(_Doc("a"), edificio=ed)                 # «a» volta a ser o mais recente
    dv.grupo_do_documento(_Doc("c"), edificio=ed)                 # passa do orçamento: sai «b»
    assert len(chamadas) == 3
    assert [k[0][0] for k in dv._MOLDES] == ["a", "c"]
    assert not dv.cabe_mais()


def test_preparar_na_linha_de_fundo_e_a_aba_so_copia(qapp, desenho, monkeypatch):
    """A linha de fundo (`preparar_molde`, marcada de baixa prioridade como a do preparo) faz o molde; a aba copia."""
    dv, chamadas = desenho
    from estructo.desenho import saida_folha as sf
    doc_dxf = _desenho_completo()
    ed = _Edificio()
    original = sf.dxf_da_vista
    sf.dxf_da_vista = lambda *a, **k: doc_dxf
    resultado = []

    def fundo():
        from estructo.prioridade import baixa_prioridade
        baixa_prioridade()
        resultado.append(dv.preparar_molde(_Doc(), None, ed))
    _semente(monkeypatch)
    try:
        linha = threading.Thread(target=fundo)
        linha.start()
        linha.join(60)
    finally:
        sf.dxf_da_vista = original
    assert resultado == [True]
    assert all(m.tem_pronto() for m in dv._MOLDES.values())      # GD.16: a 1ª cópia já feita na linha de fundo
    copia = dv.grupo_do_documento(_Doc(), edificio=ed)
    assert chamadas == []                                         # a aba não leu nem desenhou o DXF
    _semente(monkeypatch)
    oraculo = dv._grupo_pelo_ezdxf(_Doc(), edificio=ed)
    assert [_assinatura(i) for i in oraculo.childItems()] == [_assinatura(i) for i in copia.childItems()]


def test_imagem_fica_para_a_linha_da_tela(qapp):
    """O QPixmap só pode nascer na linha da tela: na de fundo, o desenho com imagem não vira molde (a aba faz)."""
    import ezdxf
    import numpy as np
    from ezdxf.addons.drawing.backend import ImageData
    from ezdxf.math import Matrix44

    from estructo_ui.folha import desenho_vista as dv
    erros = []

    def fundo():
        fundo_qt = dv._fundo()()
        try:
            fundo_qt.draw_image(ImageData(np.zeros((2, 2, 4), dtype=np.uint8), Matrix44(), None), None)
        except dv.SoNaTela as e:
            erros.append(e)
    linha = threading.Thread(target=fundo)
    linha.start()
    linha.join(30)
    assert len(erros) == 1
    assert ezdxf                                                  # (import usado pelo ImageData)


def test_carimbo_e_tarja_montados_uma_vez(qapp, tmp_path, monkeypatch):
    from estructo.desenho import tarja_liberacao as tl
    from estructo.desenho import template_escritorio as te
    from estructo_ui.folha import desenho_vista as dv
    from tests.test_template_escritorio_07_12 import _template
    monkeypatch.setenv(te.VARIAVEL, str(_template(tmp_path / te.NOME_ARQUIVO)))
    dv.esquecer_moldes()
    montagens = []
    original = te.carimbo
    monkeypatch.setattr(te, "carimbo", lambda *a, **k: montagens.append(1) or original(*a, **k))
    g1, g2 = dv.grupo_do_carimbo(), dv.grupo_do_carimbo()
    assert len(montagens) == 1
    oraculo = dv.grupo_do_dxf(original())
    for g in (g1, g2):
        assert [_assinatura(i) for i in g.childItems()] == [_assinatura(i) for i in oraculo.childItems()]
    assert _imagem(g2) == _imagem(oraculo)
    # a tarja: o DXF dela lido uma vez e desenhado uma vez
    import ezdxf
    tarja = ezdxf.new("R2018")
    tarja.modelspace().add_text("PROJETO NÃO LIBERADO", height=10)
    tarja.modelspace().add_lwpolyline([(0, 0), (200, 0), (200, 30), (0, 30)], close=True)
    tarja.saveas(tmp_path / tl.NOME_ARQUIVO)
    monkeypatch.setenv(tl.VARIAVEL, str(tmp_path / tl.NOME_ARQUIVO))
    desenhos = []
    original_molde = dv._molde
    monkeypatch.setattr(dv, "_molde", lambda *a, **k: desenhos.append(1) or original_molde(*a, **k))
    t1, t2 = dv.grupo_da_tarja(), dv.grupo_da_tarja()
    assert len(desenhos) == 1 and len(t1.childItems()) == len(t2.childItems()) > 1
    dv.esquecer_moldes()


def test_texto_do_dxf_lido_na_linha_de_fundo_igual(qapp, monkeypatch):
    """O texto do DXF guardado lido na linha de fundo (cedendo a vez a cada `LINHAS` linhas) dá o mesmo desenho."""
    from estructo.desenho import planta_folha as plf
    from estructo import prioridade
    cedidas = []
    monkeypatch.setattr(plf._FluxoQueCede, "LINHAS", 7)
    monkeypatch.setattr(prioridade, "ceder", lambda: cedidas.append(1) or 0.0)
    texto = plf.texto_do_dxf(_desenho_completo())
    na_tela = plf.dxf_do_texto(texto)
    lidos = []

    def fundo():
        from estructo.prioridade import baixa_prioridade
        baixa_prioridade()
        lidos.append(plf.dxf_do_texto(texto))
    linha = threading.Thread(target=fundo)
    linha.start()
    linha.join(60)
    def entidades(dxf):      # a gravação muda data e GUID: compara as entidades (modelo e blocos)
        return [(e.dxftype(), repr(sorted(e.dxfattribs().items(), key=str)))
                for b in dxf.blocks for e in b] + [(e.dxftype(), repr(sorted(e.dxfattribs().items(), key=str)))
                                                   for e in dxf.modelspace()]
    assert entidades(lidos[0]) == entidades(na_tela) and len(entidades(na_tela)) > 30
    assert len(cedidas) > 100


def test_janela_prepara_as_folhas_e_a_aba_nao_desenha(qtbot, monkeypatch):
    """Na janela: aberto o projeto, a linha de fundo prepara os moldes das vistas das folhas; abrir a folha só copia."""
    from estructo.desenho import folha as fl
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from estructo.modelo.emissao import Folha
    from estructo_ui.folha import desenho_vista as dv
    from estructo_ui.folha import preparo_folhas as pf
    from estructo_ui.janela_principal import JanelaPrincipal
    from tests.test_elementos_fisicos import _edificio
    from tests.test_folha_p7a import _doc
    monkeypatch.setattr(pf, "LIGADO", True)
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    ed = adicionar_edificio(projeto, _edificio())
    ed.folhas.append(Folha("Fundações", "Armação de fundações", "A1", fase="Liberado para obra"))
    s1 = _doc("S1")
    ed.documentos.append(s1)
    ed.vistas_folha.append(fl.VistaFolha(id="v1", folha_id=ed.folhas[0].id, documento_id=s1.id,
                                         posicao=(35.0, 554.0), escala=s1.escala))
    j.definir_projeto(projeto)
    j._preparar_folhas_agora()                         # sem esperar o temporizador
    preparo = j.preparo_das_folhas()
    preparo.esperar(60)
    assert preparo.preparados == 1 and not preparo.ocupado()
    desenhos = []
    original = dv._molde_do_dxf
    monkeypatch.setattr(dv, "_molde_do_dxf", lambda *a, **k: desenhos.append(1) or original(*a, **k))
    aba = j.abrir_folha(ed.id, ed.folhas[0].id)
    assert aba is not None and "v1" in aba.vista.itens_vista
    assert desenhos == []                                 # a folha abriu copiando o molde pronto
    j.definir_projeto(None)                            # trocar de projeto esquece os moldes
    assert dv._MOLDES == {}
