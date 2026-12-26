"""P.2d: separar uma folha (um DXF com vários detalhes desenhados lado a lado) em vários detalhes. Oráculos à mão."""
import pytest

from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import separar_folha as sf
from estructo.modelo.elementos import DesenhoPlanta


def _folha():
    """Três grupos (m do objeto, escala 1:20):
    A em x 0–1: retângulo (0, 0)–(1, 0,5), círculo de centro (0,5; 0,25) e raio 0,1 dentro, título "VIGA V1" em
      (0,2; 0,7) com 5 mm (o maior texto do grupo) e "N1" em (0,6; 0,3) com 2,5 mm;
    B em x 3–3,8: duas linhas que se cruzam e uma cota cujo terceiro ponto fica a 0,05 da linha;
    C em x 0–0,4, y 3–3,2: uma linha solta sem texto.
    A distância entre A e B (2 m) e entre A e C (2,3 m) passa de qualquer folga razoável; dentro de A, o título fica
    a 0,2 do retângulo, menos que a folga de 0,5."""
    prims = [dt.Primitiva("Polilinha", [(0, 0), (1, 0), (1, 0.5), (0, 0.5)], fechada=True),
             dt.Primitiva("Linha", [(3, 0), (3.8, 0.6)]),
             dt.Primitiva("Círculo", [(0.5, 0.25)], raio=0.1),
             dt.Primitiva("Linha", [(3, 0.6), (3.8, 0)]),
             dt.Primitiva("Linha", [(0, 3), (0.4, 3.2)])]
    anots = [DesenhoPlanta(tipo="Texto", texto="VIGA V1", pontos=[(0.2, 0.7)], altura_texto=5.0),
             DesenhoPlanta(tipo="Texto", texto="N1", pontos=[(0.6, 0.3)], altura_texto=2.5),
             DesenhoPlanta(tipo="Cota linear", pontos=[(3, 0), (3.8, 0), (3.4, -0.05)], orientacao="horizontal")]
    return dt.DetalheTipico(nome="Folha 3", categoria="Vigas", escala=20, primitivas=prims, anotacoes=anots)


def test_tres_grupos_por_proximidade_com_nome_e_origem():
    grupos = sf.separar(_folha(), folga=0.5)
    # ordem de leitura, pelo topo da caixa: C (y até 3,2), A (até 0,7, o título), B (até 0,6)
    assert [g.nome for g in grupos] == ["Folha 3 – 1", "VIGA V1", "Folha 3 – 3"]
    c, a, b = grupos
    assert [p.tipo for p in a.primitivas] == ["Polilinha", "Círculo"] and [x.texto for x in a.anotacoes] == ["VIGA V1",
                                                                                                         "N1"]
    # cada detalhe começa no canto de baixo à esquerda da caixa do grupo: A já está em (0, 0); B desce de (3; −0,05)
    assert a.primitivas[0].pontos[0] == (0, 0)
    assert b.primitivas[0].pontos == [pytest.approx((0.0, 0.05)), pytest.approx((0.8, 0.65))]
    assert b.anotacoes[0].pontos[2] == pytest.approx((0.4, 0.0))
    assert c.primitivas[0].pontos == [pytest.approx((0.0, 0.0)), pytest.approx((0.4, 0.2))]
    assert all((g.categoria, g.escala) == ("Vigas", 20) for g in grupos)
    assert all(dt.validar_detalhe(g) == [] for g in grupos)
    assert len({g.id for g in grupos}) == 3


def test_folga_menor_separa_o_titulo_e_maior_junta_tudo():
    """Folga 0,1: o título (0,2 acima do retângulo) vira grupo próprio → 4 grupos. Folga 2,5: tudo num grupo só."""
    assert len(sf.separar(_folha(), folga=0.1)) == 4
    assert len(sf.separar(_folha(), folga=2.5)) == 1
    with pytest.raises(ValueError, match="folga"):
        sf.separar(_folha(), folga=-1)


def test_niveis_vao_com_cada_objeto():
    folha = _folha()
    folha.niveis = [[1, "Geral"], [4, "Textos"]]
    folha.nivel_objetos = [1, 1, 1, 1, 1, 4, 4, 1]          # primitivas, depois anotações
    a = sf.separar(folha, folga=0.5)[1]
    assert a.niveis == [[1, "Geral"], [4, "Textos"]] and a.nivel_objetos == [1, 1, 4, 4]


def _dxf_folha(tmp_path):
    """Folha em cm (INSUNITS 5) a 1:20: dois retângulos de 100 × 50 cm, a 300 cm um do outro, e um texto alto
    "LAJE L1" (altura 10 cm de desenho = 10 × 10/20 = 5 mm de papel) a 20 cm acima do segundo."""
    import ezdxf
    doc = ezdxf.new()
    doc.header["$INSUNITS"] = 5
    m = doc.modelspace()
    m.add_lwpolyline([(0, 0), (100, 0), (100, 50), (0, 50)], close=True)
    m.add_lwpolyline([(400, 0), (500, 0), (500, 50), (400, 50)], close=True)
    m.add_text("LAJE L1", height=10, dxfattribs={"insert": (400, 70)})
    caminho = tmp_path / "folha.dxf"
    doc.saveas(caminho)
    return str(caminho)


def test_tela_separa_a_folha_renomeia_e_cadastra_os_marcados(qtbot, tmp_path, monkeypatch):
    from PySide6.QtCore import Qt

    from estructo_ui.janelas.detalhes_tipicos import JanelaDetalhesTipicos
    from estructo_ui.janelas.separar_folha import JanelaSepararFolha
    from tests.test_detalhes_tipicos_tela import _biblioteca
    caminho = _biblioteca(tmp_path)
    j = JanelaDetalhesTipicos(caminho)
    qtbot.addWidget(j)
    monkeypatch.setattr(j, "perguntar_arquivo_dxf", lambda: _dxf_folha(tmp_path))
    vista = {}

    def abrir(folha):
        janela = JanelaSepararFolha(folha)
        qtbot.addWidget(janela)
        vista["j"] = janela
        assert janela.lista.count() == 2 and janela.cena.items()
        assert janela.lista.item(0).text() == "LAJE L1"          # o mais alto (y até 0,7 m) vem primeiro
        janela.folga.setValue(5.0)                               # folga maior que os 3 m entre eles: um grupo só
        assert janela.lista.count() == 1
        janela.folga.setValue(0.5)
        janela.lista.item(1).setText("Laje L2")
        janela.lista.item(0).setText("Gancho")                   # já existe na categoria: vira "Gancho (2)"
        return janela.escolhidos()
    monkeypatch.setattr(j, "abrir_separacao", abrir)
    j.categorias.setCurrentRow([j.categorias.item(k).text() for k in range(j.categorias.count())].index("Vigas"))
    assert j.separar_folha() and "2 detalhe(s)" in j.mensagem.text()
    nomes = sorted(d.nome for d in dt.abrir(caminho).detalhes if d.categoria == "Vigas")
    assert nomes == ["Gancho", "Gancho (2)", "Laje L2"]
    janela = vista["j"]
    janela.lista.item(0).setCheckState(Qt.CheckState.Unchecked)
    assert [g.nome for g in janela.escolhidos()] == ["Laje L2"]
