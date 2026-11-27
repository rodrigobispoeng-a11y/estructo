"""P.6a3b: janela da aplicação de sapata. O formulário refaz o desenho a cada campo, com desfazer; arquivo e DXF.
Os números do desenho vêm de `sapata_desenho` (oráculos em test_aplicacao_sapata_desenho): aqui só o caminho da tela."""
import pytest

from estructo.desenho import documento as dd
from estructo.desenho import relacao_ferros as rf
from estructo_ui.janelas.sapata import JanelaSapata


def _comprimentos(j):
    return [p.comprimento_cm for p in rf.posicoes(j.vista.doc, "S1")]


def test_campos_refazem_o_desenho_com_desfazer(qtbot):
    j = JanelaSapata()
    qtbot.addWidget(j)
    # D-382 (regras adotadas): perna da N2 ⌊60 − 10 − 1,25⌋ = 48 → C = 290 + 2 × 48 = 386
    assert j.B.value() == pytest.approx(200.0) and _comprimentos(j) == [290, 386]
    n = len(j.vista.historico.desfazer_pilha)
    j.B.setValue(240.0)                                   # reta de N1: 240 − 10 = 230 → C = 330
    assert _comprimentos(j) == [330, 386] and len(j.vista.historico.desfazer_pilha) == n + 1
    j.B.setValue(240.0)                                   # mesmo valor: nada a refazer
    assert len(j.vista.historico.desfazer_pilha) == n + 1
    assert j.vista.desfazer()
    assert _comprimentos(j) == [290, 386] and j.B.value() == pytest.approx(200.0)   # o campo acompanha
    assert j.vista.refazer() and j.B.value() == pytest.approx(240.0)


def test_dado_invalido_nao_muda_o_desenho(qtbot):
    j = JanelaSapata()
    qtbot.addWidget(j)
    antes = list(j.vista.doc.aplicacao["objetos"])
    j.linhas_pilar[0]["bx"].setValue(300.0)                                # pilar de 3 m numa base de 2 m
    assert "ultrapassa" in j.mensagem.text() and j.vista.doc.aplicacao["objetos"] == antes


def test_malhas_trapezoidal_e_avisos(qtbot):
    j = JanelaSapata()
    qtbot.addWidget(j)
    usar, _bit, _n, _s = j.malhas["superior_x"]
    usar.setChecked(True)
    # a superior só em x ganha a construtiva em y no topo (Eng. Rodrigo, 27/11/2026, D-621): 2 inferiores + 2 superiores
    assert len(rf.posicoes(j.vista.doc, "S1")) == 4
    j.folga.setValue(5.0)
    j.h0.setValue(25.0)
    j.trapezoidal.setChecked(True)
    assert j.vista.doc.aplicacao["dados"]["h0"] == pytest.approx(0.25)
    avisos = [j.avisos.item(k).text() for k in range(j.avisos.count())]
    assert any("superior em sapata trapezoidal" in a for a in avisos)


def test_salvar_abrir_e_exportar(qtbot, tmp_path):
    j = JanelaSapata()
    qtbot.addWidget(j)
    j.L.setValue(320.0)
    caminho = tmp_path / ("s1" + dd.EXTENSAO_DOCUMENTO)
    j.perguntar_arquivo = lambda salvar: str(caminho)
    assert j.salvar() and caminho.exists()
    k = JanelaSapata()
    qtbot.addWidget(k)
    k.perguntar_arquivo = lambda salvar: str(caminho)
    assert k.abrir() and k.L.value() == pytest.approx(320.0)
    assert _comprimentos(k) == _comprimentos(j)
    k.perguntar_destino_dxf = lambda: str(tmp_path / "s1.dxf")
    assert k.exportar_dxf() and (tmp_path / "s1.dxf").exists()


def test_comando_no_ribbon(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    assert any(c.id == "armaduras.sapata" for c in janela.registro.todos())
    assert janela.abrir_sapata()
    assert janela._janela_sapata.vista.doc.tipo == "armadura_fundacao"
    janela._janela_sapata.close()


def test_abrir_arquivo_com_dados_invalidos_nao_muda_nada(qtbot, tmp_path):
    # revisão do P.6a3: arquivo editado à mão com base de 30 cm (o pilar de 40 cm não cabe) ou lastro não numérico
    import json
    from estructo.aplicacoes import sapata_desenho as sd
    from estructo_ui.janelas.sapata import dados_iniciais
    doc = sd.novo(dados_iniciais())
    j = JanelaSapata()
    qtbot.addWidget(j)
    antes, caminho_antes = j.vista.doc, j.caminho
    for mudar in (lambda a: a["dados"].update(B=0.3), lambda a: a.update(magro="x"), lambda a: a.update(escala=33),
                  lambda a: a["dados"].update(fck="x"), lambda a: a["dados"].update(fck=True),
                  lambda a: a["dados"].update(nome=5), lambda a: a.update(magro=5.0),
                  lambda a: a["dados"].update(faixas=["x"]), lambda a: a["dados"].update(malhas=["x"])):
        dados = dd.para_dict(doc)
        mudar(dados["aplicacao"])
        arq = tmp_path / ("ruim" + dd.EXTENSAO_DOCUMENTO)
        arq.write_text(json.dumps(dados), encoding="utf-8")
        j.perguntar_arquivo = lambda salvar, a=arq: str(a)
        assert not j.abrir()
        assert j.vista.doc is antes and j.caminho == caminho_antes and "Não foi possível abrir" in j.mensagem.text()
    assert j.B.value() == pytest.approx(200.0)


def test_h0_e_folga_so_na_trapezoidal(qtbot):
    j = JanelaSapata()
    qtbot.addWidget(j)
    assert not j.h0.isEnabled() and not j.folga.isEnabled()
    _u, _b, _n, s = j.malhas["inferior_x"]
    assert s.value() == pytest.approx(13.125)                # espaçamento do caso sem perder casa
    j.trapezoidal.setChecked(True)
    assert j.h0.isEnabled() and j.folga.isEnabled()
    j.trapezoidal.setChecked(False)
    assert not j.h0.isEnabled()


# --- P.6a4b: grade de pilares com a faixa sob cada um (sapata associada) ------------------------------------------
def test_novo_pilar_faixa_e_apagar(qtbot):
    j = JanelaSapata()
    qtbot.addWidget(j)
    j.L.setValue(400.0)
    p1 = j.linhas_pilar[0]
    p1["y"].setValue(-120.0)
    assert j.novo_pilar() and len(j.linhas_pilar) == 2
    p2 = j.linhas_pilar[1]
    assert p2["nome"].text() == "P2"
    p2["y"].setValue(120.0)
    assert [n for n, _c in sd_dados(j).pilares] == ["P1", "P2"]
    # faixa ∥ x sob P1, ø16, 5 barras a 10 cm: reta B − 2c = 190; perna ⌊60 − 10 − ø_x⌋ (2ª camada, D-382) = 48
    # → C = 286
    p1["eixo"].setCurrentIndex(p1["eixo"].findData("x"))
    j._bitolas(p1["phi"], 16.0)
    p1["phi"].currentIndexChanged.emit(p1["phi"].currentIndex())
    pos = {p.marca: p for p in rf.posicoes(j.vista.doc, "S1")}
    assert 3 in pos and pos[3].comprimento_cm == 286 and pos[3].quantidade == 5
    antes = list(j.vista.doc.aplicacao["objetos"])
    p2["nome"].setText("P1")                                   # nome repetido: recusado, o desenho não muda
    p2["nome"].editingFinished.emit()
    assert "repetido" in j.mensagem.text() and j.vista.doc.aplicacao["objetos"] == antes
    p2["nome"].setText("P2")
    assert j.apagar_pilar(p2) and len(j.linhas_pilar) == 1
    assert [n for n, _c in sd_dados(j).pilares] == ["P1"] and 3 in {p.marca for p in rf.posicoes(j.vista.doc, "S1")}


def sd_dados(j):
    from estructo.aplicacoes import sapata as sp
    return sp.de_dict(j.vista.doc.aplicacao["dados"])


def test_contorno_poligonal_fica_enquanto_a_caixa_nao_muda(qtbot):
    from estructo.aplicacoes import sapata_desenho as sd
    from estructo_ui.janelas.sapata import dados_iniciais
    import dataclasses
    l_ = [(-0.2, -0.2), (0.2, -0.2), (0.2, 0.0), (0.0, 0.2), (-0.2, 0.2)]      # pentágono, caixa 40 × 40 no centro
    doc = sd.novo(dataclasses.replace(dados_iniciais(), pilares=[("P1", l_)]))
    j = JanelaSapata(doc)
    qtbot.addWidget(j)
    assert j.linhas_pilar[0]["bx"].value() == pytest.approx(40.0)
    j.h.setValue(70.0)                                         # outro campo: o contorno continua o pentágono
    assert len(sd_dados(j).pilares[0][1]) == 5
    j.linhas_pilar[0]["bx"].setValue(50.0)                     # mudou a caixa: vira o retângulo dos campos
    assert len(sd_dados(j).pilares[0][1]) == 4


def test_malha_do_dimensionamento_mantida_pelos_campos(qtbot):
    # P.6a4c: posições dadas e trecho da plataforma vêm do arquivo; mudar outro campo não as perde, mudar n tira as
    # posições (não há mais uma por barra)
    import dataclasses
    from estructo.aplicacoes import sapata as sp
    from estructo.aplicacoes import sapata_desenho as sd
    from estructo_ui.janelas.sapata import dados_iniciais
    malhas = {"inferior_x": sp.Malha(12.5, 4, 0.4, coordenadas=(-0.6, -0.2, 0.2, 0.6)),
              "superior_x": sp.Malha(10.0, 5, 0.15, trecho=(-0.5, 0.5), vao=(-0.3, 0.3))}
    j = JanelaSapata(sd.novo(dataclasses.replace(dados_iniciais(), malhas=malhas)))
    qtbot.addWidget(j)
    j.h.setValue(70.0)
    m = sd_dados(j).malhas
    assert m["inferior_x"].coordenadas == (-0.6, -0.2, 0.2, 0.6) and m["superior_x"].vao == (-0.3, 0.3)
    _u, _b, n, _s = j.malhas["inferior_x"]
    n.setValue(5)
    m = sd_dados(j).malhas
    assert m["inferior_x"].coordenadas is None and m["superior_x"].trecho == (-0.5, 0.5)


def test_estribos_do_arquivo_mantidos_pelos_campos(qtbot):
    # P.6a4d1: os estribos vêm do dimensionamento (arquivo); mudar um campo refaz a sapata com eles
    import dataclasses
    from estructo.aplicacoes import sapata as sp
    from estructo.aplicacoes import sapata_desenho as sd
    from estructo_ui.janelas.sapata import dados_iniciais
    e = sp.Estribos(8.0, 0.15, ((0.30, 0.0, 0.45, 0.0),))
    j = JanelaSapata(sd.novo(dataclasses.replace(dados_iniciais(), estribos=e)))
    qtbot.addWidget(j)
    j.h.setValue(70.0)
    assert sd_dados(j).estribos == e and 3 in {p.marca for p in rf.posicoes(j.vista.doc, "S1")}


def test_p12d3_forma_resumo_e_esquema(qtbot):
    """P.12d3 (proposta visual do Eng. Rodrigo): só apresentação. h0 e folga aparecem só na trapezoidal; o resumo traz
    só as malhas ativas; o esquema do corte recebe os valores dos campos; o rodapé diz se o documento está salvo."""
    j = JanelaSapata()
    qtbot.addWidget(j)
    j.show()
    assert j.botao_retangular.isChecked() and not j.h0.isVisible() and not j.folga.isVisible()
    assert j.resumo_malhas.text().endswith("Malhas inferiores: X e Y")
    assert j.esquema.valores["B"] == pytest.approx(200.0) and j.esquema.valores["h0"] is None
    assert "não salvas" in j.estado_documento.text() or "salvo" in j.estado_documento.text()
    j.folga.setValue(5.0)
    j.h0.setValue(25.0)
    j.botao_trapezoidal.click()
    assert j.trapezoidal.isChecked() and j.botao_trapezoidal.isChecked() and not j.botao_retangular.isChecked()
    assert j.h0.isVisible() and j.folga.isVisible()
    assert j.esquema.valores["h0"] == pytest.approx(25.0)
    usar = j.malhas["inferior_y"][0]
    usar.setChecked(False)
    assert j.resumo_malhas.text().endswith("Malha inferior: X")
    assert "paralelas a y" not in j.resumo_armaduras.text()
    assert "não salvas" in j.estado_documento.text()
