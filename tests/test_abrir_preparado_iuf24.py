"""IU.F24 (06/12/2026): `cena3d.preparar` (rodado ao abrir o projeto numa linha de cálculo) deixa prontos o recorte
dos encontros e a malha de cada prisma; a cena montada depois na linha da interface acha tudo guardado e mostra o
mesmo que sem a preparação."""
from estructo.cena3d import Cena3D, preparar
from estructo.geometria import encontros
from estructo.geometria import malha3d
from tests.test_cena3d import _edificio


def _exibidos(edificio):
    cena = Cena3D()
    cena.carregar(edificio)
    return cena.exibidos


def test_preparar_adianta_recorte_e_malha_sem_mudar_a_cena():
    e = _edificio()
    sem = _exibidos(e)
    encontros._ULTIMO.clear()
    malha3d._peca.cache_clear()
    preparar(e)
    feitas = malha3d._peca.cache_info().currsize
    assert feitas > 0
    chamadas = []
    original = encontros._recortar_encontros
    encontros._recortar_encontros = lambda *a: chamadas.append(a) or original(*a)
    try:
        com = _exibidos(e)
    finally:
        encontros._recortar_encontros = original
    assert chamadas == []                              # o recorte já estava pronto
    assert com == sem                                  # mesma cena, prisma a prisma
    for p in com.values():
        malha3d._peca(p)
    assert malha3d._peca.cache_info().currsize == feitas   # nenhuma malha nova
