"""Fechamento do CT-D4 (05/12/2026, rodada R4h): furo junto do pilar na laje lisa não é borda livre.

Caso: Piso 1 do edifício de teste com as medidas do roteiro (`tools/edificio_teste_tqs.py --roteiro`): laje lisa de
20 cm, P8 30 × 30 em (10; 5) e furo de 0,20 × 0,20 com a borda a 0,30 m da face direita (x 10,45 a 10,65, y 4,90 a 5,10).

Antes, o ponto a 2d da face direita caía dentro do furo e o seletor de posição dava «borda_direita» (u de borda,
τSd 2,4× o do P7). Pela NBR 6118:2023, 19.5.2 (abertura a menos de 8d do contorno C), o pilar continua interno e sai
do C′ o trecho entre as duas retas que passam pelo centro do pilar e tangenciam o furo.

Conta à mão (cm), d = (16,2 + 15,2)/2 = 15,7 (as alturas úteis da própria entrada):
- C′ a 2d = 31,4 da face: u = 4·30 + 2π·31,4 = 120 + 197,29 = 317,29 (o mesmo do P7 e do P9, sem furo);
- as tangentes pelo centro do pilar tocam os cantos próximos do furo, (45; ±10): ângulo = atan(10/45) = 12,53°;
- o trecho reto direito do C′ fica em x = 15 + 31,4 = 46,4; as retas o cortam em y = ±46,4·tan 12,53° = ±10,31;
- trecho descontado = 20,63; u(C′) do P8 = 317,29 − 20,63 = 296,66 cm.
"""
import math

import pytest

from estructo.puncao import do_modelo as dm
from tools.edificio_teste_tqs import projeto_teste


@pytest.fixture(scope="module")
def puncao_piso1():
    proj = projeto_teste(parte2=True, parte3=True, blocos_trelicada=True, roteiro=True)
    ed = proj.edificios[0]
    p1 = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    res, _avisos = dm.processar_pavimento(proj, ed, p1.id)
    return {r.nome: r for r in res}


def test_p8_com_furo_segue_interno_com_o_trecho_descontado(puncao_piso1):
    p7, p8 = puncao_piso1["P7"], puncao_piso1["P8"]
    assert p8.posicao == "interno" and len(p8.entrada.furos) == 1
    d = (p8.entrada.laje.dx + p8.entrada.laje.dy) / 2.0
    assert d == pytest.approx(15.7)
    u_cheio = 4 * 30 + 2 * math.pi * 2 * d
    x = 15 + 2 * d
    u_furo = u_cheio - 2 * x * (10 / 45)
    assert p7.resultado.c1.u == pytest.approx(u_cheio, abs=0.01)
    assert p8.resultado.c1.u == pytest.approx(u_furo, abs=0.05)
    assert p8.resultado.c1.u == pytest.approx(296.66, abs=0.05)
