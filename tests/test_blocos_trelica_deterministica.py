"""Treliça elástica do bloco resolvida pelo mínimo exato (24/11/2026).

No Windows o SLSQP parava antes do mínimo («Positive directional derivative for linesearch») e o resultado dependia do
ponto de partida: o bloco simétrico de 4 estacas saía com tirantes de 398,8 a 410,2 kN. O programa quadrático passa a
ser resolvido pela distância mínima (Lawson e Hanson, 1974, cap. 23), que não depende do ponto de partida."""
import numpy as np
import pytest
from scipy.optimize import minimize

from estructo.fundacoes.blocos import bielas as bl


def _bloco_4_estacas():
    from estructo.fundacoes.blocos import calculo as cl
    from estructo.fundacoes.blocos.cargas import ELU, Combinacao
    from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
    est = tuple(Estaca(f"E{i}", x, y, 0.40) for i, (x, y) in
                enumerate([(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)], 1))
    b = Bloco("B1", ((-0.95, -0.95), (0.95, -0.95), (0.95, 0.95), (-0.95, 0.95)), 0.80, est,
              (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.40, 0.40)),), embutimento=0.05)
    comb = [Combinacao("U1", ELU, (), Carregamento("U1", {"P1": Esforcos(N=2000.0)}, com_peso_proprio=False), False)]
    return cl.calcular_bloco(b, comb)


def _tirantes(r):
    return [x.forca for x in r.combinacoes[0].trelica.barras if x.barra.tipo == "tirante"]


def test_programa_quadratico_igual_a_solucao_de_referencia():
    """Oráculo independente: o mínimo por pontos interiores (trust-constr) de problemas aleatórios com a mesma forma."""
    rng = np.random.default_rng(7)
    for _ in range(5):
        n, m = 8, 16
        M = rng.standard_normal((n, n))
        H, g = M @ M.T + n * np.eye(n), 300.0 * rng.standard_normal(n)
        A, lim = rng.standard_normal((m, n)), 50.0 * rng.random(m)
        y = bl._qp_por_distancia_minima(H, g, A, lim)
        ref = minimize(lambda v: 0.5 * v @ H @ v + g @ v, np.zeros(n), jac=lambda v: H @ v + g, hess=lambda v: H,
                       method="trust-constr",
                       constraints=[{"type": "ineq", "fun": lambda v: lim - A @ v, "jac": lambda v: -A}],
                       options={"gtol": 1e-12, "xtol": 1e-14, "maxiter": 5000}).x
        assert (A @ y - lim).max() < 1e-8 * (1 + np.abs(lim).max())
        assert y == pytest.approx(ref, abs=1e-5 * (1 + np.abs(ref).max()))


def test_bloco_simetrico_com_tirantes_iguais_e_independente_do_ponto_de_partida(monkeypatch):
    """Bloco simétrico de 4 estacas: os quatro tirantes iguais, com qualquer ponto viável de partida (o linprog que
    dá o ponto de partida troca de vértice conforme a plataforma)."""
    base = _tirantes(_bloco_4_estacas())
    assert max(base) - min(base) < 1e-6 * max(base)
    original = bl.linprog
    for semente in (1, 2, 3):
        rng = np.random.default_rng(semente)

        def outro_vertice(c, **k):
            k["bounds"] = [(-1e4, 1e4)] * len(c)
            return original(rng.standard_normal(len(c)), **k)
        monkeypatch.setattr(bl, "linprog", outro_vertice)
        assert _tirantes(_bloco_4_estacas()) == pytest.approx(base, rel=1e-9)
        monkeypatch.setattr(bl, "linprog", original)
