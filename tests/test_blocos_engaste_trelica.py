"""Q.5d2b: treliça B3 com estacas de cabeça engastada (D-252): o momento da cabeça entra como binário de forças
verticais no nó da estaca.

Oráculo: cálculo manual.
- Braço interno pelo diagrama retangular, z = 4·S/A (resultantes nos centroides das meias seções): círculo D = 0,40
  → 4·0,40/(3π) = 0,169765 m; quadrado b = 0,30 com w normal a um lado → 4·(0,3³/8)/0,09 = 0,15 m; o mesmo quadrado
  com w na diagonal: meia seção = triângulo de base 0,3·√2 e altura 0,15·√2, área 0,045, centroide a 0,15·√2/3 =
  0,070711 → S = 0,0031820 → z = 4·0,0031820/0,09 = 0,141421.
- Bloco de 4 estacas engastadas de `test_blocos_engaste` (a = 0,6, k = 2·10⁵) com N = 1500, My = 200, Vx = 50: o R2
  dá em cada cabeça o momento do bloco na estaca M = (0; 6,056; 0) (o próprio teste do Q.3b2 confere a fórmula);
  o binário: F = 6,056/0,169765 = 35,67 kN, nós a ±z/2 = ±0,084883 do eixo em x (w = ẑ × m/|m|, m = −M = (0; −6,056;
  0) → w = +x̂), +F no lado +x. No nó tracionado do binário só chegam a suspensão (vertical) e barras da região nodal
  (horizontais, mesma cota): a suspensão vale F nas duas soluções.
"""
import math

import pytest

from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos import nos as vn
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, estaca_poligonal, retangulo
from estructo.fundacoes.blocos.reacoes import ForaDoDominio, rigido_6gl
from tests.test_blocos_engaste import _bloco

CARGA = Carregamento("C", {"P1": Esforcos(N=1500, My=200, Vx=50)}, com_peso_proprio=False)


def test_braco_interno():
    assert bt.braco_interno(Estaca("E", 0, 0, 0.40), (1.0, 0.0)) == pytest.approx(0.169765, abs=1e-6)
    q = estaca_poligonal("Q", 0, 0, retangulo(0.30, 0.30))
    assert bt.braco_interno(q, (1.0, 0.0)) == pytest.approx(0.15)
    r = 1 / math.sqrt(2)
    assert bt.braco_interno(q, (r, r)) == pytest.approx(0.141421, abs=1e-6)


@pytest.mark.parametrize("solucao", ["elástica", "mínimo aço"])
def test_binario_e_suspensao(solucao):
    b = _bloco(2.0e5)
    r = rigido_6gl(b, CARGA)
    M = r.estacas[0].momento[1]
    assert all(e.momento == pytest.approx((0.0, M, 0.0)) for e in r.estacas)
    z = 4 * 0.4 / (3 * math.pi)
    F = M / z
    res = bt.calcular(b, CARGA, solucao=solucao)
    nos = {n.id: n for n in res.modelo.nos}
    for e in b.estacas:
        mais, menos = nos[f"{e.id}.M+"], nos[f"{e.id}.M−"]
        assert mais.forca == pytest.approx((0.0, 0.0, F)) and menos.forca == pytest.approx((0.0, 0.0, -F))
        assert mais.xyz[0] - e.x == pytest.approx(z / 2) and menos.xyz[0] - e.x == pytest.approx(-z / 2)
        assert mais.xyz[1] == pytest.approx(e.y) and mais.area == pytest.approx(e.area / 2)
    susp = [x for x in res.barras if x.barra.tipo == "suspensao"]
    assert len(susp) == 4 and all(x.forca == pytest.approx(F, rel=1e-6) for x in susp)
    assert F == pytest.approx(35.67, abs=0.01)
    assert res.residuo < 1e-6 and any("D-252" in a for a in res.avisos)
    vn.verificar(res, b)                                   # nós e ancoragem rodam com os nós do binário


def test_estaca_inclinada_engastada_recusada():
    b = _bloco(2.0e5)
    est = tuple(Estaca(e.id, e.x, e.y, e.diametro, inclinacao=5.0, azimute=0.0, rigidez_axial=e.rigidez_axial,
                       rigidez_transversal=e.rigidez_transversal, rigidez_acoplada=e.rigidez_acoplada,
                       rigidez_rotacao=e.rigidez_rotacao) for e in b.estacas)
    bi = Bloco(b.id, b.contorno, b.altura, est, b.pilares)
    with pytest.raises(ForaDoDominio, match="D-252"):
        bt.montar(bi, CARGA, rigido_6gl(bi, CARGA))


def test_sem_momento_nada_muda():
    """Estacas rotuladas: nenhum nó de binário, como antes do Q.5d2b."""
    b = _bloco(2.0e5)
    est = tuple(Estaca(e.id, e.x, e.y, e.diametro, rigidez_axial=e.rigidez_axial) for e in b.estacas)
    bl = Bloco(b.id, b.contorno, b.altura, est, b.pilares)
    res = bt.calcular(bl, Carregamento("C", {"P1": Esforcos(N=1500, My=200)}, com_peso_proprio=False))
    assert not any(".M" in n.id for n in res.modelo.nos)
