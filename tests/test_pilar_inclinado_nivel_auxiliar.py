"""D-576 com K.9a2: a viga de um nível auxiliar (patamar a meia altura) liga ao pilar inclinado no corte dele NAQUELA cota.

À mão: P1 0,40 × 0,20 inclinado, base em (0; 0) na Fundação (0 m) e topo em (3,00; 0) na Cobertura (6 m): o eixo anda
0,50 m por metro. O Térreo (3 m) tem o nível auxiliar 1 a 1,50 m abaixo (cota 1,50): ali o eixo está em x = 0,75. A viga
VP, ao longo de y em x = 0,75, passa pelo centro do corte dessa cota e a 0,75 m do corte da base (meia seção = 0,224 m): só
o corte da cota 1,50 a acha. A viga em x = 0 passa pelo corte da base, e o pilar não está ali na cota 1,50.
"""
import pytest

from estructo.modelo import NivelAuxiliar, Pavimento
from estructo.modelo import elementos as el
from tests.test_portico_espacial import _pilar, _projeto


def _gerar(x):
    from estructo.analitico import portico
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Térreo", 3.0, 3.0, "Tipo"),
                         Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    fund, ter, _cob = ed.pavimentos
    ter.niveis_auxiliares = [NivelAuxiliar(1, 1.50, "Patamar")]
    p = _pilar(ed, "P1", 0.0, 0.0, 0.40, 0.20, fund, ter, insercao="Centro", inclinado=True, topo_dx=3.00)
    el.sincronizar_lances(ed, p)
    q = _pilar(ed, "P2", x, 4.0, 0.30, 0.30, fund, ter, insercao="Centro")
    el.sincronizar_lances(ed, q)
    ter.vigas.append(el.Viga("VP", id="VP", b=0.15, h=0.40, pontos=[(x, 0.0), (x, 4.0)], nivel_auxiliar=1))
    return portico.gerar(proj, ed), p


def _nos_do_pilar(snap, p):
    return {n for b in snap.barras_de(p.id) for n in (b.no_i, b.no_j)}


def test_viga_do_patamar_liga_ao_corte_na_cota_dela():
    snap, p = _gerar(0.75)
    comuns = _nos_do_pilar(snap, p) & {n for b in snap.barras_de("VP") for n in (b.no_i, b.no_j)}
    assert [(snap.no(n).x, snap.no(n).y, snap.no(n).z) for n in comuns] == [pytest.approx((0.75, 0.0, 1.50))]


def test_viga_fora_do_corte_na_cota_dela_nao_liga():
    snap, p = _gerar(0.0)
    assert not _nos_do_pilar(snap, p) & {n for b in snap.barras_de("VP") for n in (b.no_i, b.no_j)}
