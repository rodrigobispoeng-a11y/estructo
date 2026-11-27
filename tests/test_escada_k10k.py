"""K.10k (pedido do Eng. Rodrigo de 13/11/2026 14h30 Cuiabá): na espinha de peixe sem espelho, um triângulo de concreto
liga cada placa à viga (a armadura mínima de ligação fica para o detalhamento).

Oráculo à mão no lance do K.9b1 (L = 1,96, b = 1,20, h = 0,10, e = 0,175, p = 0,28, 7 degraus; viga 20 × 40):
- K.10g: a placa k ocupa s de k·p a (k+1)·p com o fundo em t_k − h (t_k = t_0 + k·e); o topo da viga é a reta
  t_0 − e − h + s·e/p, que toca o fundo da placa em s = (k+1)·p e fica e abaixo dele em s = k·p.
- O vão entre os dois é o triângulo de catetos p (horizontal, no fundo da placa) e e (vertical, na frente do degrau),
  na largura da viga b: área e·p/2 = 0,175 × 0,28 / 2 = 0,0245 m²; volume por degrau b·e·p/2 = 0,20 × 0,0245 =
  0,0049 m³; nos 7 degraus 0,0343 m³ (= b·e·L/2 = 0,20 × 0,175 × 1,96 / 2).
- Volume da espinha sem espelho: placas h·L·b = 0,2352 + viga 0,184906030 + triângulos 0,0343 = 0,454406030 m³.
- Com espelho (degrau maciço) a viga passa dentro do degrau: sem triângulo. Balanço: a viga é lateral, sem triângulo.
"""
import pytest

from estructo.geometria import solidos
from estructo.modelo import escadas as esc

from test_escada_k9b1 import _com_escada


def _prismas(ed, e1):
    return {p.id.split(":")[-1]: p for p in solidos.solidos_do_elemento(ed, e1.id)}


@pytest.mark.parametrize("tipo, com, triangulos, total", [("Espinha de peixe", None, 0.0343, 0.454406030),
                                                          ("Espinha de peixe", False, 0.0343, 0.454406030),
                                                          ("Espinha de peixe", True, 0.0, 0.596506030),
                                                          ("Balanço", None, 0.0, 0.420106030),
                                                          ("Lisa", None, 0.0, 0.483159045)])
def test_volume_dos_triangulos(tipo, com, triangulos, total):
    *_r, e1 = _com_escada()
    e1.tipo, e1.degraus_com_espelho = tipo, com
    assert esc.tem_triangulos_de_ligacao(e1) is (triangulos > 0)
    assert esc.volume_dos_triangulos(e1) == pytest.approx(triangulos, rel=1e-8, abs=1e-12)
    assert esc.volume(e1) == pytest.approx(total, rel=1e-8)


def test_3d_um_triangulo_por_degrau_entre_a_placa_e_a_viga():
    proj, ed, tipo, e1 = _com_escada()
    e1.tipo = "Espinha de peixe"
    pr = _prismas(ed, e1)
    tri = {k: v for k, v in pr.items() if k.startswith("tri")}
    assert sorted(tri) == [f"tri{k}" for k in range(7)]
    for k in range(7):
        t, placa = pr[f"tri{k}"], pr[str(k)]
        assert t.volume == pytest.approx(0.0049, rel=1e-8)
        # o triângulo vai do fundo da placa até e abaixo dele (o topo da viga na frente do degrau)
        assert t.z1 == pytest.approx(placa.z0)
        assert t.z0 == pytest.approx(placa.z0 - 0.175)
        # na largura da viga (20 cm, centrada) e no comprimento do piso (28 cm, x de 5 + k·p a 5 + (k+1)·p)
        xs, ys = [v[0] for v in t.vertices], [v[1] for v in t.vertices]
        assert (min(xs), max(xs)) == pytest.approx((5.0 + k * 0.28, 5.0 + (k + 1) * 0.28))
        assert max(ys) - min(ys) == pytest.approx(0.20)
        # vértice de baixo na frente do degrau (s = k·p), sobre o topo da viga
        baixo = [v for v in t.vertices if v[2] == pytest.approx(t.z0)]
        assert all(v[0] == pytest.approx(5.0 + k * 0.28) for v in baixo)
    viga = pr["viga"]
    total = sum(p.volume for p in tri.values())
    assert total == pytest.approx(esc.volume_dos_triangulos(e1), rel=1e-12)
    assert viga.volume + total + 7 * pr["0"].altura * 0.28 * 1.20 == pytest.approx(esc.volume(e1), rel=1e-8)


def test_sem_triangulo_com_espelho_e_no_balanco():
    for tipo, com in (("Espinha de peixe", True), ("Balanço", None)):
        proj, ed, _t, e1 = _com_escada()
        e1.tipo, e1.degraus_com_espelho = tipo, com
        assert not [k for k in _prismas(ed, e1) if k.startswith("tri")]
