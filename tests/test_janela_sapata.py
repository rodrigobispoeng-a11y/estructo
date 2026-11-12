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
    assert j.B.value() == pytest.approx(200.0) and _comprimentos(j) == [290, 388]
    n = len(j.vista.historico.desfazer_pilha)
    j.B.setValue(240.0)                                   # reta de N1: 240 − 10 = 230 → C = 330
    assert _comprimentos(j) == [330, 388] and len(j.vista.historico.desfazer_pilha) == n + 1
    j.B.setValue(240.0)                                   # mesmo valor: nada a refazer
    assert len(j.vista.historico.desfazer_pilha) == n + 1
    assert j.vista.desfazer()
    assert _comprimentos(j) == [290, 388] and j.B.value() == pytest.approx(200.0)   # o campo acompanha
    assert j.vista.refazer() and j.B.value() == pytest.approx(240.0)


def test_dado_invalido_nao_muda_o_desenho(qtbot):
    j = JanelaSapata()
    qtbot.addWidget(j)
    antes = list(j.vista.doc.aplicacao["objetos"])
    j.bx.setValue(300.0)                                  # pilar de 3 m numa base de 2 m
    assert "ultrapassa" in j.mensagem.text() and j.vista.doc.aplicacao["objetos"] == antes


def test_malhas_trapezoidal_e_avisos(qtbot):
    j = JanelaSapata()
    qtbot.addWidget(j)
    usar, _bit, _n, _s = j.malhas["superior_x"]
    usar.setChecked(True)
    assert len(rf.posicoes(j.vista.doc, "S1")) == 3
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
                  lambda a: a["dados"].update(nome=5), lambda a: a.update(magro=5.0)):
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
