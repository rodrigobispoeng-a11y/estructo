"""D.2M: modelos de vista e arranjos do modelador (dados, sem Qt)."""
import pytest

from estructo.vistas import (
    ModeloVista, janelas_do_arranjo, modelo_padrao_da_janela, modelos_iniciais, validar_modelos,
)


def test_tres_modelos_iniciais_validos():
    modelos = modelos_iniciais()
    assert [m.nome for m in modelos] == ["Modelagem", "Fôrmas", "Verificação"]
    assert validar_modelos(modelos) == []
    assert modelos[0].fundo == "Escuro" and modelos[1].cotas and modelos[1].notas


def test_arranjos_e_modelo_por_janela():
    assert janelas_do_arranjo("Só planta") == ("Planta",)
    assert janelas_do_arranjo("Planta e elevação") == ("Planta", "Elevação")
    with pytest.raises(ValueError):
        janelas_do_arranjo("Quatro janelas")
    assert modelo_padrao_da_janela("Elevação") == "Fôrmas" and modelo_padrao_da_janela("3D") == "Modelagem"


def test_validacao_de_modelos():
    ruim = ModeloVista("", fundo="Cinza", detalhe="Máximo", elementos=["Pilares", "Telhas"])
    assert len(ruim.validar()) == 4
    assert any("repetido" in e for e in validar_modelos([ModeloVista("A"), ModeloVista("A")]))
    assert validar_modelos([])


def test_modelos_no_projeto_salvos(tmp_path):
    from estructo.modelo import Projeto, validar
    from estructo.modelo.arquivo_provisorio import abrir, de_dicionario, para_dicionario, salvar
    p = Projeto()
    p.modelos_vista[0].fundo = "Claro"
    assert abrir(salvar(p, tmp_path / "v.estructo.json")).modelos_vista == p.modelos_vista
    dados = para_dicionario(Projeto())
    del dados["projeto"]["modelos_vista"]
    assert [m.nome for m in de_dicionario(dados).modelos_vista] == ["Modelagem", "Fôrmas", "Verificação"]
    p.modelos_vista = []
    assert any(x.caminho == "modelos_vista" for x in validar(p))
