"""D-2190 (12/12/2026): o apoio escolhido para a viga não pode depender da ordem de chegada nem do PYTHONHASHSEED.

Achado da OBRA-3 R02 (03-COBERTURA, V313): três rodadas do mesmo global, com o mesmo código, deram a seção do apoio
como «Apoio P108» (T, bf 97 cm, As,mín 2,82 cm²) numa e «Apoio P801» (retangular, bf 14, As,mín 1,06 cm²) noutra. O
P108 e o P801 ocupam o mesmo trecho do eixo: `vaos_da_viga` dava os vãos ao primeiro, o outro sobrava sem vão vizinho
(mesa None, retangular) e `secoes_flexao` montava as seções a partir de um CONJUNTO de apoios ordenado só por s0, cuja
ordem no empate vem do hash dos nomes.

Oráculos (sem livro: a propriedade é a própria igualdade, mais a regra já validada da mesa no apoio):
1. o mesmo eixo com os pilares em qualquer ordem dá os mesmos apoios, um só no trecho comum (o P108: pilar antes de
   viga e nome em ordem natural, P108 < P801), com aviso;
2. viga contínua de dois vãos de 6,00 m (20 × 50, mesa de 40 cm de cada lado, hf = 10 cm): a seção do apoio do meio é a
   T da mesa dos vãos vizinhos, bf = 20 + 40 + 40 = 100 cm (D-1631, `test_vigas_secao_t_vt1`), nunca a retangular
   de 20 cm, e há uma seção só nesse apoio;
3. o dimensionamento em processos com PYTHONHASHSEED 0 a 4 dá o mesmo texto das seções.
"""
from __future__ import annotations

import dataclasses
import os
import subprocess
import sys
from pathlib import Path

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas import entrada as en
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

RAIZ = Path(__file__).resolve().parents[1]
L = 6.0
Q = 40.0
PASSO = 1.0 / 32.0


def _quadrado(x: float, y: float, a: float = 0.10):
    return [(x - a, y - a), (x + a, y - a), (x + a, y + a), (x - a, y + a)]


def _pilares(ordem: str):
    lista = [("P1", _quadrado(0.0, 0.0)), ("P108", _quadrado(L, 0.0)), ("P801", _quadrado(L, 0.0)),
             ("P3", _quadrado(2 * L, 0.0))]
    return list(reversed(lista)) if ordem == "inversa" else lista


def _entrada(ordem: str = "direta"):
    ent = en.montar_entrada("v", "V313", 0.20, 0.50, [(0.0, 0.0), (2 * L, 0.0)], _pilares(ordem))
    return dataclasses.replace(ent, mesas=((-0.1, 2 * L + 0.1, 0.40, 0.10, 0.40, 0.10),))


def _esforco():
    """Contínua de dois vãos iguais com q: M(x) = 3qL/8·x − q·x²/2 no 1º vão, simétrico (Süssekind, vol. 2)."""
    xs = [i * PASSO for i in range(int(round(2 * L / PASSO)) + 1)]
    m = lambda x: 3 * Q * L / 8 * x - Q * x * x / 2 if x <= L else 3 * Q * L / 8 * (2 * L - x) - Q * (2 * L - x) ** 2 / 2
    v = lambda x: 3 * Q * L / 8 - Q * x if x <= L else -(3 * Q * L / 8 - Q * (2 * L - x))
    diag = DiagramaViga("ELU1", ELU, tuple(xs), tuple(m(x) for x in xs), tuple(v(x) for x in xs))
    return EsforcoViga("v", DIGITADO, (diag,))


def test_apoios_coincidentes_viram_um_so_em_qualquer_ordem():
    a, b = _entrada("direta"), _entrada("inversa")
    assert [x.nome for x in a.apoios] == [x.nome for x in b.apoios] == ["P1", "P108", "P3"]
    assert a.apoios == b.apoios and a.vaos == b.vaos
    assert any("P801" in t and "P108" in t and "D-2190" in t for t in a.avisos)


def test_continua_vale_se_qualquer_um_continua():
    ap, av = en.unir_coincidentes([en.ApoioViga("P801", en.PILAR, 5.9, 6.1, continua=True),
                                   en.ApoioViga("P108", en.PILAR, 5.9, 6.1)])
    assert [(x.nome, x.continua) for x in ap] == [("P108", True)] and len(av) == 1
    # faces diferentes não são o mesmo apoio
    ap, av = en.unir_coincidentes([en.ApoioViga("P9", en.PILAR, 5.9, 6.1), en.ApoioViga("P10", en.PILAR, 5.9, 6.3)])
    assert [x.nome for x in ap] == ["P9", "P10"] and av == []


def test_secao_do_apoio_e_a_t_dos_vaos_vizinhos():
    res = dm.dimensionar_viga(_entrada(), _esforco(), dm.ParametrosViga(fck=25.0))
    apoios = [s for s in res.flexao if s.rotulo.startswith("Apoio")]
    assert [s.rotulo for s in apoios] == ["Apoio P108"]
    assert apoios[0].md == pytest.approx(-Q * L * L / 8, rel=2e-2)           # −qL²/8 = −180 kN·m no meio
    assert apoios[0].resultado.sec.bf == pytest.approx(100.0)               # T: 20 + 40 + 40 cm (D-1631)


_ROTEIRO = r"""
import sys
sys.path[:0] = [{raiz!r}, {testes!r}]
from estructo.vigas import dimensionamento as dm
from test_vigas_apoio_coincidente_d2190 import _entrada, _esforco
res = dm.dimensionar_viga(_entrada(), _esforco(), dm.ParametrosViga(fck=25.0))
print(repr([(s.rotulo, round(s.s, 9), round(s.md, 9), s.resultado.sec.bf, round(s.resultado.as_calc, 9))
            for s in res.flexao]))
"""


def test_mesmo_resultado_com_hashseed_diferente():
    roteiro = _ROTEIRO.format(raiz=str(RAIZ), testes=str(RAIZ / "tests"))
    saidas = set()
    for semente in "01234":
        env = {**os.environ, "PYTHONHASHSEED": semente}
        p = subprocess.run([sys.executable, "-c", roteiro], capture_output=True, text=True, env=env, cwd=RAIZ,
                           timeout=300)
        assert p.returncode == 0, p.stderr[-3000:]
        saidas.add(p.stdout)
    assert len(saidas) == 1 and "Apoio P108" in saidas.pop()
