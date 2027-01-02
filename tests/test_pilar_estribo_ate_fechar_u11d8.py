"""U.11d8 (D-4538) — estribo automático do pilar repetido até o φt não mudar com a bitola longitudinal.

Oráculo, à mão, pela tabela do escritório (D-2062: φℓ até 10 pede φ5; até 20, φ6,3; 22 e 25, φ8; acima, φ10), que aqui é mais exigente
que a 18.4.3 (φt ≥ φℓ/4): o par adotado fecha quando o φt é pelo menos o que a tabela dá para a maior φℓ do arranjo. Os esforços foram
escolhidos para a barra trocar depois da segunda volta; antes estes lances saíam com «nenhuma bitola de estribo passa».
"""
import math
from types import SimpleNamespace

import pytest

from estructo.pilares.arranjos import SemArranjo
from estructo.pilares.calculadora import DadosPilar, _repetir_ate_fechar, calcular
from estructo.pilares.opcoes import opcoes_dos_criterios


def lance(forma, b, h, n, m, t, **kw):
    return calcular(DadosPilar(**{"forma": forma, "b": b, "h": h, "esp_x": 0.20, "esp_y": 0.20, "le_x": 3.0, "le_y": 3.0, "n": n,
                                  "mx_topo": -m, "mx_base": m, "my_topo": 0.2 * m, "my_base": 0.2 * m, "vx": 10.0, "vy": 40.0, "t": t,
                                  "estribo_mm": None, "opcoes": opcoes_dos_criterios(), **kw}))


def da_tabela(phi_l):
    return 5.0 if phi_l <= 10 else 6.3 if phi_l <= 20 else 8.0 if phi_l <= 25 else 10.0


CASOS = [
    ("retangular", 0.30, 0.80, 2362.0, 620.0, 0.0),             # só a troca de φt: 6 φ 32, que pede φ10
    ("retangular", 0.25, 0.60, 964.26, 289.278, 15.0),          # a Asl de torção troca a barra
    ("circular", 0.60, 0.60, 1816.67, 647.98, 0.0),             # só a troca de φt
    ("L", 0.60, 0.80, 3000.0, 421.75, 0.0),                     # só a troca de φt: φ22, que pede φ8
    ("L", 0.60, 0.80, 1500.0, 300.0, 20.0),                     # a Asl de torção troca a barra
]


@pytest.mark.parametrize("caso", CASOS, ids=["retangular", "retangular com torção", "circular", "L", "L com torção"])
def test_o_par_de_bitolas_fecha(caso):
    r = lance(*caso)
    t, arr = r.transversal, r.escolha.arranjo
    assert t.phi_t is not None and r.ok and not r.pendencias
    assert t.phi_t == da_tabela(arr.bitola_max_mm)
    # 18.4.3: φt ≥ φℓ/4; s ≤ 200 mm, menor dimensão e 12φℓ (CA-50)
    assert t.phi_t >= arr.bitola_max_mm / 4.0
    menor = 0.20 if caso[0] == "L" else min(caso[1], caso[2])
    assert t.s <= min(200.0, menor * 1000.0, 12.0 * arr.bitola_min_mm)
    assert r.estribo.phi_t_min <= t.phi_t


def test_o_resultado_e_o_do_lance_com_o_estribo_fixo():
    """Fechado o par, o lance é o mesmo que se calcula digitando esse φt: o arranjo foi verificado com o d do estribo adotado."""
    caso = CASOS[2]
    auto = lance(*caso)
    fixo = lance(*caso, estribo_mm=auto.transversal.phi_t)
    assert auto.escolha.arranjo == fixo.escolha.arranjo
    assert (auto.transversal.phi_t, auto.transversal.s) == (fixo.transversal.phi_t, fixo.transversal.s)
    d = 0.60 / math.sqrt(2.0) - (0.03 + (auto.transversal.phi_t + auto.escolha.arranjo.bitola_max_mm / 2.0) / 1000.0)   # D-305
    vrd2 = 0.27 * (1 - 30 / 250) * 30_000 / 1.4 * 0.60 / math.sqrt(2.0) * d
    assert auto.cortante_y.vrd2 == pytest.approx(vrd2, rel=1e-9)


def test_estribo_digitado_nao_sobe():
    """Com o φt digitado o programa não troca a bitola: o lance segue recusado."""
    r = lance(*CASOS[2], estribo_mm=8.0)
    assert r.transversal.phi_t is None and not r.ok


PEDE = {20.0: 6.3, 25.0: 8.0, 32.0: 10.0}


def _volta(barra_de, chamadas):
    """Volta fictícia: `barra_de[φt]` = a barra que a busca escolhe com esse φt (None = nenhum arranjo serve)."""
    def volta(phi_t, bitolas_t, *args):
        chamadas.append((phi_t, *args))
        if barra_de[phi_t] is None:
            raise SemArranjo("nenhum")

        def estribar(bitolas):
            return SimpleNamespace(phi_t=min((t for t in bitolas if t >= PEDE[barra_de[phi_t]]), default=None))
        return barra_de[phi_t], estribar(bitolas_t), estribar
    return volta


def test_sobe_mais_de_uma_volta_e_leva_os_argumentos():
    chamadas = []
    volta = _volta({6.3: 25.0, 8.0: 32.0, 10.0: 32.0}, chamadas)
    phi, (barra, trans, _) = _repetir_ate_fechar(volta, volta(6.3, (6.3,)), 6.3, (5.0, 6.3, 8.0, 10.0), "torção")
    assert (phi, barra, trans.phi_t) == (10.0, 32.0, 10.0)
    assert chamadas == [(6.3,), (8.0, "torção"), (10.0, "torção")]


def test_volta_que_passa_nao_se_repete():
    chamadas = []
    volta = _volta({8.0: 20.0}, chamadas)              # a barra afinou e pediria φ6,3: fica o φ8, que também serve
    feita = volta(8.0, (8.0,))
    assert _repetir_ate_fechar(volta, feita, 8.0, (5.0, 6.3, 8.0, 10.0)) == (8.0, feita) and len(chamadas) == 1


@pytest.mark.parametrize("barra_de, bitolas", [({8.0: 32.0}, (5.0, 6.3, 8.0)),                       # não há bitola maior
                                               ({8.0: 32.0, 10.0: None}, (5.0, 6.3, 8.0, 10.0))])    # nenhum arranjo com a maior
def test_sem_par_fica_o_lance_recusado(barra_de, bitolas):
    volta = _volta(barra_de, [])
    feita = volta(8.0, (8.0,))
    assert _repetir_ate_fechar(volta, feita, 8.0, bitolas) == (8.0, feita) and feita[1].phi_t is None
