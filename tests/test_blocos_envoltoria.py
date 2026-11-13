"""Q.4c: envoltória das reações. Oráculo à mão: bloco de 4 estacas nos cantos de um quadrado de 1,5 m (Nokkentved,
R = N/4 ± M·0,75/(4·0,75²) = N/4 ± M/3), casos G, Q e vento escritos à mão."""
import math

import pytest

from estructo.fundacoes.blocos import cargas as cg
from estructo.fundacoes.blocos import envoltoria as ev
from estructo.fundacoes.blocos.contrato import Bloco, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.reacoes import nokkentved


def bloco(adm_c=600.0, adm_t=None):
    a = 0.75
    est = tuple(Estaca(f"E{i}", x, y, 0.4, adm_compressao=adm_c, adm_tracao=adm_t)
                for i, (x, y) in enumerate(((-a, -a), (a, -a), (a, a), (-a, a)), 1))
    return Bloco("B", ((-1.25, -1.25), (1.25, -1.25), (1.25, 1.25), (-1.25, 1.25)), 1.0, est,
                 (PilarNoBloco("P1", 0, 0, retangulo(0.4, 0.4)),), embutimento=0.05)


CASOS = [cg.CasoCarga("G", cg.PERMANENTE, {"P1": Esforcos(N=1200)}),
         cg.CasoCarga("Q", cg.VARIAVEL, {"P1": Esforcos(N=600)}),
         cg.CasoCarga("V", cg.VENTO, {"P1": Esforcos(My=900)})]


def test_envoltoria_e_geotecnia_a_mao():
    """Sem peso próprio. Características: G+Q → 450 em todas; G+Q+0,6V → 450 ± 180; G+0,5Q+V → 375 ± 300.
    E2 e E3 (lado +x): máx. 675 em CAR3. E1 e E4: mín. 75 em CAR3. ELU, na ordem do gerador (Q principal: 1,4G+1,4Q,
    1,0G+1,4Q, 1,4G+1,4Q+0,84V, 1,0G+1,4Q+0,84V; V principal: 1,4G+0,7Q+1,4V, 1,4G+1,4V, 1,0G+0,7Q+1,4V, 1,0G+1,4V):
    1,4G + 0,7Q + 1,4V → 525 ± 420, máx. 945 (ELU5); a favorável 1,0G + 1,4V → 300 ± 420, mín. −120 (ELU8).
    Geotecnia (adm 600, fator 1,0): taxa 675/600 = 1,125 em CAR3, não atende."""
    b = bloco()
    combs, _ = cg.gerar(CASOS, finalidades=(cg.ELU, cg.CARACTERISTICA), com_peso_proprio=False)
    r = ev.calcular(b, combs, metodo=nokkentved)
    e2 = r.estaca("E2")
    assert (e2.r_max, e2.comb_max) == (pytest.approx(945.0), "ELU5")
    assert (e2.taxa, e2.comb_critica, e2.situacao) == (pytest.approx(675 / 600), "CAR3", "NÃO ATENDE")
    e1 = r.estaca("E1")
    assert (e1.r_min, e1.comb_min) == (pytest.approx(-120.0), "ELU8 (permanentes favoráveis)")
    assert e1.taxa == pytest.approx(450 / 600) and e1.situacao == "OK"
    # grupo (G3): ΣR = 1800 em CAR1 e CAR2; η = 1 − arctg(0,4/1,5)/90 = 0,834095 (4 pares em 4 estacas);
    # 1800/(0,834095·2400) = 0,89918
    assert r.grupo_taxa == pytest.approx(1800 / (0.834095 * 2400), rel=1e-5) and r.grupo_comb == "CAR1"
    # com o fator 1,15 (se a D-201 confirmar): 675/(600·1,15) = 0,978
    r2 = ev.calcular(b, combs, metodo=nokkentved, fator_horizontal=1.15)
    assert r2.estaca("E2").taxa == pytest.approx(675 / 690) and r2.estaca("E2").situacao == "OK"
    # grupo com o fator: CAR1 (sem vento) segue 1800 e governa sobre CAR2 (1800/1,15)
    assert r2.grupo_taxa == pytest.approx(1800 / (0.834095 * 2400), rel=1e-5) and r2.grupo_comb == "CAR1"


def test_tracao_sem_admissivel_nao_atende():
    """G + V característica com My = 1200: 300 ± 400 → E1 = −100 (tração), E2 = 700."""
    casos = [cg.CasoCarga("G", cg.PERMANENTE, {"P1": Esforcos(N=1200)}),
             cg.CasoCarga("V", cg.VENTO, {"P1": Esforcos(My=1200)})]
    combs, _ = cg.gerar(casos, finalidades=(cg.CARACTERISTICA,), com_peso_proprio=False)
    r = ev.calcular(bloco(), combs, metodo=nokkentved)
    assert r.estaca("E1").r_min == pytest.approx(-100.0)
    assert r.estaca("E1").taxa == math.inf and r.estaca("E1").situacao == "NÃO ATENDE"
    r = ev.calcular(bloco(adm_t=200.0), combs, metodo=nokkentved)
    # E1: G só → 300/600 = 0,5; G + V → |−100|/200 = 0,5. E2: G + V → 700/600 = 1,167
    assert r.estaca("E1").taxa == pytest.approx(0.5) and r.estaca("E1").situacao == "OK"
    assert r.estaca("E2").taxa == pytest.approx(700 / 600)
    assert ev.calcular(bloco(adm_c=None), combs, metodo=nokkentved).estaca("E1").situacao == "-"
    with pytest.raises(ValueError):
        ev.calcular(bloco(), [])
