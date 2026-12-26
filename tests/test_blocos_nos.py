"""Q.5f: nós (22.3.2) e ancoragem (9.4, 22.7.4.1.1) da treliça B3. Oráculo: conta à mão em cada teste."""
import math

import pytest

from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos import nos as vn
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo


def bloco_quatro():
    a = 0.75
    est = tuple(Estaca(f"E{i}", x, y, 0.4) for i, (x, y) in enumerate(((-a, -a), (a, -a), (a, a), (-a, a)), 1))
    return Bloco("B", ((-1.25, -1.25), (1.25, -1.25), (1.25, 1.25), (-1.25, 1.25)), 1.1, est,
                 (PilarNoBloco("P1", 0, 0, retangulo(0.4, 0.4)),), embutimento=0.05)


@pytest.mark.parametrize("solucao", ["elástica", "mínimo aço"])
def test_quatro_estacas_a_mao(solucao):
    """Bloco simétrico de Blévot: e = 1,5, ap = 0,4, d = 1,0 (h = 1,1, d' = 0,1, β = 1), Nd = 2000, fck 25.
    tg θ = d/(e·√2/2 − ap·√2/4) = 1/(1,060660 − 0,141421) = 1,087857; sen²θ = tg²/(1 + tg²) = 0,542013.
    Nó do pilar (quarto 0,2 × 0,2): biela σ = Nd/(Ap·sen²θ) = 2000/(0,16·0,542013) = 23 062 kPa; contato 500/0,04 =
    12 500; sem tirante → CCC, fcd1 = 0,85·0,9·17 857,1 = 13 660,7; taxa 1,688.
    Nó da estaca (Ae = π·0,2² = 0,125664): biela σ = Nd/(4·Ae·sen²θ) = 7341,0; contato 500/Ae = 3978,9; dois tirantes
    (lados) → CTT (D-240), fcd2 = 0,60·0,9·17 857,1 = 9642,9; taxa 0,7613.
    Ancoragem do tirante em E2: raio 0,2 + face a 1,25 − 0,75 = 0,5 − cobrimento 0,05 = 0,65 m; ℓb,nec (φ 20, CA-50,
    α = 1, As,calc/As,ef = 1) = 753,4 mm (teste da ancoragem) → 0,7534/0,65 = 1,159; com α = 0,7: 0,5274 → 0,811."""
    b = bloco_quatro()
    res = bt.calcular(b, Carregamento("C", {"P1": Esforcos(N=2000)}, com_peso_proprio=False), solucao=solucao,
                      beta=1.0, d_linha=0.1, tg_min=1.0)
    v = vn.verificar(res, b, no_pilar="quarto do pilar")      # a verificação por quarto do pilar (D-2074: opção)
    s2 = 1.087857 ** 2 / (1 + 1.087857 ** 2)
    fcd = 25 / 1.4 * 1000
    p = v.no("P1.1")
    assert (p.classe, p.sigma, p.limite) == ("CCC", pytest.approx(2000 / (0.16 * s2), rel=1e-5),
                                             pytest.approx(0.85 * 0.9 * fcd))
    assert p.taxa == pytest.approx(1.688, abs=1e-3) and not p.atende
    e = v.no("E2")
    assert (e.classe, e.limite) == ("CTT", pytest.approx(0.6 * 0.9 * fcd))
    assert e.sigma == pytest.approx(2000 / (4 * math.pi * 0.04 * s2), rel=1e-5)
    assert e.taxa == pytest.approx(0.7613, abs=1e-4)
    anc = [c for c in v.ancoragens if c.no == "E2"]
    assert len(anc) == 2 and all(c.lb_disp == pytest.approx(0.65) for c in anc)
    assert all(c.taxa == pytest.approx(0.7534 / 0.65, abs=1e-3) for c in anc)
    assert all(c.taxa == pytest.approx(0.7 * 0.7534 / 0.65, abs=1e-3)
               for c in vn.verificar(res, b, alfa=0.7, no_pilar="quarto do pilar").ancoragens)
    assert any("D-240" in a for a in v.avisos)


def test_arranque_e_suspensao():
    """Bloco de 2 estacas do teste do Q.5d (h = 0,8, d' = 0,1, cabeça no fundo, cobrimento 0,05): arranque com
    0,8 − 0,1 = 0,70 m disponível e φ 20 (ℓb,nec 0,7534 → 1,076); suspensão com 0,8 − 0 − 0,05 = 0,75 m e φ 16:
    ℓb = 16/4·434,78/2,8856 = 602,7 mm → 0,6027/0,75 = 0,804. O nó de suspensão no topo tem um tirante (a suspensão)
    e o nó da estaca tracionada, a suspensão e o tirante inferior → CTT."""
    est = (Estaca("E1", -0.6, 0, 0.4), Estaca("E2", 0.6, 0, 0.4))
    b = Bloco("B", ((-1, -0.4), (1, -0.4), (1, 0.4), (-1, 0.4)), 0.8, est,
              (PilarNoBloco("P1", 0, 0, retangulo(0.4, 0.4)),))
    res = bt.calcular(b, Carregamento("C", {"P1": Esforcos(N=400, My=300)}, com_peso_proprio=False),
                      beta=1.0, d_linha=0.1)
    v = vn.verificar(res, b)
    arr = [c for c in v.ancoragens if c.barra.startswith("arranque")]
    sus = [c for c in v.ancoragens if c.barra.startswith("suspensao")]
    assert arr and all(c.lb_disp == pytest.approx(0.70) and c.taxa == pytest.approx(0.7534 / 0.70, abs=1e-3)
                       for c in arr)
    assert len(sus) == 1 and sus[0].lb_disp == pytest.approx(0.75)
    assert sus[0].lb_nec == pytest.approx(0.7 * 0.6027, abs=1e-4)
    assert v.no("E1").classe == "CTT"
    assert any("D-204" in a for a in v.avisos)


def test_distancia_ate_face():
    q = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    assert vn.distancia_ate_face(q, (0.5, 0.0), (1, 0)) == pytest.approx(0.5)
    r = math.sqrt(0.5)
    assert vn.distancia_ate_face(q, (0.0, 0.0), (r, r)) == pytest.approx(math.sqrt(2))
