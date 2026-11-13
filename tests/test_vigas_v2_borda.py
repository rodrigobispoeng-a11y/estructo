"""V.2 (D-281): borda em kN e m do motor de flexão e segundo cálculo pelo núcleo de seção dos pilares.

O núcleo (`estructo/concreto/secao`, U.2–U.3) integra o diagrama parábola-retângulo exato (8.2.10.1) e desconta o
concreto no lugar das barras; o motor do VigaCalc usa o bloco retangular de 0,8x (17.2.2). Para seção retangular com o
aço escoando (domínios 2 e 3) os dois MRd diferem pelo braço de alavanca, menos de 1 % nos exemplos usuais; a
tolerância de 1,5 % foi fixada antes de rodar, pela diferença entre os dois diagramas da norma, e não pelo resultado."""
from __future__ import annotations

import math

import pytest

from estructo.concreto.secao import elu
from estructo.concreto.secao.geometria import Barra, SecaoConcreto
from estructo.concreto.secao.materiais import Concreto
from estructo.vigas import flexao as fx


def test_borda_em_kn_e_m_reproduz_bastos():
    """Bastos, 1º exemplo (p. 18): bw = 20, h = 50, d = 47 cm, C20, Mk = 100 kN·m → Md = 140 kN·m; As = 8,10 cm².
    Pela borda: medidas em m e Md = 140 kN·m. Bastos, 4º exemplo (p. 31): As = 8,00 cm² a 0,46 m, C20 → Mk admissível
    = 96,50 kN·m (MRd = 1,4 × 96,50 = 135,1 kN·m). Negativo: Md = −210 kN·m em 22/60, d′ = 5 cm (p. 28) → As = 9,95."""
    r = fx.dimensionar_md(0.20, 0.50, 0.03, 20, 140.0)
    assert r.md_knm == pytest.approx(140.0) and r.as_calc == pytest.approx(8.10, abs=0.005)
    v = fx.verificar_m(0.20, 0.50, [(8.00, 0.46)], 20)
    assert v.mrd_knm == pytest.approx(1.4 * 96.50, rel=0.001)
    neg = fx.dimensionar_md(0.22, 0.60, 0.05, 25, -210.0)
    assert not neg.positivo and neg.as_calc == pytest.approx(9.95, abs=0.005)


@pytest.mark.parametrize("b, h, d, area, fck", [
    (0.20, 0.50, 0.46, 8.00, 20),      # Bastos p. 31, domínio 3
    (0.20, 0.40, 0.36, 9.45, 25),      # Bastos p. 32
    (0.20, 0.60, 0.55, 12.00, 40),     # domínio 2
])
def test_segundo_calculo_pelo_nucleo_de_secao(b, h, d, area, fck):
    """MRd do motor (bloco retangular) contra o MRd do núcleo (parábola-retângulo), seção com duas barras de mesma
    área total no nível d, momento que traciona embaixo: no núcleo, β = π/2 dá Mx > 0 com o topo comprimido (barras
    em y = h/2 − d < 0)."""
    v = fx.verificar_m(b, h, [(area, d)], fck)
    phi = math.sqrt(area / 2 * 400 / math.pi)          # mm, duas barras com a área dada
    barras = [Barra(-0.05, h / 2 - d, phi), Barra(0.05, h / 2 - d, phi)]
    secao = SecaoConcreto.retangular(Concreto(fck), b, h, barras)
    m_nucleo = elu.momento_resistente(secao, 0.0, math.pi / 2).mx
    assert m_nucleo == pytest.approx(v.mrd_knm, rel=0.015)
