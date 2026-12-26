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


# --- 10/11/2026: fundo, destaque da borda cortada e paleta (valores de cor amostrados da referência do Eng. Rodrigo)
def test_fundo_e_destaque_da_borda_no_estilo_e_no_arquivo():
    e = es.EstiloVisualizacao()
    assert e.fundo == es.FUNDO_AUTOMATICO and e.corte.cor_contorno is None and e.validar() == []
    e.fundo = "Esmaecido claro"
    e.corte.cor_contorno = es.CORES_BORDA_CORTADA[1]
    assert e.validar() == []
    volta = es.construir_estilo(es._como_json(es.dados_do_estilo(e)))
    assert volta.fundo == "Esmaecido claro"
    assert volta.corte.cor_contorno == pytest.approx((0xEF / 255, 0x11 / 255, 0xFA / 255))
    e.fundo = "Rosa"
    assert any("fundo" in m for m in e.validar())


def test_paletas_com_os_valores_da_referencia():
    assert len(es.PALETA) == 30 and len(es.CORES_BORDA_CORTADA) == 9
    assert es.PALETA[0] == pytest.approx((0xAD / 255, 0x14 / 255, 0x57 / 255))
    assert es.FUNDOS["Branco"] == ((1.0, 1.0, 1.0), None)
    assert all(es.cor_valida(c) for c in es.PALETA + es.CORES_BORDA_CORTADA)
    assert es.PERFIS_PRE_DEFINIDOS["Concreto claro"].validar() == []
