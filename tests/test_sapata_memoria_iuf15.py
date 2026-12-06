"""IU.F15 (05/12/2026, desempenho): contas puras da sapata guardadas pelo conteúdo (área da seção, peso próprio
variável no retângulo e no polígono, armadura de flexão da seção real). Otimização que não muda nenhum valor; oráculo:
a conta direta (`_area_secao`, `_retangulo`, `_poligono`, `_armadura_flexao_secao`), chamada no próprio teste, bit a
bit, inclusive com 0.0 e −0.0 e com outra forma de mesma geometria."""
import numpy as np
import pytest

from estructo.fundacoes.sapatas.sapatacalc import design as de
from estructo.fundacoes.sapatas.sapatacalc import forma as fo


@pytest.fixture(autouse=True)
def _limpo():
    fo._MEMORIA.clear(), fo._CHAVES_FORMA.clear(), de._MEMORIA_FLEXAO.clear()
    yield


def _forma():
    return fo.Forma(3.2, 2.4, 0.80, 0.30, -0.35, 0.45, -0.25, 0.30)


def test_area_secao_guardada_igual_a_conta_direta():
    f = _forma()
    for eixo, s, trecho in ((0, 0.1, None), (1, -0.4, None), (0, 0.6, (-0.5, 0.7)), (1, 0.0, None), (1, -0.0, None)):
        a = f.area_secao(eixo, s, trecho=trecho)
        assert a == f._area_secao(eixo, s, 4001, trecho)
        assert f.area_secao(eixo, s, trecho=trecho) == a                       # da memória
    # outra instância com a mesma geometria usa a mesma conta; outra geometria, outra conta
    assert fo.Forma(*[getattr(f, c) for c in ("B", "L", "h", "h0", "px0", "px1", "py0", "py1")]).area_secao(0, 0.1) \
        == f._area_secao(0, 0.1, 4001, None)
    g = fo.Forma(3.2, 2.4, 0.85, 0.30, -0.35, 0.45, -0.25, 0.30)
    assert g.area_secao(0, 0.1) == g._area_secao(0, 0.1, 4001, None) != f.area_secao(0, 0.1)


def test_chave_separa_zero_negativo_e_tipo():
    assert fo._chave(0.0) != fo._chave(-0.0)
    assert fo._chave(1.0) != fo._chave(np.float64(1.0))
    assert fo._chave(1) != fo._chave(1.0)


def test_peso_variavel_guardado_igual():
    f = _forma()
    peso = fo.PesoVariavel(f, 25.0)
    for ret in ((-1.6, 0.2, -1.2, 1.2), (0.0, 1.6, -1.2, 0.4), (-0.3, 0.3, -0.2, 0.2)):
        assert peso.retangulo(*ret) == peso._retangulo(*ret)
        assert peso.retangulo(*ret) == fo.PesoVariavel(f, 25.0)._retangulo(*ret)
    poli = [(-0.5, -0.4), (0.6, -0.4), (0.6, 0.5), (-0.5, 0.5)]
    assert peso.poligono(poli) == peso._poligono(poli)
    assert fo.PesoVariavel(f, 24.0).poligono(poli) == fo.PesoVariavel(f, 24.0)._poligono(poli) != peso.poligono(poli)


def test_flexao_da_secao_guardada_igual_e_copia():
    f = _forma()
    mat = de.Materiais(30.0, 500.0, 1.4, 1.15, 12.5, 15.0)
    u, t = f.perfil(0, 0.2)
    for md in (150.0, 420.0, 0.0):
        a = de.armadura_flexao_secao(md, u, t, 0.72, mat)
        assert a == de._armadura_flexao_secao(md, u, t, 0.72, mat)
        a["As"] = -1.0                                   # quem recebe pode mexer no dict sem estragar a memória
        assert de.armadura_flexao_secao(md, u, t, 0.72, mat)["As"] != -1.0 or md == 0.0
