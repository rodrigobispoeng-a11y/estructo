"""J.20c (pedido de 11/11/2026 20h22): botão Detalhes típicos no modo fôrmas, janela da biblioteca com categorias,
cadastro pela importação de DXF e pelo que foi desenhado na planta, inserção pelo clique e desenho na planta que segue
a escala. Item de tela: a transformação tem oráculo no tests/test_detalhes_tipicos.py; aqui, só o caminho na tela."""
from __future__ import annotations

import math

import ezdxf
import pytest
from PySide6.QtWidgets import QApplication

from estructo.desenho import detalhes_tipicos as dt
from estructo.modelo.elementos import DesenhoPlanta
from tests.test_cortes_edicao import _janela


def _biblioteca(tmp_path) -> str:
    caminho = tmp_path / ("detalhes" + dt.EXTENSAO)
    b = dt.BibliotecaDetalhes()
    dt.adicionar(b, dt.DetalheTipico(
        nome="Gancho", categoria="Vigas", escala=20,
        primitivas=[dt.Primitiva("Linha", [(0.0, 0.0), (1.0, 0.0)]),
                    dt.Primitiva("Arco", [(0.0, 0.0)], raio=0.2, varredura=math.pi / 2)],
        anotacoes=[DesenhoPlanta(tipo="Texto", texto="N1", pontos=[(0.2, 0.3)]),
                   DesenhoPlanta(tipo="Cota linear", pontos=[(0.0, 0.0), (1.0, 0.0), (0.5, -0.2)],
                                 orientacao="horizontal")]))
    dt.gravar(b, caminho)
    return str(caminho)


def test_janela_lista_categorias_detalhes_e_previa(qtbot, tmp_path):
    from estructo_ui.janelas.detalhes_tipicos import JanelaDetalhesTipicos
    j = JanelaDetalhesTipicos(_biblioteca(tmp_path), pode_inserir=True)
    qtbot.addWidget(j)
    nomes = [j.categorias.item(k).text() for k in range(j.categorias.count())]
    assert "Vigas" in nomes and "Gerais" in nomes
    j.categorias.setCurrentRow(nomes.index("Vigas"))
    assert j.detalhes.count() == 1 and j.detalhe_atual().nome == "Gancho"
    assert j.cena.items() and "Gancho" in j.info.text()
    assert j.botao_inserir.isEnabled()
    assert not j.botao_selecao.isEnabled()                          # sem planta, não há seleção para usar


def test_categorias_novas_renomear_e_apagar_gravam(qtbot, tmp_path, monkeypatch):
    from estructo_ui.janelas.detalhes_tipicos import JanelaDetalhesTipicos
    caminho = _biblioteca(tmp_path)
    j = JanelaDetalhesTipicos(caminho)
    qtbot.addWidget(j)
    monkeypatch.setattr(j, "perguntar_texto", lambda *_a: "Escadas metálicas")
    assert j.nova_categoria() and j.categoria_atual() == "Escadas metálicas"
    assert "Escadas metálicas" in dt.abrir(caminho).categorias
    monkeypatch.setattr(j, "perguntar_texto", lambda *_a: "Escadas")
    assert not j.renomear_categoria()                               # "Escadas" já existe
    monkeypatch.setattr(j, "perguntar_texto", lambda *_a: "Escadas de aço")
    assert j.renomear_categoria() and "Escadas de aço" in dt.abrir(caminho).categorias
    assert j.apagar_categoria() and "Escadas de aço" not in dt.abrir(caminho).categorias
    j.categorias.setCurrentRow([j.categorias.item(k).text() for k in range(j.categorias.count())].index("Vigas"))
    assert not j.apagar_categoria() and "detalhes" in j.mensagem.text()     # categoria com detalhe fica


def test_importar_dxf_cadastra_na_categoria(qtbot, tmp_path, monkeypatch):
    from estructo_ui.janelas.detalhes_tipicos import JanelaDetalhesTipicos
    doc = ezdxf.new()
    doc.header["$INSUNITS"] = 5
    doc.modelspace().add_line((0, 0), (100, 0))
    doc.modelspace().add_text("N2", height=5, dxfattribs={"insert": (10, 10)})
    dxf = tmp_path / "estribo.dxf"
    doc.saveas(dxf)
    caminho = _biblioteca(tmp_path)
    j = JanelaDetalhesTipicos(caminho)
    qtbot.addWidget(j)
    monkeypatch.setattr(j, "perguntar_arquivo_dxf", lambda: str(dxf))
    j.nome.setText("Estribo")
    assert j.importar_dxf()
    lida = dt.abrir(caminho)
    novo = next(d for d in lida.detalhes if d.nome == "Estribo")
    assert novo.categoria == j.categoria_atual() and "1 linha" in j.mensagem.text()
    assert j.detalhe_atual().nome == "Estribo"


def test_importar_pasta_cadastra_por_subpasta_e_resume(qtbot, tmp_path, monkeypatch):
    """J.20d: Importar pasta… lê cada subpasta como categoria e grava a biblioteca de uma vez."""
    from estructo_ui.janelas.detalhes_tipicos import JanelaDetalhesTipicos
    raiz = tmp_path / "escritorio"
    for pasta, nome in (("DETALHES-MURO", "ARRIMO.DXF"), ("DETALHES-VIGAS", "FURO.DXF")):
        doc = ezdxf.new()
        doc.modelspace().add_line((0, 0), (100 if pasta.endswith("MURO") else 50, 0))
        (raiz / pasta).mkdir(parents=True)
        doc.saveas(raiz / pasta / nome)
    caminho = _biblioteca(tmp_path)
    j = JanelaDetalhesTipicos(caminho)
    qtbot.addWidget(j)
    monkeypatch.setattr(j, "perguntar_pasta", lambda: str(raiz))
    j.escala.setValue(50)
    assert j.importar_pasta()
    lida = dt.abrir(caminho)
    assert {(d.categoria, d.nome, d.escala) for d in lida.detalhes} >= {("Muro", "ARRIMO", 50), ("Vigas", "FURO", 50)}
    assert "Muro" in [j.categorias.item(k).text() for k in range(j.categorias.count())]
    assert "2 importados" in j.mensagem.text()
    assert [l.situacao for l in j.ultimo_relatorio] == ["importado", "importado"]


def test_botao_so_no_modo_formas_insere_e_desenha_na_escala(qtbot, tmp_path, monkeypatch):
    janela, planta, ed, tipo = _janela(qtbot)
    monkeypatch.setattr(janela, "caminho_detalhes_tipicos", lambda: _biblioteca(tmp_path))
    assert not janela.registro.executar("desenho.detalhes_tipicos") or not planta.modo_plotagem
    assert planta.comando != "detalhes_tipicos"
    janela.registro.executar("ver.plotagem")
    escolhido = dt.abrir(_biblioteca(tmp_path)).detalhes[0]
    monkeypatch.setattr(janela, "perguntar_detalhe_tipico", lambda p=None: escolhido)
    assert janela.abrir_detalhes_tipicos() and planta.comando == "detalhes_tipicos"
    n = len(tipo.desenhos)
    planta.ponto_escolhido((10.0, 5.0))
    d = tipo.desenhos[-1]
    assert len(tipo.desenhos) == n + 1 and d.tipo == "Detalhe" and d.nome.startswith("DT")
    assert dt.de_dict(d.conteudo).nome == "Gancho"
    itens = planta.itens_desenho[d.id]
    assert len(itens) >= 3                                          # geometria, texto e cota respondem pelo detalhe
    geometria = itens[0].path().boundingRect()
    f = planta.escala_vista / 20
    assert geometria.width() == pytest.approx(f * 1.0, rel=0.02)   # 1 m do detalhe a 1:20 → f m na planta
    # a cota mostra 1 m do objeto (100 no padrão em cm), não o comprimento aumentado
    textos = [i.text() for i in itens if hasattr(i, "text")]
    assert any(t.replace(",", ".").startswith("100") for t in textos), textos
    from estructo_ui.planta.vista import _ident_do_item
    assert all(_ident_do_item(i) == d.id for i in itens)
    # mudar a escala da vista muda o tamanho da geometria
    planta.escala_vista = planta.escala_vista * 2
    planta.redesenhar()
    assert planta.itens_desenho[d.id][0].path().boundingRect().width() == pytest.approx(2 * f, rel=0.02)


def test_criar_da_selecao_usa_formas_e_anotacoes_da_planta(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    assert isinstance(janela.detalhe_da_selecao(planta, "X", "Gerais", 20), str)    # nada desenhado
    planta.linhas_temporarias = [((10.0, 5.0), (12.5, 5.0))]
    texto = DesenhoPlanta(tipo="Texto", texto="N1", pontos=[(10.5, 5.75)])
    tipo.desenhos.append(texto)
    planta.selecao = frozenset({texto.id})
    planta.escala_vista = 50
    det = janela.detalhe_da_selecao(planta, "Gancho", "Vigas", 20)
    assert isinstance(det, dt.DetalheTipico)
    # base no canto (10; 5); f = 50/20: 2,5 m na planta são 1 m do detalhe
    assert det.primitivas[0].pontos[1] == pytest.approx((1.0, 0.0))
    assert det.anotacoes[0].pontos[0] == pytest.approx((0.2, 0.3))
