"""D-2668: a obra importada do TQS lê o momento da RPU (média ou extremo na largura) como o TQS usou nas tensões."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from estructo.lajes import elevacao_rpu as el
from estructo.lajes import hiperestatico as hp
from estructo.tqs import importar_rpus as ir
from estructo.tqs.rpu_dat import NUM_VETORES, RegistroRPU, leitura_dos_momentos, momento_na_qp


def _reg(sigma, media, menor, maior, hiper=0.0):
    """Seção maciça de 100 × 20 cm, P∞ = 20 tf, e = −5 cm, com as pontas repetidas (não entram na leitura)."""
    n = len(sigma)
    v = {16: sigma, 35: [20.0] * n, 1: [-5.0] * n, 36: [20.0] * n, 37: [100.0] * n, 29: media, 5: menor, 6: maior,
         32: [hiper] * n}
    return RegistroRPU(0, 1, 501, 1, ((0, 0),) * 4, 1000.0, 100.0, 20.0, 4, 1, 10.0, -1,
                       tuple(tuple(v.get(k, [0.0] * n)) for k in range(NUM_VETORES)))


def test_momento_pelas_tensoes_a_mao():
    """A = 2000 cm², I = 66 666,7 cm⁴, yi = 10 cm. Com M = 3 tf·m em 1 m: 300 000 kgf·cm + 20 000·(−5) = 200 000;
    σinf = −20 000/2000 + 200 000·10/66 666,7 = −10 + 30 = +20 kgf/cm². Com M = −2: −10 − 45 = −55 kgf/cm²."""
    reg = _reg([20.0, -55.0], [0.0] * 2, [0.0] * 2, [0.0] * 2)
    assert momento_na_qp(reg) == pytest.approx((3.0, -2.0), abs=1e-4)


def test_leitura_pela_media_e_pelo_extremo():
    """Momentos usados de 3 e −2 tf·m/m (as tensões da conta acima), com 0,5 de hiperestático: sem ele, 2,5 e −2,5."""
    sigma = [0.0, 20.0, -55.0, 0.0]
    medio = _reg(sigma, [0.0, 2.5, -2.5, 0.0], [0.0, 1.0, -6.0, 0.0], [0.0, 4.0, -1.0, 0.0], hiper=0.5)
    assert leitura_dos_momentos([medio]) == {"positivo": "Médio", "negativo": "Médio"}
    padrao = _reg(sigma, [0.0, 1.0, -2.5, 0.0], [0.0, 0.5, -6.0, 0.0], [0.0, 2.5, -1.0, 0.0], hiper=0.5)
    assert leitura_dos_momentos([padrao]) == {"positivo": "Máximo", "negativo": "Médio"}


def test_sem_leitura_clara_o_criterio_fica_o_do_programa():
    # o momento usado (3,0) fica no meio da média (2,5) e do extremo (3,5): nenhuma das duas
    meio = _reg([0.0, 20.0, 0.0], [0.0, 2.5, 0.0], [0.0, 2.0, 0.0], [0.0, 3.5, 0.0])
    assert leitura_dos_momentos([meio]) == {}
    # largura uniforme: a média e o extremo coincidem
    assert leitura_dos_momentos([_reg([0.0, 20.0, 0.0], [3.0] * 3, [3.0] * 3, [3.0] * 3)]) == {}
    assert leitura_dos_momentos([]) == {}


def test_criterio_do_edificio_na_importacao(monkeypatch, tmp_path):
    medio = _reg([0.0, 20.0, 0.0], [0.0, 3.0, 0.0], [0.0, 1.0, 0.0], [0.0, 5.0, 0.0])
    monkeypatch.setattr(ir, "planta_atual", lambda pasta: 1)
    monkeypatch.setattr(ir, "ler_pavimento", lambda pasta, planta: (None, [medio]))
    ed = SimpleNamespace(plantas=[SimpleNamespace(nome="Tipo", ldf=tmp_path / "Tipo.LDF")])
    edificio = SimpleNamespace(id="E", pavimentos=[SimpleNamespace(nome="Tipo", rpus=[SimpleNamespace(nome="RPU 2")])])
    (c,) = ir.criterios_das_rpus(ed, edificio)
    assert (c.chave, c.valor, c.alvo) == ("lajes_prot_momento_positivo", "Médio", "E")
    sem = SimpleNamespace(id="E", pavimentos=[SimpleNamespace(nome="Tipo", rpus=[])])
    assert ir.criterios_das_rpus(ed, sem) == []


def test_no_ato_a_leitura_acompanha_o_positivo():
    assert el.criterios_de_momento(hp.FINALIDADE_ATO, {"momento_positivo": "Médio"}) == ("Médio", "Médio")
    assert el.criterios_de_momento(hp.FINALIDADE_ATO, {"momento_negativo": "Médio"}) == ("Máximo", "Máximo")


# --- D-2669: a acomodação da ancoragem pela força em t = 0 -----------------------------------------------------------
def _cabo_reto(p0_tf):
    """RPU de 10 m com um cabo de 2 cordoalhas de 12,7 mm, reto (e = 0), ativo à esquerda, e a força do TQS dada (tf)."""
    from estructo.modelo.protensao_lajes import RegiaoProtensaoUniforme
    rpu = RegiaoProtensaoUniforme(pontos=[(0.0, 0.0), (10.0, 0.0)], largura=1.0, cordoalhas_por_cabo=2, nome="RPU 1")
    rpu.ancoragem = "Ativa à esquerda"
    n = len(p0_tf)
    v = {0: [1000.0 * i / (n - 1) for i in range(n)], 33: p0_tf, 36: [20.0] * n, 37: [100.0] * n, 40: [10.0] * n}
    reg = RegistroRPU(0, 1, 501, 1, ((0, 0),) * 4, 1000.0, 100.0, 20.0, 2, 1, 10.0, -1,
                      tuple(tuple(v.get(k, [0.0] * n)) for k in range(NUM_VETORES)))
    return rpu, reg


def _forca_a_mao(mm: float) -> list[float]:
    """Cabo reto de 10 m, 30 tf no macaco, k = 0,0035/m, acomodação além do cabo todo (alcance > 10 m): o diagrama é o
    espelho do atrito descido por igual. P0(x) = 2·P_L − P_a(x) − Δ, com P_a = 30·e^(−0,0035x), P_L = 30·e^(−0,035) e
    Δ da área: ∫(P_a − P0)dx = δ·Ep·Ap, Ap = 2 × 1,01 cm² (12,7 mm engraxada), Ep = 210 000 MPa."""
    import math

    from estructo.lajes.elevacao_rpu import cordoalha_da_bitola
    ap = 2 * cordoalha_da_bitola(12.7)[0] * 1e-4                                  # m²
    area = mm / 1000.0 * 210000.0 * 1000.0 * ap / 9.80665                         # tf·m
    pl = 30.0 * math.exp(-0.035)
    integral = 30.0 * (1.0 - math.exp(-0.035)) / 0.0035
    delta = (area - 2.0 * (integral - 10.0 * pl)) / 10.0
    return [2.0 * pl - 30.0 * math.exp(-0.0035 * x) - delta for x in range(11)]


@pytest.mark.parametrize("mm", [6.0, 10.0])
def test_acomodacao_pela_forca_do_tqs(mm):
    assert ir.acomodacao_do_tqs([_cabo_reto(_forca_a_mao(mm))]) == mm


def test_forca_que_nenhuma_acomodacao_reproduz():
    assert ir.acomodacao_do_tqs([_cabo_reto([15.0] * 11)]) is None
    assert ir.acomodacao_do_tqs([]) is None
