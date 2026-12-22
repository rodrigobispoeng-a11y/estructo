"""D-1702 (OBRA-9 R02, VPROT201/VPROT204): ELU da protendida com armadura dupla.

Achado: a VPROT201 (19 × 85, contínua) e a VPROT204 (30 × 40) passavam do limite de ductilidade x/d no M− dos
apoios com poucas cordoalhas, e o ELU era recusado («use armadura de compressão»). O laço então subia as cordoalhas
até o ELU passar, e com isso o ato estourava a compressão (VPROT201: 11 cordoalhas com σc = −23,7 MPa no ato, limite
0,7·fckj = −17,5). As vigas comuns já resolvem x/d com armadura dupla (14.6.4.3 e 17.2.4.1, `vigas.flexao`): a
protendida agora faz o mesmo e a VPROT201 fica em 8 cordoalhas, passando em serviço, ato e ELU.

Oráculo à mão (sem o código), seção 20 × 50, fck 30, d′ = 5 cm, CA-50, ativa não aderente Ap = 1 cm² no fundo
(y = 5 cm), σp∞ = 1000 MPa e Δσp = 100 MPa, Md = +300 kN·m:
- d = 50 − 5 = 45 cm; dp = 50 − 5 = 45 cm; Np = 1 · min(1000 + 100; 1710/1,15) / 10 = 110 kN (17.2.2);
- x_lim = 0,45 · 45 = 20,25 cm (14.6.4.3); fcd = 30/1,4 = 2,142857 kN/cm²;
  Rc = 0,85 · fcd · 20 · 0,8 · 20,25 = 590,143 kN; z = 0,4 · 20,25 = 8,1 cm (17.2.2, bloco retangular);
- M_lim (momentos na passiva tracionada) = 590,143 · (45 − 8,1) − 110 · (45 − 45) = 21 776,3 kN·cm;
- ΔM = 30 000 − 21 776,3 = 8 223,7 kN·cm; ε′s = 0,0035 · (20,25 − 5) / 20,25 = 0,002636 > εyd = 0,00207 → σ′s = fyd
  = 43,478 kN/cm²; As′ = 8 223,7 / (43,478 · 40) = 4,729 cm²;
- As = (590,143 − 110 + 4,729 · 43,478) / 43,478 = 15,772 cm².
"""
from __future__ import annotations

import numpy as np
import pytest

from estructo.protensao.vigacalc import esforcos as ef
from estructo.protensao.vigacalc import protensao_calculo as pc
from estructo.vigas import flexao as fx


def test_armadura_dupla_quando_passa_de_x_lim():
    sp = pc.SecaoProt(fx.Secao(20.0, 50.0, 20.0, 0.0))
    par = pc.Parametros()
    assert par.dl == 5.0 and par.fyk == 500.0
    _, dutil = pc._elu(sp, 30.0, par, 300.0, 5.0, 1.0, 1000.0, 100.0)
    assert not dutil                                       # com armadura simples passa de x/d
    as_t, as_c, ok = pc._elu_dupla(sp, 30.0, par, 300.0, 5.0, 1.0, 1000.0, 100.0)
    assert ok
    assert as_c == pytest.approx(4.729, abs=0.005)
    assert as_t == pytest.approx(15.772, abs=0.01)


def test_sem_excesso_de_x_fica_a_armadura_simples():
    sp = pc.SecaoProt(fx.Secao(20.0, 50.0, 20.0, 0.0))
    par = pc.Parametros()
    as_s, _ = pc._elu(sp, 30.0, par, 100.0, 5.0, 1.0, 1000.0, 100.0)
    assert pc._elu_dupla(sp, 30.0, par, 100.0, 5.0, 1.0, 1000.0, 100.0) == (as_s, 0.0, True)


def test_viga_que_passava_de_x_d_fecha_o_elu_com_as_comprimida():
    """Biapoiada 8 m, 20 × 50, g = 30 e q = 5 kN/m (3 e 0,5 tf/m), 2 cordoalhas: Md ≈ 1,4·(240 + 40) = 392 kN·m não cabe
    com armadura simples; com a dupla o ELU passa e a As′ aparece em cima, no meio do vão."""
    mod = ef.Modelo([ef.Tramo(8.0, 3.0, 0.5)], (ef.SIMPLES, ef.SIMPLES), [], [])
    sec = fx.Secao(20.0, 50.0, 20.0, 0.0)
    d = pc.dimensionar(mod, sec, 30.0, pc.Parametros(n_fixo=2))
    assert d.ok_elu
    meio = int(np.argmin(np.abs(np.asarray(d.x) - 4.0)))
    assert d.as_sup[meio] > 0.5
    assert any("armadura dupla" in a for a in d.avisos)
