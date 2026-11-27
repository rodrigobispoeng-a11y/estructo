"""P.6a4d2c: janela da aplicação de viga alavanca. O formulário refaz o desenho a cada campo, com desfazer; arquivo e
DXF. Os números do desenho vêm de `alavanca_desenho` (oráculos em test_aplicacao_alavanca_desenho): aqui só o caminho
da tela."""
import pytest

from estructo.desenho import documento as dd
from estructo.desenho import relacao_ferros as rf
from estructo_ui.janelas.alavanca import JanelaAlavanca


def _ps(j):
    return {p.marca: (p.quantidade, p.comprimento_cm) for p in rf.posicoes(j.vista.doc, j.vista.doc.nome)}


def test_abre_com_o_caso_inicial_e_a_sapata_do_p2(qtbot):
    j = JanelaAlavanca()
    qtbot.addWidget(j)
    ps = _ps(j)
    # sem grampos (2 ramos nos dois trechos): N1 topo, N2 fundo, N3 pele, N4 costura, N5 estribos, N6/N7 da sapata
    # de divisa, N8/N9 da sapata do P2 (C 190 e 186, test_aplicacao_alavanca_desenho; D-423). D-383 (regras adotadas):
    # apoio na malha = max(1,25 + 0,8; 1 + 1) = 2,05 cm; topo com perna ⌊80 − 10 − 2 × 0,8 − 2,05⌋ = 66 → C = 420 +
    # 132 = 552; fundo por dentro das pernas do topo, de 5 + 1,6 + 2 = 8,6 cm: reta ⌊430 − 17,2⌋ = 412, ganchos 19 →
    # C = 450
    assert (ps[1], ps[2], ps[6], ps[7]) == ((4, 552), (2, 450), (9, 280), (17, 130))
    assert (ps[8], ps[9]) == ((8, 190), (8, 186)) and len(ps) == 9
    assert j.geo["B1"].value() == pytest.approx(140.0) and j.usar_s2.isChecked()


def test_campos_refazem_com_desfazer(qtbot):
    j = JanelaAlavanca()
    qtbot.addWidget(j)
    n = len(j.vista.historico.desfazer_pilha)
    j.n_topo.setValue(5)
    assert _ps(j)[1] == (5, 552) and len(j.vista.historico.desfazer_pilha) == n + 1
    j.geo["z"].setValue(450.0)                     # xend = 4,15 + 0,5 + 0,15 = 4,80; reta 470 → topo C = 470 + 132
    assert _ps(j)[1] == (5, 602)
    assert j.vista.desfazer() and j.geo["z"].value() == pytest.approx(400.0) and _ps(j)[1] == (5, 552)
    j.usar_s2.setChecked(False)
    assert len(_ps(j)) == 7 and j.vista.doc.aplicacao["sapata2"] is None
    j.estribos["estribos_vao"][1].setValue(4)      # grampos: a posição N6 entra
    assert len(_ps(j)) == 8


def test_dado_invalido_nao_muda_o_desenho(qtbot):
    j = JanelaAlavanca()
    qtbot.addWidget(j)
    antes = list(j.vista.doc.aplicacao["objetos"])
    j.geo["z"].setValue(170.0)                     # a S2 (1,20) passa a invadir a sapata de divisa
    assert "invade" in j.mensagem.text() and j.vista.doc.aplicacao["objetos"] == antes
    j.geo["bw"].setValue(290.0)                    # bw > A1
    assert "bw" in j.mensagem.text() and j.vista.doc.aplicacao["objetos"] == antes


def test_pilar_p2_acompanha_a_sapata_do_p2(qtbot):
    j = JanelaAlavanca()
    qtbot.addWidget(j)
    nome, bx, _by = j.pilares["p2"]
    bx.setValue(40.0)
    nome.setText("P5")
    nome.editingFinished.emit()
    s2 = j.vista.doc.aplicacao["sapata2"]
    assert s2["pilares"][0][0] == "P5"
    xs = [p[0] for p in s2["pilares"][0][1]]
    assert max(xs) - min(xs) == pytest.approx(0.40)


def test_salvar_abrir_e_exportar(qtbot, tmp_path):
    j = JanelaAlavanca()
    qtbot.addWidget(j)
    j.n_fundo.setValue(3)
    caminho = tmp_path / ("va1" + dd.EXTENSAO_DOCUMENTO)
    j.perguntar_arquivo = lambda salvar: str(caminho)
    assert j.salvar() and caminho.exists()
    k = JanelaAlavanca()
    qtbot.addWidget(k)
    k.perguntar_arquivo = lambda salvar: str(caminho)
    assert k.abrir() and k.n_fundo.value() == 3 and _ps(k) == _ps(j)
    k.perguntar_destino_dxf = lambda: str(tmp_path / "va1.dxf")
    assert k.exportar_dxf() and (tmp_path / "va1.dxf").exists()
    # arquivo de sapata não abre aqui e nada muda
    from estructo.aplicacoes import sapata_desenho as sd
    from estructo_ui.janelas.sapata import dados_iniciais
    outro = tmp_path / ("s1" + dd.EXTENSAO_DOCUMENTO)
    dd.gravar(sd.novo(dados_iniciais()), outro)
    k.perguntar_arquivo = lambda salvar: str(outro)
    assert not k.abrir() and "viga alavanca" in k.mensagem.text() and _ps(k) == _ps(j)


def test_comando_no_ribbon(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    assert any(c.id == "armaduras.alavanca" for c in janela.registro.todos())
    assert janela.abrir_alavanca()
    assert janela._janela_alavanca.vista.doc.aplicacao["tipo"] == "alavanca"
    janela._janela_alavanca.close()
