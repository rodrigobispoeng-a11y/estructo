"""D-3019 (VI.11b2c11, 25/12/2026): a envoltória de momento mínimo leva a 2ª ordem mesmo na combinação que a dispensa.

Oráculo: PARTEPL.LST do P17 da OBRA-7 (TQS Pilar, só no material privado), lance 9: seção 20 × 160, C40, ℓe = 3,24 m, λ = 56,1. Nas
36 combinações λ1 vai de 65,9 a 70,2 (2ª ordem dispensada), e mesmo assim os carregamentos «COMB (0)», com o maior Nd (690,0 tf),
têm Md = 2531,9 tf·cm em torno da menor dimensão e 4346,9 na outra (só o mínimo, λ = 7). Nos 42 lances do P1 e do P17 é igual.

À mão, pela rigidez κ (NBR 6118:2023, 15.8.3.3.3), com αb = 1 e M1d,mín = Nd·(0,015 + 0,03·0,20) = Nd·0,0210 m:
κ/ν = 32·(1 + 5·e/h) e e = 0,0210/(1 − λ²/(120·κ/ν)); λ = 3,24·√12/0,20 = 56,12 → λ²/120 = 26,24.
e = 0,0367: κ/ν = 32·(1 + 5·0,0367/0,20) = 61,36; 1 − 26,24/61,36 = 0,5724; 0,0210/0,5724 = 0,0367 (TQS: 2531,9/690,0 = 3,669 cm).
Na maior dimensão, 0,015 + 0,03·1,60 = 0,0630 (4346,9/690,0 = 6,30 cm)."""
import pytest

from estructo import criterios as cr
from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
from estructo.pilares.contrato import EsforcoPilar, LancePilar
from estructo.pilares.obliqua import METODO_KAPPA_ITERATIVO
from estructo.pilares.opcoes import OpcoesPilar, opcoes_dos_criterios
from estructo.pilares.secoes_lance import ENVOLTORIA_MINIMA, INTERMEDIARIA, analisar_lance_pilar_padrao

N = 6766.6          # 690,0 tf


def _minima(ligado, le=3.24, m=170.0):
    """Curvatura dupla com |M| = m acima do mínimo (142,1 kN·m com 6766,6 kN): αb = 0,40, λ1 ≥ 62,5 (dispensada)."""
    sec = SecaoConcreto.retangular(Concreto(40), 0.20, 1.60,
                                   [Barra(x, y, 16.0) for x in (-0.06, 0.06) for y in (-0.76, -0.25, 0.25, 0.76)])
    lance = LancePilar("L9", le, 0.0, le, le, sec)
    es = [EsforcoPilar("P17", "L9", "topo", le, "C1", N=N, Mx=0.0, My=m),
          EsforcoPilar("P17", "L9", "base", 0.0, "C1", N=N, Mx=0.0, My=-m)]
    kw = {"envoltoria_com_2a_ordem": True} if ligado else {}
    secoes = analisar_lance_pilar_padrao(lance, es, 0.0, metodo=METODO_KAPPA_ITERATIVO, verificar=False, minimo_so_envoltoria=True,
                                         intermediaria_alfa_b=True, n_pontos_envoltoria=8, **kw)[0]
    meio = next(s for s in secoes if s.estacao == INTERMEDIARIA)
    env = [s for s in secoes if s.estacao == ENVOLTORIA_MINIMA]
    return meio, max(abs(s.my) for s in env) / N, max(abs(s.mx) for s in env) / N


def test_envoltoria_com_a_2a_ordem_na_combinacao_que_a_dispensa():
    meio, menor, maior = _minima(True)
    assert meio.direcoes[1].esbeltez.dispensa                        # a combinação segue sem a 2ª ordem
    assert abs(meio.my) == pytest.approx(0.40 * 170.0, rel=1e-6)
    assert menor == pytest.approx(0.0367, abs=1e-4)                  # TQS: 3,669 cm
    assert maior == pytest.approx(0.0630, abs=1e-6)                  # λ = 7: só o mínimo


def test_sem_o_criterio_a_envoltoria_perde_a_2a_ordem():
    assert _minima(False)[1] == pytest.approx(0.0210, abs=1e-6)


def test_na_combinacao_que_nao_dispensa_nada_muda():
    assert _minima(True, m=20.0)[1:] == pytest.approx(_minima(False, m=20.0)[1:]) and _minima(True, m=20.0)[1] > 0.036


def test_lance_curto_fica_com_o_minimo_de_1a_ordem():
    """ℓe = 1,90 m: λ = 32,9 < 35, o menor λ1 da 15.8.2."""
    assert _minima(True, le=1.90)[1] == pytest.approx(0.0210, abs=1e-6)


def test_criterio_padrao_e_opcoes():
    assert cr.POR_CHAVE["pilares_envoltoria_minima_2a_ordem"].padrao is True
    assert opcoes_dos_criterios().kw_lance()["envoltoria_com_2a_ordem"] is True
    assert "envoltoria_com_2a_ordem" not in OpcoesPilar().kw_lance()
