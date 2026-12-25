"""Fechamento do CT-D4 (05/12/2026, rodada R4h): furo junto do pilar na laje lisa não é borda livre.

Caso: Piso 1 do edifício de teste com as medidas do roteiro (`tools/edificio_teste_tqs.py --roteiro`): laje lisa de
20 cm, P8 30 × 30 em (10; 5) e furo de 0,20 × 0,20 com a borda a 0,30 m da face direita (x 10,45 a 10,65, y 4,90 a 5,10).

Antes, o ponto a 2d da face direita caía dentro do furo e o seletor de posição dava «borda_direita» (u de borda,
τSd 2,4× o do P7). Pela NBR 6118:2023, 19.5.2 (abertura a menos de 8d do contorno C), o pilar continua interno e sai
do C′ o trecho entre as duas retas que passam pelo centro do pilar e tangenciam o furo.

Conta à mão (cm). Desde a L.7c4 (furo na maciça, D-508) a laje com o furo é armada, e a punção tira ρ e d das barras
de cima que passam sobre o pilar (L.7c2, D-495), não mais da mínima com o d de projeto. As alturas úteis da própria
entrada do P8 são dx = 15,9 e dy = 14,3, e d = (15,9 + 14,3)/2 = 15,1 (oráculo refeito com o ok do Eng. Rodrigo,
06/12/2026):
- C′ a 2d = 30,2 da face: u = 4·30 + 2π·30,2 = 120 + 189,75 = 309,75 (o mesmo do P9, sem furo e com as mesmas
  alturas úteis);
- as tangentes pelo centro do pilar tocam os cantos próximos do furo, (45; ±10): ângulo = atan(10/45) = 12,53°;
- o trecho reto direito do C′ fica em x = 15 + 30,2 = 45,2; as retas o cortam em y = ±45,2·tan 12,53° = ±10,04;
- trecho descontado = 20,09; u(C′) do P8 = 309,75 − 20,09 = 289,66 cm.
(Antes da L.7c4: d = (16,2 + 15,2)/2 = 15,7 e u = 317,29 − 20,63 = 296,66, a mesma conta com outras alturas úteis.)
"""
import math

import pytest

from estructo.puncao import do_modelo as dm
from tools.edificio_teste_tqs import projeto_teste

# D-2324: os oráculos daqui foram escritos com a carga da laje pela largura tributária (D-59)
pytestmark = pytest.mark.usefixtures("lajes_materiais_classe_antes_d2430", "fundacoes_materiais_classe_antes_d2430", "carga_laje_tributaria_antes_d2324",
                                      "puncao_altura_util_camadas")


@pytest.fixture(scope="module")
def puncao_piso1():
    proj = projeto_teste(parte2=True, parte3=True, blocos_trelicada=True, roteiro=True)
    ed = proj.edificios[0]
    p1 = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    res, _avisos = dm.processar_pavimento(proj, ed, p1.id)
    return {r.nome: r for r in res}


def test_p8_com_furo_segue_interno_com_o_trecho_descontado(puncao_piso1):
    p8, p9 = puncao_piso1["P8"], puncao_piso1["P9"]
    assert p8.posicao == "interno" and len(p8.entrada.furos) == 1
    assert (p8.entrada.laje.dx, p8.entrada.laje.dy) == pytest.approx((15.9, 14.3))
    d = (p8.entrada.laje.dx + p8.entrada.laje.dy) / 2.0
    assert d == pytest.approx(15.1)
    u_cheio = 4 * 30 + 2 * math.pi * 2 * d
    x = 15 + 2 * d
    u_furo = u_cheio - 2 * x * (10 / 45)
    assert (p9.entrada.laje.dx, p9.entrada.laje.dy) == pytest.approx((15.9, 14.3))
    assert p9.resultado.c1.u == pytest.approx(u_cheio, abs=0.01)          # 309,75
    assert p8.resultado.c1.u == pytest.approx(u_furo, abs=0.05)
    assert p8.resultado.c1.u == pytest.approx(289.66, abs=0.05)
