"""Estilo de visualização do 3D (I.6c/I.6d, VIS-06 e VIS-07): validação, arquivo e ladrilho da hachura."""
import numpy as np
import pytest

from estructo.cena3d import Cena3D, RendererNulo
from estructo.estilo3d import CORES_TIPO, HACHURAS, EstiloVisualizacao, construir_estilo
from estructo.modelo import Obra, Projeto, arquivo, validar
from estructo_ui.vista3d import hachura


def test_estilo_padrao_valido_e_erros():
    assert EstiloVisualizacao().validar() == []
    e = EstiloVisualizacao()
    e.cores["Pilar"] = (1.2, 0.0, 0.0)
    e.opacidades["Viga"] = 0.0
    e.corte.hachura = "Xadrez"
    e.corte.espacamento = 0.0
    assert len(e.validar()) == 4
    p = Projeto(obra=Obra("X", autores=["A"]))
    p.estilo_3d = e
    assert sum(1 for x in validar(p) if x.caminho == "estilo_3d") == 4
    with pytest.raises(ValueError):
        Cena3D(RendererNulo()).definir_estilo(e)


def test_estilo_grava_e_abre_igual_e_arquivo_antigo_fica_com_o_padrao(tmp_path):
    p = Projeto(obra=Obra("X", autores=["A"]))
    p.estilo_3d.cores["Laje"] = (0.1, 0.2, 0.3)
    p.estilo_3d.opacidades["Pilar"] = 0.4
    p.estilo_3d.corte.hachura = "Concreto"
    p.estilo_3d.corte.cor_hachura = (0.0, 0.0, 1.0)
    caminho = arquivo.salvar(p, tmp_path / ("p" + arquivo.EXTENSAO))
    q = arquivo.abrir(caminho)
    assert q.estilo_3d == p.estilo_3d
    assert isinstance(q.estilo_3d.corte.cor_hachura, tuple)
    assert construir_estilo({}).cores == CORES_TIPO
    with pytest.raises(TypeError):
        construir_estilo({"corte": {"textura": 1}})
    with pytest.raises(TypeError):
        construir_estilo({"cores": "abc"})
    # arquivo de antes do I.6d: sem a chave, abre com o estilo padrão
    from estructo.modelo import arquivo_provisorio as prov
    dados = prov.para_dicionario(p)
    del dados["projeto"]["estilo_3d"]
    assert prov.de_dicionario(dados).estilo_3d == EstiloVisualizacao()


@pytest.mark.parametrize("nome", HACHURAS)
def test_ladrilho_sem_emenda(nome):
    """O ladrilho se repete sem degrau: a última coluna e a primeira, lado a lado, continuam a linha (diagonal
    deslocada de um pixel por linha; horizontal e vertical iguais)."""
    m = hachura.mascara(nome)
    assert m.shape == (hachura.LADO, hachura.LADO)
    if nome == "Sem hachura":
        assert not m.any()
        return
    assert 0.02 < m.mean() < 0.5
    if nome == "Diagonal":
        assert np.array_equal(np.roll(np.roll(m, 1, axis=0), 1, axis=1), m)    # invariante ao passo (1, 1)
    if nome == "Horizontal":
        assert (m == m[:, :1]).all()
    if nome == "Vertical":
        assert (m == m[:1, :]).all()


def test_imagem_da_hachura_usa_as_duas_cores():
    img = hachura.imagem("Diagonal", (1.0, 1.0, 1.0), (0.0, 0.0, 0.0))
    cores = {tuple(c) for c in img.reshape(-1, 3)}
    assert cores == {(255, 255, 255), (0, 0, 0)}
