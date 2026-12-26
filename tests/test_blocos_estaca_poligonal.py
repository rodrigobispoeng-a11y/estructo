"""Q.5d2a: estaca de seção poligonal no contrato e nas verificações do bloco (D-251).

Oráculo: geometria à mão em cada teste e as contas do bloco simétrico de Blévot de `test_blocos_nos` refeitas com a
área e as medidas da seção quadrada.
"""
import math

import pytest

from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos import ceb70
from estructo.fundacoes.blocos import nos as vn
from estructo.fundacoes.blocos.contrato import (Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, estaca_poligonal,
                                                retangulo)

R2 = math.sqrt(2.0)


def test_medidas_do_quadrado():
    """Quadrado 0,30: A = 0,09; D equivalente = √(4·0,09/π) = 0,338514; da borda ao eixo 0,15 em x e 0,15·√2 =
    0,212132 na diagonal; largura mínima 0,30; raio circunscrito 0,212132."""
    e = estaca_poligonal("E", 1.0, 2.0, retangulo(0.30, 0.30))
    assert e.area == pytest.approx(0.09) and e.diametro == pytest.approx(0.338514, abs=1e-6)
    assert e.alcance((1.0, 0.0)) == pytest.approx(0.15) and e.alcance((1 / R2, 1 / R2)) == pytest.approx(0.212132, abs=1e-6)
    assert e.extensao((0.0, -1.0)) == pytest.approx(0.15) and e.largura((1.0, 0.0)) == pytest.approx(0.30)
    assert e.largura_minima == pytest.approx(0.30) and e.raio_circunscrito == pytest.approx(0.15 * R2)
    assert e.contorno_secao()[0] == pytest.approx((0.85, 1.85))


def test_quadrado_girado_e_hexagono():
    """Quadrado de lado 0,30 girado 45°: vértices a 0,212132 nos eixos; largura em x 0,424264, mínima 0,30.
    Hexágono regular de raio 0,20: A = 3·√3/2·0,04 = 0,103923; largura mínima (entre lados) 0,20·√3 = 0,346410;
    na direção de um vértice, alcance 0,20."""
    r = 0.15 * R2
    q = estaca_poligonal("Q", 0, 0, [(r, 0), (0, r), (-r, 0), (0, -r)])
    assert q.largura((1.0, 0.0)) == pytest.approx(2 * r) and q.largura_minima == pytest.approx(0.30)
    assert q.area == pytest.approx(0.09)
    h = estaca_poligonal("H", 0, 0, [(0.2 * math.cos(k * math.pi / 3), 0.2 * math.sin(k * math.pi / 3)) for k in range(6)])
    assert h.area == pytest.approx(0.103923, abs=1e-6) and h.largura_minima == pytest.approx(0.346410, abs=1e-6)
    assert h.alcance((1.0, 0.0)) == pytest.approx(0.20)


def test_secao_invalida():
    with pytest.raises(ValueError):
        estaca_poligonal("E", 0, 0, [(0, 0), (1, 0)])
    with pytest.raises(ValueError):                                # côncava
        estaca_poligonal("E", 0, 0, [(-0.2, -0.2), (0.2, -0.2), (0.0, -0.05), (0.2, 0.2), (-0.2, 0.2)])
    with pytest.raises(ValueError):                                # eixo fora da seção
        estaca_poligonal("E", 0, 0, [(0.1, 0.1), (0.3, 0.1), (0.3, 0.3), (0.1, 0.3)])


def _quatro(secao):
    a = 0.75
    est = tuple(estaca_poligonal(f"E{i}", x, y, secao) for i, (x, y) in
                enumerate(((-a, -a), (a, -a), (a, a), (-a, a)), 1))
    return Bloco("B", ((-1.25, -1.25), (1.25, -1.25), (1.25, 1.25), (-1.25, 1.25)), 1.1, est,
                 (PilarNoBloco("P1", 0, 0, retangulo(0.4, 0.4)),), embutimento=0.05)


def test_no_e_ancoragem_com_estaca_quadrada():
    """Blévot de `test_blocos_nos` (sen²θ = 0,542013) com estacas quadradas 0,30: Ae = 0,09;
    biela no nó da estaca σ = 2000/(4·0,09·0,542013) = 10 249,9 kPa; CTT, fcd2 = 9642,9 → taxa 1,0629.
    Ancoragem em E2: borda interna da seção a 0,15 do eixo + face a 0,50 − cobrimento 0,05 = 0,60 m
    (circular de mesmo diâmetro equivalente daria 0,169 + 0,45 = 0,619: o quadrado dá menos, pela geometria)."""
    b = _quatro(retangulo(0.30, 0.30))
    res = bt.calcular(b, Carregamento("C", {"P1": Esforcos(N=2000)}, com_peso_proprio=False), solucao="elástica",
                      beta=1.0, d_linha=0.1, tg_min=1.0)
    v = vn.verificar(res, b)
    s2 = 1.087857 ** 2 / (1 + 1.087857 ** 2)
    e = v.no("E2")
    assert e.sigma == pytest.approx(2000 / (4 * 0.09 * s2), rel=1e-5) and e.classe == "CTT"
    assert e.taxa == pytest.approx(2000 / (4 * 0.09 * s2) / (0.6 * 0.9 * 25 / 1.4 * 1000), rel=1e-5)
    anc = [c for c in v.ancoragens if c.no == "E2"]
    assert len(anc) == 2 and all(c.lb_disp == pytest.approx(0.60) for c in anc)


def test_ceb70_cortante_local_pelo_lado():
    """CEB-70 6.4 (D-248, hipótese) com o lado da estaca quadrada no lugar de φ (D-251): bloco de
    `test_blocos_ceb70` (4 estacas ±0,6, 1,90 × 1,90, h = 0,80, d = 0,7375), estacas 0,30 × 0,30:
    (d + 0,30)/2 = 0,51875; borda a 0,35 do eixo → b2' = 0,86875; Rm = 80·0,86875·0,7375·5 = 256,28125 kN."""
    est = tuple(estaca_poligonal(f"E{i}", x, y, retangulo(0.30, 0.30)) for i, (x, y) in
                enumerate([(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)], 1))
    b = Bloco("B", ((-0.95, -0.95), (0.95, -0.95), (0.95, 0.95), (-0.95, 0.95)), 0.80, est,
              (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.40, 0.40)),), embutimento=0.05)
    r = ceb70.calcular(b, Carregamento("U1", {"P1": Esforcos(N=2000.0)}))
    assert all(x.b2 == pytest.approx(0.86875) and x.limite == pytest.approx(256.28125, rel=1e-12) for x in r.local)
    # S2 continua na face: borda da seção a 0,60 − 0,15 = 0,45 < 0,20 + d/2 = 0,569
    assert all(s.na_face for s in r.s2)


def test_circular_inalterada():
    e = Estaca("E", 0, 0, 0.40)
    assert e.alcance((0.6, 0.8)) == pytest.approx(0.20) and e.largura_minima == pytest.approx(0.40)
    assert e.area == pytest.approx(math.pi * 0.04) and e.raio_circunscrito == pytest.approx(0.20)


def test_secao_que_se_cruza_e_vertice_repetido():
    """Pentagrama (viradas todas do mesmo lado, mas duas voltas) e vértice repetido: recusados."""
    estrela = [(0.2 * math.cos(math.pi / 2 + 4 * math.pi * k / 5), 0.2 * math.sin(math.pi / 2 + 4 * math.pi * k / 5))
               for k in range(5)]
    with pytest.raises(ValueError):
        estaca_poligonal("S", 0, 0, estrela)
    with pytest.raises(ValueError):
        estaca_poligonal("E", 0, 0, [(-0.15, -0.15), (0.15, -0.15), (0.15, -0.15), (0.15, 0.15), (-0.15, 0.15)])


def test_construcao_direta_normaliza():
    """`Estaca(..., secao=lista)`: a seção vira tupla (estaca hasheável) e o diâmetro é o de mesma área."""
    e = Estaca("E", 0, 0, 9.9, secao=[[-0.15, -0.15], [0.15, -0.15], [0.15, 0.15], [-0.15, 0.15]])
    assert isinstance(e.secao, tuple) and hash(e) is not None
    assert e.diametro == pytest.approx(math.sqrt(4 * 0.09 / math.pi))


def test_s2_decidida_pela_extensao():
    """CEB-70 6.2.3 (S2 na face se a estaca está a menos de d/2 dela): estacas a ±0,75 num bloco 2,50 × 2,50, h = 0,80
    (d = 0,7375), pilar 0,40: face a 0,20, limite 0,20 + d/2 = 0,56875.
    Quadrado 0,30 alinhado: borda a 0,75 − 0,15 = 0,60 > 0,56875 → S2 a d/2 da face (0,56875).
    O mesmo quadrado girado 45°: borda a 0,75 − 0,212132 = 0,537868 < 0,56875 → S2 na face."""
    r = 0.15 * R2
    for secao, na_face in ((retangulo(0.30, 0.30), False), ([(r, 0), (0, r), (-r, 0), (0, -r)], True)):
        est = tuple(estaca_poligonal(f"E{i}", x, y, secao) for i, (x, y) in
                    enumerate([(-0.75, -0.75), (0.75, -0.75), (0.75, 0.75), (-0.75, 0.75)], 1))
        b = Bloco("B", ((-1.25, -1.25), (1.25, -1.25), (1.25, 1.25), (-1.25, 1.25)), 0.80, est,
                  (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.40, 0.40)),), embutimento=0.05)
        res = ceb70.calcular(b, Carregamento("U1", {"P1": Esforcos(N=2000.0)}))
        assert all(s.na_face == na_face for s in res.s2)
        assert all(s.posicao == pytest.approx(0.20 if na_face else 0.56875) for s in res.s2)
        assert any("D-251" in a for a in res.avisos)


def test_borda_e_espacamento_pela_diagonal():
    """D-242/D-251: estaca quadrada 0,30 (R = 0,212132, diagonal 0,424264) a 0,30 da borda: 0,30 < R + folga
    = 0,212132 + 0,15 = 0,362 → aviso; o diâmetro do efeito de grupo é a diagonal."""
    from estructo.fundacoes.blocos import geotecnia as gt
    est = (estaca_poligonal("E1", -0.6, 0.0, retangulo(0.30, 0.30)), estaca_poligonal("E2", 0.6, 0.0, retangulo(0.30, 0.30)))
    b = Bloco("B", ((-0.9, -0.5), (0.9, -0.5), (0.9, 0.5), (-0.9, 0.5)), 0.80, est,
              (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.30, 0.30)),))
    g = gt.efeito_grupo(b)
    assert g.diametro == pytest.approx(0.424264, abs=1e-6)
    assert gt.FOLGA_BORDA == 0.15 and any("R + " in a and "E1" in a and "0.362" in a for a in g.avisos)
    assert any("D-251" in a for a in g.avisos)


def test_nokkentved_recusa_secoes_diferentes():
    from estructo.fundacoes.blocos import reacoes as rc
    from estructo.fundacoes.blocos.reacoes import ForaDoDominio
    est = (estaca_poligonal("E1", -0.6, 0.0, retangulo(0.30, 0.30)), Estaca("E2", 0.6, 0.0, 0.40))
    b = Bloco("B", ((-0.9, -0.5), (0.9, -0.5), (0.9, 0.5), (-0.9, 0.5)), 0.80, est,
              (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.30, 0.30)),))
    with pytest.raises(ForaDoDominio):
        rc.nokkentved(b, Carregamento("C", {"P1": Esforcos(N=100.0)}))


def test_faixa_pela_largura_transversal():
    """22.7.4.1.1 (1,2·φ): estaca quadrada 0,30 alinhada tem largura 0,30 transversal ao tirante, igual à circular de
    φ 0,30: as peças das faixas saem iguais."""
    from estructo.fundacoes.blocos import armacao as ar
    from tests.test_blocos_armacao import NEC, _b4
    base = _b4()
    nec = ar.Necessidades(NEC.as_dist_x, NEC.as_dist_y, (ar.Faixa("x", -0.375, 6.0), ar.Faixa("y", 0.375, 6.0)),
                          NEC.as_face, NEC.arranque, NEC.estribos)
    def com(fab):
        est = tuple(fab(e) for e in base.estacas)
        return Bloco("B4", base.contorno, base.altura, est, base.pilares, embutimento=base.embutimento,
                     cobrimento=base.cobrimento)
    circ = ar.armar(com(lambda e: Estaca(e.id, e.x, e.y, 0.30)), nec)
    quad = ar.armar(com(lambda e: estaca_poligonal(e.id, e.x, e.y, retangulo(0.30, 0.30))), nec)
    fx = lambda a: [p for p in a.pecas if p.familia.startswith("faixa")]
    assert fx(circ) and fx(circ) == fx(quad)
