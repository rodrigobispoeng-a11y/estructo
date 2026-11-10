"""Pedido de 10/11/2026: perfis de estilo de visualização pré-definidos, que o usuário aplica ou personaliza."""
import pytest

from estructo import estilo3d as es


def test_perfis_pre_definidos_e_do_usuario():
    e = es.EstiloVisualizacao()
    assert es.nomes_dos_perfis(e)[:5] == ["Padrão", "Cores por tipo", "Lajes transparentes", "Raio X", "Apresentação"]
    raio_x = es.aplicar_perfil(e, "Raio X")
    assert all(raio_x.opacidade(t) == pytest.approx(0.35) for t in es.TIPOS_ESTILO)
    lajes = es.aplicar_perfil(e, "Lajes transparentes")
    assert lajes.opacidade("Laje") == pytest.approx(0.35) and lajes.opacidade("Viga") == 1.0
    # personalizar: parte do Raio X, pilar vermelho, salva como "Meu"
    raio_x.cores["Pilar"] = (1.0, 0.0, 0.0)
    es.salvar_perfil(raio_x, "Meu")
    assert "Meu" in es.nomes_dos_perfis(raio_x) and raio_x.validar() == []
    volta = es.aplicar_perfil(es.aplicar_perfil(raio_x, "Padrão"), "Meu")
    assert volta.cor("Pilar") == (1.0, 0.0, 0.0) and volta.opacidade("Laje") == pytest.approx(0.35)
    assert "Meu" in volta.perfis                                    # aplicar não perde os perfis do usuário
    with pytest.raises(ValueError):
        es.salvar_perfil(volta, "Padrão")                          # pré-definido não se sobrescreve
    with pytest.raises(KeyError):
        es.aplicar_perfil(volta, "Nenhum")
    assert es.PERFIS_PRE_DEFINIDOS["Padrão"] == es.EstiloVisualizacao()   # aplicar não altera o pré-definido


def test_perfil_vai_e_volta_pelo_arquivo(tmp_path):
    from estructo.modelo import Obra, Projeto, arquivo
    proj = Projeto(obra=Obra("X", autores=["A"]))
    es.salvar_perfil(proj.estilo_3d, "Meu")
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "p.estr"))
    assert lido.estilo_3d == proj.estilo_3d and "Meu" in lido.estilo_3d.perfis


def test_janela_aplica_salva_e_exclui_perfil(qtbot):
    from estructo_ui.janelas.estilos_3d import JanelaEstilos3D
    j = JanelaEstilos3D(es.EstiloVisualizacao())
    qtbot.addWidget(j)
    assert j.perfil.currentText() == "Padrão" and not j.excluir_perfil_botao.isEnabled()
    j.aplicar_perfil("Raio X")
    assert j.transp_tipo["Laje"].value() == 65 and j.estilo.opacidade("Pilar") == pytest.approx(0.35)
    assert j.barra.botao_aplicar.isEnabled()
    assert not j.salvar_como_perfil("Padrão")                         # pré-definido: recusa com a mensagem
    assert j.salvar_como_perfil("Meu raio X") and j.perfil.currentText() == "Meu raio X"
    assert j.excluir_perfil_botao.isEnabled()
    j.aplicar_perfil("Apresentação")
    assert j.hachura.currentText() == "Sem hachura" and "Meu raio X" in j.estilo.perfis
    assert j.excluir_perfil("Meu raio X") and "Meu raio X" not in j.estilo.perfis
