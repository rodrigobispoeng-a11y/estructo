"""VI.11d3c8 (D-2454): lote de vigas isoladas do yg do cortante (`tools/vigas_yg_tqs.py`)."""
import pytest

from tools.vigas_yg_tqs import LOTE, VAO, carga, edificio


def test_carga_da_viga_articulada_pela_conta_a_mao():
    # 15 × 50, fck 30, kmd 0,10: fcd = 21,43 MPa; Md = 0,10·0,15·0,455²·21429 = 66,54 kN·m; Mk = 47,53;
    # q = 8·47,53/64 = 5,94; menos o peso próprio 25·0,15·0,50 = 1,875 → 4,07 kN/m
    assert carga(0.15, 0.50, 30.0, 0.10, True) == pytest.approx(4.07, abs=0.01)
    assert carga(0.15, 0.50, 30.0, 0.10, False) == pytest.approx(7.04, abs=0.01)      # 12·47,53/64 − 1,875


@pytest.mark.parametrize("nome", list(LOTE))
def test_lote_tem_uma_secao_por_planta_e_as_duas_familias(nome):
    fck, secoes = LOTE[nome]
    e = edificio(nome)
    assert e.fck == fck
    assert [{(v.b, v.h) for v in p.vigas} for p in e.pavimentos[1:]] == [{s} for s in secoes]
    for pav in e.pavimentos[1:]:
        assert len(pav.vigas) == 40
        assert sum(bool(v.articulacoes) for v in pav.vigas) == 20
        assert all(v.pontos[1][0] - v.pontos[0][0] == VAO for v in pav.vigas)
        for familia in (pav.vigas[:20], pav.vigas[20:]):
            q = [v.cargas[0].valor for v in familia]
            assert q == sorted(q)


def test_cobrimento_do_lote_chega_ao_pacote_da_ponte():
    from estructo.tqs.ida import cobrimentos
    assert [cobrimentos(edificio(n))["viga/pilar"] for n in ("YG 30", "YG 30C25", "YG 30C40")] == [3.0, 2.5, 4.0]
