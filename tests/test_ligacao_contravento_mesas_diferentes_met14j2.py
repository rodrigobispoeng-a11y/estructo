"""MET.14j2 com a BP.2d: contraventamento, chapas de mesa e assento no pilar de mesas diferentes. Oráculo: o pilar de mesas trocadas, ligado na mesa de cima, é a
mesma peça que o outro ligado na de baixo."""
from __future__ import annotations

import numpy as np
import pytest
from test_i_mono_e_t_bp2c import MONO, WT, biblioteca  # noqa: F401
from test_i_mono_e_t_saidas_bp2c import INVERTIDO, inverter
from test_ligacao_contravento_met14j import _diagonal

from estructo.aco import ligacao_contravento as cv
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt

pytestmark = pytest.mark.usefixtures("biblioteca")
ACO, VIGA = "ASTM A572 Gr. 50", "W 250 × 17,9"


def _entrada(tipo: str, perfil: str, baixo: bool, contra: bool) -> lt.Parametros:
    p = lt.sugerir(tipo, gd.barra("Viga", VIGA, ACO), gd.barra("Pilar", perfil, ACO), mesa_de_baixo=baixo)
    if contra:
        p = cv.sugerir(p, [_diagonal(45)])
    p.casos = {"A": (0.0, 0.0, -20.0, 0.0, 0.0, 0.0) + (60.0,) * contra}
    return p


@pytest.mark.parametrize("tipo, contra", [(lt.CHAPA_SIMPLES, True), (lt.TOPO, True), (lt.CHAPAS_DE_MESA, False), (lt.ASSENTO, False)])
def test_na_mesa_de_baixo_e_a_ligacao_do_pilar_virado(biblioteca, tipo, contra):  # noqa: F811
    inverter(biblioteca)
    a, b = (lt.montar(gd.ler(gd.guardar(_entrada(tipo, perfil, baixo, contra)))) for perfil, baixo in ((MONO, True), (INVERTIDO, False)))
    assert [(p.nome, round(p.t, 6)) for p in a.pecas] == [(p.nome, round(p.t, 6)) for p in b.pecas]
    for p, q in zip(a.pecas, b.pecas):
        assert all(np.allclose(x, y) for x, y in zip(p.poligonos, q.poligonos)), p.nome
    assert [s.nome for s in a.soldas] == [s.nome for s in b.soldas] and len(a.parafusos) == len(b.parafusos)


def test_diagonais_nas_duas_mesas_diferentes_do_pilar():
    """A chapa de nó de cada lado se solda na mesa que recebe a viga daquele lado, 250 × 16 aqui e 150 × 12,5 do outro."""
    p = lt.sugerir_outra(_entrada(lt.CHAPA_SIMPLES, MONO, False, True))
    p.outra = cv.sugerir(p.outra, [_diagonal(45)])           # a mesa é outra, e a chapa de lá se sugere à parte
    p.outra.casos = dict(p.casos)
    g = lt.montar(p)
    chapas = [x for x in g.pecas if x.nome.startswith(lt.CHAPA_DE_NO)]
    assert len(chapas) == 2
    t = {x.nome: g.peca(next(s.na for s in g.soldas if s.de == x.nome and s.na.startswith("Pilar"))).t for x in chapas}
    assert sorted(t.values()) == pytest.approx([0.0125, 0.016])


@pytest.mark.parametrize("tipo, contra", [(lt.CHAPA_SIMPLES, True), (lt.CHAPAS_DE_MESA, False), (lt.ASSENTO, False)])
def test_viga_em_t_nao_tem_a_mesa_de_baixo(tipo, contra):
    viga, pilar = gd.barra("Viga", WT, ACO), gd.barra("Pilar", "HP 250 × 62,0", ACO)
    with pytest.raises(lm.LigacaoInvalida, match="perfil T"):
        p = lt.sugerir(tipo, viga, pilar)
        cv.sugerir(p, [_diagonal(45)]) if contra else lt.montar(p)


def test_enrijecedor_do_pilar_so_na_mesa_da_viga_em_t():
    p = lt.sugerir(lt.TOPO, gd.barra("Viga", WT, ACO), gd.barra("Pilar", "HP 250 × 62,0", ACO))
    p.enrijecedores, p.casos = 10.0, {"A": (0.0, 0.0, -20.0, 0.0, 0.0, 0.0)}
    nomes = [x.nome for x in lt.montar(p).pecas if "nrijecedor" in x.nome]
    assert nomes and all("superior" in x for x in nomes)
