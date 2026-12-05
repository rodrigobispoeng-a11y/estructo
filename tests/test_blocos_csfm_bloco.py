"""Q.5h3: CSFM 2D no bloco de 2 estacas (`csfm_bloco`) e a linha do quadro de armaduras (`comparacao.armadura_csfm`).

Oráculo independente: a faixa da análise limite (teoremas estático e cinemático da plasticidade, Nielsen e Hoang,
*Limit Analysis and Concrete Plasticity*, 3ª ed., 2011, cap. 1 e 5). Bloco do teste: 2 estacas Ø40 a ±0,60 m, bloco
2,00 × 0,70 × 0,80 m, pilar 30 × 30 centrado, C25, CA-50, d' = 0,0625 m (d = 0,7375 m), tirante de 4 cm².
- Limite inferior (treliça de Blévot, biela no centro da estaca e a ap/4 do eixo, tirante em fyd, banzo comprimido
  em fcd = 0,85·25/1,4 = 15,179 MPa): T = 4·43,478 = 173,91 kN; x = 173,91/(0,70·15 179) = 0,016368 m;
  z = 0,7375 − 0,016368/2 = 0,729316 m; a = 0,60 − 0,30/4 = 0,525 m; P = 2·T·z/a = 2·173,91·0,729316/0,525 = 483,2 kN.
- Limite superior (o tirante no máximo em ftd = 540/1,15 = 469,57 MPa; braço no máximo d; a biela não chega mais
  perto do pilar que a borda interna da estaca: a ≥ 0,60 − 0,20 − 0,15 = 0,25 m): T = 4·46,957 = 187,83 kN;
  P = 2·187,83·0,7375/0,25 = 1 108,2 kN.
O banzo do limite inferior fica em 0,85·fcd sem as reduções do CSFM (ηfc, kc2); não pesa aqui (x = 1,6 cm, tensões
nos nós de 5,4 MPa no pilar e 1,9 MPa na estaca). A carga última do CSFM tem de cair nessa faixa; o valor medido (≈ 840 a 890 kN, malhas de 0,05 a 0,10 m) fica no
registro de progresso, não no teste."""
from __future__ import annotations

import pytest

from estructo.fundacoes.blocos import comparacao as cmp
from estructo.fundacoes.blocos import csfm_bloco as cb
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo

D_LINHA = 0.0625


def _bloco(pilar=(0.0, 0.0), secao=retangulo(0.3, 0.3), estacas=((-0.6, 0.0), (0.6, 0.0)), altura=0.8):
    xs = [e[0] for e in estacas]
    ys = [e[1] for e in estacas]
    if ys[0] == ys[1]:
        cont = ((-1.0, -0.35), (1.0, -0.35), (1.0, 0.35), (-1.0, 0.35))
    else:
        cont = ((-0.35, -1.0), (0.35, -1.0), (0.35, 1.0), (-0.35, 1.0))
    return Bloco("B", cont, altura, tuple(Estaca(f"E{k}", x, y, 0.4) for k, (x, y) in enumerate(zip(xs, ys))),
                 (PilarNoBloco("P1", pilar[0], pilar[1], secao),), fck=25.0, cobrimento=0.05)


def _carga(N, My=0.0):
    return Carregamento("ELU", {"P1": Esforcos(N=N, My=My)}, com_peso_proprio=False)


def test_secao_pelo_eixo_das_estacas():
    s = cb.secao(_bloco(), D_LINHA)
    assert (s.eixo, s.s_min, s.s_max, s.espessura, s.estacas, s.pilar) == ("x", -1.0, 1.0, 0.7, (-0.6, 0.6),
                                                                          (-0.15, 0.15))
    sy = cb.secao(_bloco(estacas=((0.0, -0.6), (0.0, 0.6))), D_LINHA)
    assert (sy.eixo, sy.espessura, sy.s_min, sy.s_max) == ("y", 0.7, -1.0, 1.0)


def test_carga_ultima_na_faixa_da_analise_limite():
    T, fcd = 4.0 * 50.0 / 1.15, 0.85 * 25.0 / 1.4 * 1000.0
    x = T / (0.70 * fcd)
    inferior = 2 * T * (0.7375 - x / 2) / 0.525
    superior = 2 * (4.0 * 54.0 / 1.15) * 0.7375 / 0.25
    assert inferior == pytest.approx(483.2, abs=0.1)
    assert superior == pytest.approx(1108.2, abs=0.1)
    r = cb.carga_ultima(cb.secao(_bloco(), D_LINHA), 4e-4, 25.0, 500.0, 0.08)
    assert r.resultado.colapso()                                         # passou do pico ou critério (3.6.7)
    assert inferior < r.Pu < superior
    assert max(r.resultado.sigma_barras) >= 500 / 1.15 * 0.99             # o tirante escoa no colapso


def test_as_necessaria_e_a_menor_que_passa_nd():
    sec = cb.secao(_bloco(), D_LINHA)
    r = cb.as_necessaria(sec, 1000.0, 25.0, 500.0, 0.08)
    assert r.Pu >= 1000.0
    assert cb.carga_ultima(sec, r.As * (1 - 1.5 * cb.TOL_AS), 25.0, 500.0, 0.08).Pu < 1000.0


def test_concreto_governa_sem_as():
    r = cb.as_necessaria(cb.secao(_bloco(altura=0.4), 0.0625), 20000.0, 25.0, 500.0, 0.08)
    assert r.As is None and r.Pu < 20000.0


@pytest.mark.parametrize("bloco, trecho", [
    (Bloco("B", ((-1, -1), (1, -1), (1, 1), (-1, 1)), 0.8, (Estaca("E1", -0.6, 0, 0.4), Estaca("E2", 0.6, 0, 0.4),
                                                            Estaca("E3", 0, 0.6, 0.4)),
           (PilarNoBloco("P1", 0, 0, retangulo(0.3, 0.3)),)), "2 estacas"),
    (_bloco(estacas=((-0.6, -0.1), (0.6, 0.1))), "fora de x e de y"),
])
def test_fora_do_dominio(bloco, trecho):
    r = cmp.armadura_csfm(bloco, _carga(1000.0), d_linha=D_LINHA)
    assert r.as_x is None and r.as_y is None and trecho in r.motivo


def test_linha_do_quadro_com_lambda_do_b1():
    """A linha mostra a As e, nas notas, o λu com a As do B1; com a As do próprio CSFM, λu ≥ 1."""
    b = _bloco()
    b1 = cmp.armadura_blevot(b, _carga(1000.0), d_linha=D_LINHA)
    r = cmp.armadura_csfm(b, _carga(1000.0), d_linha=D_LINHA, h_malha=0.08, referencias=(b1,))
    assert r.as_x is not None and r.as_y is None
    assert any(n.startswith("λu com a As do B1") for n in r.notas)
    lam = float(next(n for n in r.notas if n.startswith("λu")).split("= ")[1].replace(",", "."))
    assert lam > 1.0                                                     # a As do B1 é maior que a do CSFM
    pu = cb.carga_ultima(cb.secao(b, D_LINHA), 1e-4 * r.as_x, 25.0, 500.0, 0.08).Pu
    assert pu >= 1000.0


def test_pilar_excentrico_e_momento():
    """Pilar fora do centro entra pela projeção (sem FEq); momento no plano da seção usa a FEq = 2·Rmáx (D-702)."""
    exc = cmp.armadura_csfm(_bloco(pilar=(0.2, 0.0)), _carga(800.0), d_linha=D_LINHA, h_malha=0.1)
    assert exc.as_x is not None and not any("FEq" in n for n in exc.notas)
    mom = cmp.armadura_csfm(_bloco(), _carga(800.0, My=100.0), d_linha=D_LINHA, h_malha=0.1)
    assert mom.as_x is not None and any("FEq" in n for n in mom.notas)
    sem = cmp.armadura_csfm(_bloco(), _carga(800.0), d_linha=D_LINHA, h_malha=0.1)
    assert mom.as_x > sem.as_x


def test_grade_une_chaves_quase_coincidentes():
    """Q.5h6c: chaves a menos de h/4 viram uma só, no ponto médio (a fatia de 2 mm entre o canto cortado do bloco de
    Miguel 2000, a 0,173 m, e a face do pilar, a 0,175 m, travava o Newton): 0,174 m. As bordas ficam sempre."""
    xs = cb._grade([-0.5, 0.173, 0.175, 0.498, 0.5], 0.1)
    assert min(abs(xs - 0.174)) < 1e-12 and min(abs(xs - 0.175)) > 1e-4
    assert xs[0] == -0.5 and xs[-1] == 0.5 and min(abs(xs - 0.498)) > 1e-3
    assert min(xs[1:] - xs[:-1]) > 0.1 / 4 - 1e-12
