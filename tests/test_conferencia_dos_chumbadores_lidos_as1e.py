"""AS.1e: chumbadores lidos de um IFC (D-3485) e parafusos lançados no modelo que prendem peça lida de um arquivo.

A placa de base do pórtico de `ifc_metalico_sintetico` vai de z = −25 a 0 mm, 400 × 300, com furos de 27 mm a (±150; ±100) do pilar. Ali a porca de
1" entra na mesa, que acaba em y = 82,5; os testes levam os furos a (±100; ±100), a 48 mm da mesa, e deixam um caso com o furo do arquivo."""
from __future__ import annotations

import numpy as np
import pytest
from test_conferencia_dos_parafusos_lidos_as1c import cru, lugares, por  # noqa: F401  (fixture)
from test_conferencia_do_aco_as1b import com_furos_no_pilar

from estructo.aco import conferencia_modelo as cf
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import pecas_soldadas as ps


@pytest.fixture
def lido(cru):  # noqa: F811
    e = com_furos_no_pilar(cru)
    furar(e, 100.0)
    return e


def furar(e, a: float) -> None:
    """Os quatro furos da placa de base a (±a; ±100) do pilar."""
    pilar = next(p for p in e.detalhamentos_metalicos[0].pecas if p.elemento == pd.PILAR)
    x = pilar.lugares[0]
    R = np.column_stack([x.es, x.eu, x.ev])
    pe = np.array([x.origem[0], x.origem[1], 0.0])
    placa = next(p for p in pilar.partes if p.tipo == pd.CHAPA)
    placa.furos = [(*((pe + (i * a, j * 100.0, 0.0) - x.origem) @ R), *(R.T @ (0.0, 0.0, -1.0)), 27.0) for i in (-1, 1) for j in (-1, 1)]


def chumbar(e, x: float, y: float, topo: float, d: float = 25.4) -> None:
    """Um chumbador reto de 500 mm, de prumo, com a ponta de cima em `topo` (mm)."""
    parte = pd.ParteDetalhada(pd.CHUMBADOR, '1"', eixo=[(0.0, 0.0, 0.0), (500.0, 0.0, 0.0)], espessura=d)
    e.detalhamentos_metalicos[0].pecas.append(pd.PecaDetalhada("CB1", pd.AVULSA, [parte], [pd.LugarDaPeca((x, y, topo), (0.0, 0.0, -1.0), (1.0, 0.0, 0.0))]))


def test_chumbador_no_furo_da_placa_nao_tem_caso(lido):
    for x in (-100.0, 100.0):
        for y in (-100.0, 100.0):
            chumbar(lido, x, y, 60.0)
    assert cf.conferir_tudo(lido) == ([], ())


def test_porca_que_entra_na_mesa_do_pilar(lido):
    furar(lido, 150.0)                                       # a mesa vai de x = 145 a 155 e acaba a 17,5 mm do eixo; a porca tem 23,4 de raio
    chumbar(lido, 150.0, 100.0, 60.0)
    assert ["chumbador dentro da peça"] == [c.texto for c in cf.conferir(lido)]


def test_rosca_curta_acima_da_placa(lido):
    chumbar(lido, 100.0, 100.0, 30.0)                        # 30 mm acima da placa; 1" pede 36 de arruela, porca e fios
    [c] = cf.conferir(lido)
    assert c.tipo == cf.PEGA and set(c.nomes) == {"P1", 'Chumbador 1"'} and c.medida == pytest.approx(6.0, abs=0.05)


def test_chumbador_fora_da_placa(lido):
    chumbar(lido, 1000.0, 100.0, 60.0)
    assert [c.texto for c in cf.conferir(lido)] == ["não atravessa placa nenhuma"]


def test_placa_sem_o_furo_do_chumbador(lido):
    chumbar(lido, 90.0, 100.0, 60.0)                        # 10 mm fora do furo, que só tem 1,6 mm de folga
    [c] = por(lido, cf.CHOQUE)
    assert "não tem o furo" in c.texto and set(c.nomes) == {"P1", 'Chumbador 1"'}


def test_diametro_desconhecido_fica_de_fora_com_o_nome(lido):
    chumbar(lido, 100.0, 100.0, 60.0, d=28.0)
    assert cf.conferir_tudo(lido)[1] == ("chumbadores de 28 mm do arquivo",)


def test_chumbador_lido_do_pilar_que_mudou_sai(lido):
    chumbar(lido, 100.0, 100.0, 30.0)
    lido.pilares[0].x -= 0.5
    assert not [c for c in cf.conferir(lido) if 'Chumbador 1"' in c.nomes]


# --- parafuso do modelo em peça lida ------------------------------------------------------------------------------------
def test_parafuso_do_modelo_no_furo_da_chapa_lida(lido):
    x = lugares(lido).pop(0)
    lido.parafusos_metalicos.append(ps.ParafusosMetalicos("PF1", lugares=[tuple(c / 1000 for c in x[:3])], direcao=tuple(x[3:6])))
    assert cf.conferir(lido) == []                           # prende a mesa e a chapa de topo soldada na viga, nos furos do arquivo


def test_parafuso_do_modelo_onde_o_arquivo_nao_tem_furo(lido):
    x = lugares(lido)[0]
    meio = (x[0] / 1000, x[1] / 1000, 2.745)                 # entre os furos de 2,645 e 2,845
    lido.parafusos_metalicos.append(ps.ParafusosMetalicos("PF1", lugares=[meio], direcao=tuple(x[3:6])))
    casos = cf.conferir(lido)
    assert {c.tipo for c in casos} == {cf.CHOQUE} and all("não tem o furo" in c.texto for c in casos)
    assert {n for c in casos for n in c.nomes} == {"PF1", "P1", "V1"}
