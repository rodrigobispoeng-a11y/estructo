"""V.6a: armação da viga (posições, corte pela decalada, ancoragem nos apoios, estribos e tabela pelo `tabela_aco`).

Oráculos à mão, escritos no próprio teste:
- MRd da seção com uma camada: 0,85·fcd·bw·0,8x = As·fyd e MRd = As·fyd·(d − 0,4x) (17.2.2, bloco retangular);
- pontos de corte pela parábola da biapoiada e da contínua de dois vãos, M(x) = cap resolvido pela fórmula de
  Bhaskara, deslocados de aℓ (18.3.2.3.1) e com ℓb = φ/4·fyd/fbd ≥ 25φ, fbd = 2,25·η2·0,7·0,3·fck^(2/3)/1,4
  (9.3.2.1 e 9.4.2.4);
- ancoragem no apoio extremo: As,calc = (aℓ/d)·Vd/fyd, ℓb,nec = máx(0,7·ℓb·As,calc/As,ef; 0,3ℓb; 10φ; 10 cm) e a
  perna do gancho = máx(8φ + 2,5φ + φ; ℓb,nec − (t − c)) (9.4.2.5, 9.4.2.3, 18.3.2.4.1);
- estribos: n = ⌈ℓ0/s⌉, C = 2·(b + h) + 2·(máx(5φ; 5 cm) + 2,5φ) com b = bw − 2c, h = h − 2c (9.4.6.1).
As áreas de aço e aℓ vêm do V.5 (testado com o Bastos e à mão em `test_vigas_v5_dimensionamento.py`).
"""
from __future__ import annotations

import math

import pytest

from estructo.desenho import ferros
from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga


@pytest.fixture(autouse=True)
def _sem_abertura_do_vibrador(monkeypatch):
    """Os oráculos deste arquivo foram feitos à mão sem a abertura do vibrador (antes da D-522, 23/11/2026): o arranjo
    aqui segue sem ela; a abertura tem os testes próprios em test_arranjo_vibrador.py."""
    from estructo.vigas import armacao as _am
    monkeypatch.setattr(_am.ParametrosArmacao, "vibrador_na", lambda self, face: 0.0)


PASSO = 1.0 / 64.0
FCK, C, PHI_T, PHI = 25.0, 0.025, 5.0, 12.5
FYD = 50 / 1.15                                         # kN/cm²
A1 = math.pi * 1.25 ** 2 / 4                            # cm², φ12,5


def _fbd(boa: bool) -> float:
    """MPa (9.3.2.1), CA-50, φ < 32."""
    return 2.25 * (1.0 if boa else 0.7) * 0.7 * 0.3 * FCK ** (2 / 3) / 1.4


def _lb(phi: float, boa: bool) -> float:
    """cm (9.4.2.4)."""
    return max(phi / 10 / 4 * FYD * 10 / _fbd(boa), 25 * phi / 10)


def _mrd(n: int, d: float, bw: float = 20.0) -> float:
    """kN·m: uma camada de n φ12,5 a d (cm), bloco retangular (fcd = 2,5/1,4 kN/cm²)."""
    fs = n * A1 * FYD
    x = fs / (0.85 * 2.5 / 1.4 * bw * 0.8)
    return fs * (d - 0.4 * x) / 100


def _viga(centros: list[float], h: float = 0.50, t: float = 0.20, balanco_esq: float = 0.0,
          balanco_dir: float = 0.0) -> VigaEntrada:
    apoios = tuple(ApoioViga(f"P{i + 1}", PILAR, c - t / 2, c + t / 2) for i, c in enumerate(centros))
    vaos = [VaoViga(i + 1, a.s1, b.s0, a, b) for i, (a, b) in enumerate(zip(apoios, apoios[1:]))]
    if balanco_esq:
        vaos = [VaoViga(0, centros[0] - balanco_esq, apoios[0].s0, None, apoios[0])] + vaos
    if balanco_dir:
        vaos = vaos + [VaoViga(0, apoios[-1].s1, centros[-1] + balanco_dir, apoios[-1], None)]
    vaos = [VaoViga(i + 1, v.s0, v.s1, v.apoio_esq, v.apoio_dir) for i, v in enumerate(vaos)]
    ini = centros[0] - balanco_esq
    return VigaEntrada("V1", "V1", 0.20, h, centros[-1] + balanco_dir - ini, apoios, tuple(vaos))


def _par(**k) -> dm.ParametrosViga:
    return dm.ParametrosViga(fck=FCK, cobrimento=C, phi_estribo=PHI_T, phi_long=PHI, **k)


def _biapoiada(q: float, L: float) -> DiagramaViga:
    xs = [i * PASSO for i in range(int(round(L / PASSO)) + 1)]
    return DiagramaViga("ELU1", ELU, tuple(xs), tuple(q * x * (L - x) / 2 for x in xs),
                        tuple(q * (L / 2 - x) for x in xs))


def _dois_vaos(q: float, L: float) -> DiagramaViga:
    """Contínua de dois vãos iguais: RA = 3qL/8, M do apoio central = −qL²/8."""
    xs = [i * PASSO for i in range(int(round(2 * L / PASSO)) + 1)]
    ra = 3 * q * L / 8
    ms, vs = [], []
    for x in xs:
        u = x if x <= L else 2 * L - x
        ms.append(ra * u - q * u * u / 2)
        vs.append((ra - q * u) * (1 if x <= L else -1))
    i = xs.index(L)
    xs.insert(i + 1, L)
    ms.insert(i + 1, ms[i])
    vs[i] = ra - q * L
    vs.insert(i + 1, -(ra - q * L))
    return DiagramaViga("ELU1", ELU, tuple(xs), tuple(ms), tuple(vs))


def test_biapoiada_corte_pela_decalada_ancoragem_e_estribos():
    """q = 24 kN/m, L = 5 m entre centros, pilares de 20 cm, 20×50, C25, c = 2,5 cm, φt 5, φ 12,5: Md = 75 kN·m.
    Quatro barras cabem numa camada (ℓ livre 14 cm, ah,mín = 1,2·19 mm = 2,28 cm): d = 50 − 2,5 − 0,5 − 0,625.
    1/3 das 4 → 2 vão aos apoios; as outras 2 ficam onde M(x + aℓ) > MRd·2/4, mais ℓb."""
    q, L = 24.0, 5.0
    viga = _viga([0.0, L])
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (_biapoiada(q, L),)), _par())
    arm = am.armar_viga(res)
    [sf] = [s for s in res.flexao if s.rotulo == "Vão 1"]
    nb = math.ceil(sf.resultado.as_adotada / A1)
    assert nb == 4

    inf = sorted((b for b in arm.barras if b.face == am.INFERIOR), key=lambda b: b.s0)
    corr, cort = inf
    assert (corr.qtd, cort.qtd) == (2, 2)
    # corridas: do cobrimento de uma ponta ao da outra (faces externas em −0,1 e 5,1)
    assert corr.s0 == pytest.approx(-0.1 + C) and corr.s1 == pytest.approx(5.1 - C)
    # gancho calculado no apoio extremo
    [tr] = res.cortante
    d_v = tr.cortante.d
    as_calc = tr.a_l * 100 / d_v * tr.vsd / FYD
    lb = _lb(PHI, True)
    lb_nec = max(0.7 * lb * as_calc / (2 * A1), 0.3 * lb, 10 * 1.25, 10.0)
    perna = max(math.ceil((8 + 2.5 + 1) * 1.25 - 1e-6), math.ceil(lb_nec - (20 - 2.5) - 1e-6))
    assert corr.gancho_e == corr.gancho_d == perna
    assert len(arm.ancoragens) == 2 and all(a.ok for a in arm.ancoragens)
    assert arm.ancoragens[0].lb_nec == pytest.approx(lb_nec, rel=1e-9)
    assert corr.comprimento == math.ceil(round((5.2 - 2 * C) * 100, 1) + 2 * perna - 1e-6)
    # cortadas: M(ξ) = q·ξ(L − ξ)/2 = cap, deslocado de aℓ para fora, mais ℓb
    d = 50 - 2.5 - 0.5 - 1.25 / 2
    cap = _mrd(4, d) * 2 / 4
    raiz = math.sqrt(L ** 2 / 4 - 2 * cap / q)
    xa, xb = L / 2 - raiz - tr.a_l, L / 2 + raiz + tr.a_l
    assert cort.s0 == pytest.approx(xa - lb / 100, abs=1e-4)
    assert cort.s1 == pytest.approx(xb + lb / 100, abs=1e-4)
    assert cort.gancho_e == cort.gancho_d == 0.0

    # porta-estribos corrido em cima, 2 φ10 com gancho mínimo 8φ + 2,5φ + φ = 11,5 cm → 12
    [sup] = [b for b in arm.barras if b.face == am.SUPERIOR]
    assert (sup.qtd, sup.phi, sup.gancho_e, sup.gancho_d) == (2, 10.0, 12, 12)
    assert sup.s0 == pytest.approx(-0.1 + C) and sup.s1 == pytest.approx(5.1 - C)

    # estribos entre as faces
    [est] = arm.estribos
    s = tr.estribos.s
    assert est.qtd == math.ceil(480 / s - 1e-9) and est.s0 == pytest.approx(0.1) and est.s1 == pytest.approx(4.9)
    assert (est.b, est.h) == pytest.approx((15.0, 45.0))
    assert est.comprimento == math.ceil(2 * (15 + 45) + 2 * (5 + 2.5 * 0.5))

    # posições: N1 em cima, N2 e N3 embaixo, N4 estribo; tabela e resumo pelo tabela_aco
    assert [arm.marca(b) for b in (sup, corr, cort)] == [1, 2, 3] and arm.marca(est) == 4
    pos = arm.posicoes()
    assert [(p.marca, p.aco, p.bitola_mm, p.quantidade, p.face) for p in pos] == [
        (1, "50A", 10.0, 2, "sup"), (2, "50A", 12.5, 2, "inf"), (3, "50A", 12.5, 2, "inf"),
        (4, "60A", 5.0, est.qtd, "")]
    assert pos[2].comprimento_cm == math.ceil(round((cort.s1 - cort.s0) * 100, 1) - 1e-6)
    linhas = ferros.tabela_ferros(pos)
    assert [l.pos for l in linhas] == [1, 2, 3, 4]
    des = am.tabela(arm, (0.0, 0.0), 50.0)
    textos = " ".join(str(getattr(t, "texto", t)) for t in des.textos)
    assert des.linhas and "12.5" in textos and "V1" in textos


def test_dois_vaos_negativo_longo_e_curto_e_dez_phi_no_apoio_interno():
    """q = 24 kN/m, L = 5 m: Mapoio = −qL²/8 = −75 kN·m (4 φ12,5 em cima, d igual ao do vão), positivo 9qL²/128 com
    2 barras, que vão inteiras aos apoios (a regra do 1/4 tem teste próprio). No apoio interno elas passam 10φ da face.
    Negativo: 2 longas onde a decalada é negativa (M < 0 para x > 2RA/q = 3L/4, menos aℓ) e 2 curtas onde ela passa de
    MRd·2/4, as duas com ℓb de má aderência (barra a 46,9 cm da face inferior, h < 60: 9.3.1)."""
    q, L = 24.0, 5.0
    viga = _viga([0.0, L, 2 * L])
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (_dois_vaos(q, L),)), _par())
    arm = am.armar_viga(res)
    [sv] = [s for s in res.flexao if s.rotulo == "Vão 1"]
    nb_v = math.ceil(sv.resultado.as_adotada / A1)
    n_corr = min(nb_v, max(2, math.ceil(nb_v / 4)))
    inf1 = sorted((b for b in arm.barras if b.face == am.INFERIOR and b.s0 < 2.0), key=lambda b: b.s0)
    assert inf1[0].qtd == n_corr
    assert inf1[0].s0 == pytest.approx(-0.1 + C) and inf1[0].s1 == pytest.approx(4.9 + 10 * 0.0125)
    [tr1] = [t for t in res.cortante if t.vao == 1]
    lb_b = _lb(PHI, True)
    as_calc = tr1.a_l * 100 / tr1.cortante.d * tr1.vsd / FYD
    lb_nec = max(0.7 * lb_b * as_calc / (n_corr * A1), 0.3 * lb_b, 12.5, 10.0)
    perna = max(15, math.ceil(lb_nec - 17.5 - 1e-6))
    assert inf1[0].gancho_d == 0.0 and inf1[0].gancho_e == perna

    [sa] = [s for s in res.flexao if s.rotulo == "Apoio P2"]
    assert sa.md == pytest.approx(-q * L ** 2 / 8)
    assert math.ceil(sa.resultado.as_adotada / A1) == 4
    al = {t.vao: t.a_l for t in res.cortante}
    assert al[1] == pytest.approx(al[2])
    a_l = al[1]
    lb = _lb(PHI, False) / 100
    ra = 3 * q * L / 8
    neg = sorted((b for b in arm.barras if b.descricao.startswith("negativo de P2")), key=lambda b: b.qtd)
    longo = next(b for b in neg if "longo" in b.descricao)
    curto = next(b for b in neg if "curto" in b.descricao)
    assert (longo.qtd, curto.qtd) == (2, 2)
    x0 = 2 * ra / q                                     # M = 0 do vão 1
    assert longo.s0 == pytest.approx(x0 - a_l - lb, abs=1e-4)
    assert longo.s1 == pytest.approx(2 * L - x0 + a_l + lb, abs=1e-4)
    d = 50 - 2.5 - 0.5 - 1.25 / 2
    cap = _mrd(4, d) * 2 / 4
    xc = (ra + math.sqrt(ra ** 2 + 2 * q * cap)) / q    # ra·x − q·x²/2 = −cap
    assert curto.s0 == pytest.approx(xc - a_l - lb, abs=1e-4)
    assert curto.s1 == pytest.approx(2 * L - xc + a_l + lb, abs=1e-4)
    assert longo.gancho_e == longo.gancho_d == curto.gancho_e == 0.0

    # porta-estribos em cima nas pontas, com traspasse ℓb (φ10, má aderência) com as longas
    porta = sorted((b for b in arm.barras if b.descricao == "porta-estribos"), key=lambda b: b.s0)
    lap = _lb(10.0, False) / 100
    assert len(porta) == 2
    assert porta[0].s0 == pytest.approx(-0.1 + C) and porta[0].s1 == pytest.approx(longo.s0 + lap)
    assert porta[1].s0 == pytest.approx(longo.s1 - lap) and porta[1].s1 == pytest.approx(10.1 - C)
    # um estribo por vão; os dois vãos iguais ficam com a mesma marca
    e1, e2 = arm.estribos
    assert arm.marca(e1) == arm.marca(e2)
    assert sum(p.quantidade for p in arm.posicoes() if p.bitola_mm == 5.0) == e1.qtd + e2.qtd


def test_balanco_e_pele():
    """Balanço de 1,5 m à esquerda de um vão de 5 m, h = 70 cm (pele: 0,10 % de 20·70 = 1,4 cm² por face, 3 φ8 a
    cada ≤ 20 cm). Momento do balanço com q = 24 kN/m: −q·1,5²/2 no centro do pilar. O negativo da raiz chega à
    ponta livre com o gancho mínimo; embaixo, 2 φ10 porta-estribos da ponta até 10φ além da face do apoio; estribos
    do balanço da ponta (menos c) à face."""
    q, L, lbal = 24.0, 5.0, 1.5
    xs = [-lbal + i * PASSO for i in range(int(round((L + lbal) / PASSO)) + 1)]
    mb = -q * lbal ** 2 / 2
    # vão: M(x) = mb + R·x − q·x²/2 com M(L) = 0 → R = qL/2 − mb/L
    r_v = q * L / 2 - mb / L
    ms = [(-q * (x + lbal) ** 2 / 2) if x <= 0 else (mb + r_v * x - q * x * x / 2) for x in xs]
    vs = [(-q * (x + lbal)) if x <= 0 else (r_v - q * x) for x in xs]
    i = min(range(len(xs)), key=lambda k: abs(xs[k]))
    xs.insert(i + 1, xs[i])
    ms.insert(i + 1, ms[i])
    vs.insert(i + 1, r_v)
    esf = EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, tuple(x + lbal for x in xs), tuple(ms),
                                                    tuple(vs)),))
    viga = _viga([lbal, lbal + L], h=0.70, balanco_esq=lbal)
    res = dm.dimensionar_viga(viga, esf, _par())
    arm = am.armar_viga(res)
    # balanço: porta-estribos embaixo da ponta (c) até 10φ além da face direita do pilar
    [pb] = [b for b in arm.barras if b.descricao == "porta-estribos do balanço"]
    assert pb.s0 == pytest.approx(C) and pb.s1 == pytest.approx(lbal + 0.1 + 0.10)
    assert pb.gancho_e == 12 and pb.gancho_d == 0.0
    # negativo longo da raiz até a ponta livre, com gancho mínimo de φ12,5: ⌈11,5·1,25⌉ = 15
    longo = next(b for b in arm.barras if b.descricao == "negativo de P1 (longo)")
    assert longo.s0 == pytest.approx(C) and longo.gancho_e == 15
    # estribos do balanço: da ponta (c) à face do pilar
    eb = next(e for e in arm.estribos if e.vao == 1)
    assert eb.s0 == pytest.approx(C) and eb.s1 == pytest.approx(lbal - 0.1)
    assert eb.qtd == math.ceil((lbal - 0.1 - C) * 100 / eb.s - 1e-9)
    # pele: 2 faces × 3 φ8, quebrada no apoio interno P1 (eixo em lbal) com o traspasse centrado nele (pedido do Eng.
    # Rodrigo, 23/11/2026; D-519): ℓ0 = ℓb do φ8 em má aderência (h = 70 cm, a pele a mais de 30 cm acima do fundo):
    # fctd = 0,21·25^(2/3)/1,4 = 1,2825 MPa; fbd = 2,25·1,0·0,7·1,0·1,2825 = 2,0199 MPa; fyd = 500/1,15 = 434,78 MPa;
    # ℓb = 8/4·434,78/2,0199 = 430,5 mm → 45 cm (de 5 em 5 para cima): peças de c a 1,50 + 0,225 e de 1,50 − 0,225 ao fim
    peles = sorted((b for b in arm.barras if b.face == am.PELE), key=lambda b: b.s0)
    assert [(p.qtd, p.phi) for p in peles] == [(6, 8.0), (6, 8.0)]
    assert peles[0].s0 == pytest.approx(C) and peles[0].s1 == pytest.approx(lbal + 0.225)
    assert peles[1].s0 == pytest.approx(lbal - 0.225) and peles[1].s1 == pytest.approx(lbal + L + 0.1 - C)
    assert max(arm.marca(p) for p in peles) == max(p.marca for p in arm.posicoes())


def test_aco_fora_da_tabela_e_recusado():
    viga = _viga([0.0, 5.0])
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (_biapoiada(10.0, 5.0),)), _par(fyk=250.0))
    with pytest.raises(ValueError, match="CA-50 ou CA-60"):
        am.armar_viga(res)


def _dois_vaos_phi(q: float, phi: float):
    viga = _viga([0.0, 5.0, 10.0])
    par = dm.ParametrosViga(fck=FCK, cobrimento=C, phi_estribo=PHI_T, phi_long=phi)
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (_dois_vaos(q, 5.0),)), par)
    return res, am.armar_viga(res)


def test_um_quarto_aos_apoios_quando_o_apoio_passa_da_metade_do_vao():
    """Dois vãos, φ8, q = 36 kN/m: Mvão = 9qL²/128 = 63,3 kN·m pede 7 φ8 e |Mapoio| = qL²/8 > 0,5·Mvão, então vão aos
    apoios ⌈7/4⌉ = 2 barras (com 1/3 seriam 3) (18.3.2.4 a)."""
    res, arm = _dois_vaos_phi(36.0, 8.0)
    [sv] = [s for s in res.flexao if s.rotulo == "Vão 1"]
    nb = math.ceil(sv.resultado.as_adotada / (math.pi * 0.8 ** 2 / 4))
    assert math.ceil(nb / 4) != math.ceil(nb / 3)
    corr = next(b for b in arm.barras if b.descricao == "positivo do vão 1 (até os apoios)")
    cort = next(b for b in arm.barras if b.descricao == "positivo do vão 1 (cortado)")
    assert corr.qtd == max(2, math.ceil(nb / 4)) and corr.qtd + cort.qtd == nb


def test_minima_no_negativo_leva_todas_as_barras_longas():
    """q = 4 kN/m, φ8: no apoio central |Md| = 12,5 kN·m e governa As,mín = 0,15 %·20·50 = 1,5 cm² (3 φ8). A
    capacidade das 2 longas já passa de |Md|: não há curtas, as 3 vão onde M < 0 (achado do revisor)."""
    res, arm = _dois_vaos_phi(4.0, 8.0)
    [sa] = [s for s in res.flexao if s.rotulo == "Apoio P2"]
    assert sa.resultado.as_adotada == pytest.approx(1.5) and math.ceil(1.5 / (math.pi * 0.8 ** 2 / 4)) == 3
    neg = [b for b in arm.barras if b.descricao.startswith("negativo de P2")]
    assert [(b.qtd, b.descricao) for b in neg] == [(3, "negativo de P2 (longo)")]


def test_biengastada_gancho_calculado_fora_dos_apoios_extremos():
    """Vão único engastado nos dois pilares, q = 24 kN/m, L = 5 m: M = q·(6Lx − 6x² − L²)/12, −qL²/12 = −50 kN·m nos
    centros. O negativo de cada apoio extremo termina no cobrimento do lado de fora com o gancho calculado: As,calc =
    As da seção, As,ef = n·A1, ℓb de má aderência, perna = máx(⌈11,5φ⌉; ℓb,nec − (t − c)) limitada a h − 2c."""
    q, L = 24.0, 5.0
    xs = [i * PASSO for i in range(int(round(L / PASSO)) + 1)]
    diag = DiagramaViga("ELU1", ELU, tuple(xs), tuple(q * (6 * L * x - 6 * x * x - L * L) / 12 for x in xs),
                        tuple(q * (L / 2 - x) for x in xs))
    viga = _viga([0.0, L])
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (diag,)), _par())
    arm = am.armar_viga(res)
    [s1] = [s for s in res.flexao if s.rotulo == "Apoio P1"]
    nb = math.ceil(s1.resultado.as_adotada / A1)
    lb = _lb(PHI, False)
    lb_nec = max(0.7 * lb * s1.resultado.as_adotada / (nb * A1), 0.3 * lb, 12.5, 10.0)
    perna = min(max(15, math.ceil(lb_nec - 17.5 - 1e-6)), 50 - 5)
    longo = next(b for b in arm.barras if b.descricao == "negativo de P1 (longo)")
    assert longo.s0 == pytest.approx(-0.1 + C) and longo.gancho_e == perna and longo.gancho_d == 0.0
    sup = [a for a in arm.ancoragens if "(superior)" in a.rotulo]
    assert len(sup) == 2 and sup[0].lb_nec == pytest.approx(lb_nec, rel=1e-9)


def test_balanco_a_direita():
    """Vão de 5 m e balanço de 1,5 m à direita, q = 24 kN/m: embaixo do balanço, 2 φ10 de 10φ antes da face esquerda
    do pilar P2 até o cobrimento da ponta, com o gancho mínimo de 12 cm; o negativo longo de P2 chega à ponta livre
    com ⌈11,5·1,25⌉ = 15 cm; estribos do balanço da face do pilar ao cobrimento da ponta."""
    q, L, lbal = 24.0, 5.0, 1.5
    mb = -q * lbal ** 2 / 2
    r_a = q * L / 2 + mb / L
    xs = [i * PASSO for i in range(int(round((L + lbal) / PASSO)) + 1)]
    ms = [(r_a * x - q * x * x / 2) if x <= L else (-q * (L + lbal - x) ** 2 / 2) for x in xs]
    vs = [(r_a - q * x) if x <= L else (q * (L + lbal - x)) for x in xs]
    i = xs.index(L)
    xs.insert(i + 1, L)
    ms.insert(i + 1, ms[i])
    vs.insert(i + 1, q * lbal)
    viga = _viga([0.0, L], balanco_dir=lbal)
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, tuple(xs), tuple(ms),
                                                                               tuple(vs)),)), _par())
    arm = am.armar_viga(res)
    fim = L + lbal - C
    [pb] = [b for b in arm.barras if b.descricao == "porta-estribos do balanço"]
    assert pb.s0 == pytest.approx(L - 0.1 - 0.10) and pb.s1 == pytest.approx(fim)
    assert (pb.gancho_e, pb.gancho_d) == (0.0, 12)
    longo = next(b for b in arm.barras if b.descricao == "negativo de P2 (longo)")
    assert longo.s1 == pytest.approx(fim) and longo.gancho_d == 15
    eb = next(e for e in arm.estribos if e.vao == 2)
    assert eb.s0 == pytest.approx(L + 0.1) and eb.s1 == pytest.approx(fim)


def test_negativo_no_meio_do_vao_e_armado():
    """Biapoiada com carga para cima, q = −60 kN/m em L = 5 m: M = q·x(L − x)/2 < 0 em todo o vão, −187,5 kN·m no meio
    (achado do revisor, rodada 2). O V.5 dá a seção «Vão 1 (negativo)»; a armação leva as n barras dela em cima de
    ponta a ponta (Md < 0 em todo o diagrama), com o gancho calculado nos dois apoios extremos, e a capacidade em cima
    no meio do vão (MRd da seção pelo arranjo) passa de |Md|."""
    q, L = -60.0, 5.0
    viga = _viga([0.0, L])
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (_biapoiada(q, L),)), _par())
    arm = am.armar_viga(res)
    [sf] = [s for s in res.flexao if s.rotulo == "Vão 1 (negativo)"]
    assert sf.md == pytest.approx(q * L ** 2 / 8)
    nb = math.ceil(sf.resultado.as_adotada / A1)
    b = next(b for b in arm.barras if b.descricao == "negativo do vão 1 (longo)")
    # ⌈As/A1⌉ barras ou mais, se as camadas a mais baixam o d e o arranjo real ainda não resiste a |Md|
    assert b.qtd >= nb and b.qtd * b.mrd_barra >= abs(sf.md)
    assert b.s0 == pytest.approx(-0.1 + C) and b.s1 == pytest.approx(5.1 - C)
    assert b.gancho_e > 0 and b.gancho_d > 0
    cap = sum(x.qtd * x.mrd_barra for x in arm.barras if x.face == am.SUPERIOR and x.s0 <= L / 2 <= x.s1)
    assert cap >= abs(sf.md)


def _gravidade_e_vento(q: float, L: float = 5.0) -> EsforcoViga:
    grav = _dois_vaos(q, L)
    vento = DiagramaViga("ELU2", ELU, grav.x, tuple(-m for m in grav.m), tuple(-v for v in grav.v))
    return EsforcoViga("V1", DIGITADO, (grav, vento))


def test_pico_de_sinal_trocado_ganha_reforco():
    """V.6b. Dois vãos de 5 m com gravidade (+40 kN/m) e vento para cima (−40 kN/m) (achado do revisor do V.6a). Com
    q = −40, M = −(3qL/8·x − q·x²/2) tem pico de −9qL²/128 = −70,3 kN·m em 3L/8 = 1,875 m, escondido pelo −125 do
    apoio central; em cima, nessa seção, uma camada de n φ12,5 resiste à mão (bloco retangular) MRd(3) = 70,0 kN·m
    < 70,3 e MRd(4) > 70,3: depois do reforço passam ali pelo menos 4 barras φ12,5 em cima e nenhum trecho fica sem
    cobertura. Simétrico em 8,125 m. Embaixo, o +125 do vento sobre P2 também fica coberto."""
    L = 5.0
    res = dm.dimensionar_viga(_viga([0.0, L, 2 * L]), _gravidade_e_vento(40.0, L), _par())
    arm = am.armar_viga(res)
    d = 50 - 2.5 - 0.5 - 1.25 / 2
    m_pico = 9 * 40 * L ** 2 / 128
    assert _mrd(3, d) < m_pico < _mrd(4, d)
    for x in (3 * L / 8, 2 * L - 3 * L / 8):
        n = sum(b.qtd for b in arm.barras if b.face == am.SUPERIOR and b.phi == PHI and b.s0 <= x <= b.s1)
        assert n >= 4
    assert any(b.descricao.startswith("reforço superior") for b in arm.barras)
    assert not am.descobertos(arm.barras, res)
    assert not [a for a in arm.avisos if "insuficiente de s" in a]


def test_reforco_estende_lb_alem_do_trecho_descoberto():
    """Cada reforço passa ℓb (má aderência em cima, 9.3.1) além do trecho descoberto: o reforço superior do vão 1
    cobre [3L/8 − ℓb, 3L/8 + ℓb] pelo menos, porque o trecho descoberto contém o pico."""
    L = 5.0
    res = dm.dimensionar_viga(_viga([0.0, L, 2 * L]), _gravidade_e_vento(40.0, L), _par())
    arm = am.armar_viga(res)
    lb = _lb(PHI, False) / 100
    reforcos = [b for b in arm.barras if b.descricao.startswith("reforço superior") and b.s0 <= 3 * L / 8 <= b.s1]
    assert reforcos and all(b.s0 <= 3 * L / 8 - lb and b.s1 >= 3 * L / 8 + lb for b in reforcos)


def test_positivo_no_balanco_ganha_reforco():
    """Balanço de 1,5 m à direita com carga para cima no balanço (ELU2): M = +q·(L + ℓ − x)²/2, +27 kN·m na raiz com
    q = 24. O V.6a só avisava; agora entram pelo menos 2 φ12,5 embaixo do balanço, até a ponta livre com o gancho
    mínimo ⌈11,5·1,25⌉ = 15 cm, e a cobertura fecha."""
    q, L, lbal = 24.0, 5.0, 1.5
    xs = [i * PASSO for i in range(int(round((L + lbal) / PASSO)) + 1)]
    mb = -q * lbal ** 2 / 2
    r_a = q * L / 2 + mb / L
    ms = [(r_a * x - q * x * x / 2) if x <= L else (-q * (L + lbal - x) ** 2 / 2) for x in xs]
    vs = [(r_a - q * x) if x <= L else (q * (L + lbal - x)) for x in xs]
    i = xs.index(L)
    xs.insert(i + 1, L)
    ms.insert(i + 1, ms[i])
    vs.insert(i + 1, q * lbal)
    grav = DiagramaViga("ELU1", ELU, tuple(xs), tuple(ms), tuple(vs))
    para_cima = DiagramaViga("ELU2", ELU, tuple(xs), tuple(-m if x > L else 0.0 for x, m in zip(xs, ms)),
                             tuple(-v if x > L else 0.0 for x, v in zip(xs, vs)))
    res = dm.dimensionar_viga(_viga([0.0, L], balanco_dir=lbal), EsforcoViga("V1", DIGITADO, (grav, para_cima)),
                              _par())
    arm = am.armar_viga(res)
    ref = [b for b in arm.barras if b.descricao.startswith("reforço inferior")]
    assert ref and sum(b.qtd for b in ref) >= 2
    assert max(b.s1 for b in ref) == pytest.approx(L + lbal - C)
    assert next(b for b in ref if b.s1 == pytest.approx(L + lbal - C)).gancho_d == 15
    assert not am.descobertos(arm.barras, res)


def test_viga_armada_sem_aviso_de_cobertura():
    """Nos casos simples (biapoiada e dois vãos com gravidade) as barras cobrem a decalada em todo o eixo."""
    for diag, centros in ((_biapoiada(24.0, 5.0), [0.0, 5.0]), (_dois_vaos(24.0, 5.0), [0.0, 5.0, 10.0])):
        res = dm.dimensionar_viga(_viga(centros), EsforcoViga("V1", DIGITADO, (diag,)), _par())
        assert not [a for a in am.armar_viga(res).avisos if "insuficiente de s" in a]
