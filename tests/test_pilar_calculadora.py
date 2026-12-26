"""U.12e — calculadora de pilar isolado (junção dos motores do U.9c, U.10b1 e U.10c1).

Oráculos (à mão):
- arranjo: o caso do teste `test_menor_arranjo_pelo_as_minimo_a_mao` (20 × 50, ℓe = 2 m, N = 600 kN, momentos de
  5 kN·m): As,mín = 0,4 %·Ac = 4,00 cm² e espaçamento entre eixos ≤ 400 mm → 6 φ 10 (2 por face em x, 3 em y);
- estribo (18.4.3): φt ≥ máx(5; 10/4) = 5 mm; s ≤ mín(200; 200; 12·10 = 120) = 120 mm;
- cortante em y (17.4.2.2, modelo I): bw = b = 0,20, d = 0,50 − (0,03 + 0,005 + 0,010/2) = 0,46 m,
  VRd2 = 0,27·(1 − 30/250)·(30 000/1,4)·0,20·0,46 = 468,4 kN; em x: bw = h = 0,50, d = 0,20 − 0,04 = 0,16 m,
  VRd2 = 0,27·0,88·21 428,6·0,50·0,16 = 407,3 kN.
"""
import pytest

from estructo.pilares.calculadora import DadosPilar, calcular
from estructo.pilares.opcoes import OpcoesPilar


def dados(**kw):
    base = {"b": 0.20, "h": 0.50, "comprimento": 3.0, "le_x": 2.0, "le_y": 2.0, "n": 600.0, "mx_topo": -5.0, "my_topo": 5.0,
                "mx_base": 5.0, "my_base": 5.0, "vx": 10.0, "vy": 50.0}
    base.update(kw)
    return DadosPilar(**base)


def test_calculadora_a_mao():
    r = calcular(dados())
    a = r.escolha.arranjo
    assert (a.nx, a.ny, a.bitola_mm) == (2, 3, 10.0) and r.ok
    assert (r.estribo.phi_t_min, r.estribo.s_max) == (5.0, 120.0)
    fcd = 30_000 / 1.4
    assert r.cortante_y.vrd2 == pytest.approx(0.27 * 0.88 * fcd * 0.20 * 0.46, rel=1e-9)
    assert r.cortante_x.vrd2 == pytest.approx(0.27 * 0.88 * fcd * 0.50 * 0.16, rel=1e-9)
    assert r.cortante_y.vsd == 50.0 and r.cortante_x.vsd == 10.0
    # uma solicitação por seção verificada, no formato do visualizador
    assert len(r.solicitacoes) == len(r.escolha.resultado.verificadas) and all(len(s) == 6 for s in r.solicitacoes)


def test_opcoes_dos_criterios_chegam_ao_arranjo():
    """Sem a bitola de 10 mm nas opções, o mesmo caso vai para 12,5 mm (o menor de área que passa)."""
    r = calcular(dados(opcoes=OpcoesPilar(bitolas=(12.5, 16.0, 20.0))))
    assert r.escolha.arranjo.bitola_mm == 12.5 and r.ok


def test_cortante_com_o_momento_maximo_do_lance_a_mao():
    """Vy com Mx = −60 no topo e +60 na base (λx = 13,9: sem 2ª ordem local; M1d,mín,x = 600·0,030 = 18 < 60), então
    MSd,máx = 60 kN·m. Modelo I (17.4.2.2), contas à mão:
    fct,m = 0,3·30^(2/3) = 2,8965 MPa; fctd = 0,7·2 896,5/1,4 = 1 448,3 kPa; d = 0,50 − (0,03 + 0,005 + φ/2);
    Vc0 = 0,6·fctd·0,20·d; M0 = (Nd/1,5)·W/Ac = 400·0,50/6 = 33,33 kN·m; Vc = Vc0·(1 + 33,33/60) (< 2·Vc0);
    Asw/s = (200 − Vc)/(0,9·d·434 783)."""
    r = calcular(dados(mx_topo=-60.0, mx_base=60.0, vy=200.0))
    phi = r.escolha.arranjo.bitola_mm
    d = 0.50 - (0.03 + 0.005 + phi / 2000)
    fctd = 0.7 * 0.3 * 30 ** (2 / 3) * 1000 / 1.4
    vc0 = 0.6 * fctd * 0.20 * d
    vc = vc0 * (1 + (400 * 0.50 / 6) / 60.0)
    c = r.cortante_y
    assert c.vc0 == pytest.approx(vc0, rel=1e-6) and c.vc == pytest.approx(vc, rel=1e-6)
    assert c.asw_s_calc == pytest.approx((200 - vc) / (0.9 * d * 500e3 / 1.15), rel=1e-6)
    # a convenção da tela: o Mx do topo volta com o sinal digitado (−60)
    from estructo.pilares.calculadora import momentos_globais
    topo = next(v.secao for v in r.escolha.resultado.verificadas if v.secao.estacao == "topo")
    assert momentos_globais(topo) == pytest.approx((-60.0, 5.0))


def test_cortante_usa_a_2a_ordem_e_o_minimo():
    """Só N (momentos nulos): o MSd do cortante não é zero, é o maior |M| das seções verificadas (M1d,mín e 2ª ordem
    local); com ℓe,y = 3,0 m (λy = 52 > 35) My cresce com a 2ª ordem."""
    r = calcular(dados(mx_topo=0.0, my_topo=0.0, mx_base=0.0, my_base=0.0, le_y=3.0, vx=30.0))
    my_max = max(abs(v.secao.my) for v in r.escolha.resultado.verificadas)
    assert my_max > 600 * (0.015 + 0.03 * 0.20) + 1e-6          # acima do M1d,mín,y = 12,6 kN·m (2ª ordem)
    c = r.cortante_x
    assert c.vc == pytest.approx(min(c.vc0 * (1 + (400 * 0.20 / 6) / my_max), 2 * c.vc0), rel=1e-9)


def test_estribo_do_lance_na_calculadora():
    """U.10c2. Caso a mão do topo (Vx = 10, Vy = 50, dispensa da 17.4.1.1.2 c nas duas direções): só a 18.4.3 limita,
    φ5 c/12. Com T = 10 kN·m e estribo automático é o caso de `test_estribo_com_torcao_a_mao` (MSd,máx: Mx = 18 do
    M1d,mín e My = 600·(0,015 + 0,03·0,20) = 12,6): φ5 c/6.
    U.10b2a: a Asl de torção sai das barras (17.7.1.2). Com φℓ = 12,5: c1 = 0,03 + 0,005 + 0,00625 = 0,04125,
    Ae = 0,1175·0,4175 = 0,04906 m², ue = 2·(0,1175 + 0,4175) = 1,07 m, Asl/ue = 10/(2·0,04906·434 782,6) =
    2,344 cm²/m, Asl = 2,51 cm². 6 φ 10 fica com 4,71 − 2,51 = 2,20 < As,mín = 4,00 e 8 φ 10 com 6,28 − 2,51 =
    3,77 < 4,00; 6 φ 12,5 fica com 7,36 − 2,51 = 4,85 ≥ 4,00 (com os lados de Ae da 1ª volta, φℓ = 10,
    0,12 × 0,42: 7,36 − 2,344·1,08 = 4,83)."""
    r = calcular(dados())
    assert r.transversal.texto() == "φ5 c/12" and r.transversal.governa == "18.4.3" and r.ok and not r.pendencias
    r = calcular(dados(t=10.0, estribo_mm=None))
    assert (r.transversal.phi_t, r.transversal.s) == (5.0, 60.0) and r.transversal.ok
    ae = 0.1175 * 0.4175
    asl_ue = 10 / (2 * ae * 500_000 / 1.15)
    a_u, (lx, ly) = r.torcao_no_arranjo["C1"]
    # lados de Ae: os maiores entre as voltas (a 1ª, com φℓ = 10: 0,12 × 0,42), a favor da segurança
    assert (a_u, lx, ly) == pytest.approx((asl_ue, 0.12, 0.42), rel=1e-9)
    assert (r.escolha.arranjo.nx, r.escolha.arranjo.ny, r.escolha.arranjo.bitola_mm) == (2, 3, 12.5)
    assert r.escolha.arranjo.area - asl_ue * 2 * (0.12 + 0.42) >= 4.0e-4        # 7,36 − 2,53 = 4,83 ≥ 4,00 cm²
    recusas = {a.descricao(): m for a, m in r.escolha.recusados}
    assert "17.7.1.2" in recusas["6 φ 10 (2 por face em x, 3 por face em y)"]
    assert r.ok and not r.pendencias


def test_torcao_minima_com_bitola_menor_no_fim():
    """Achado do revisor (U.10b2a): com a Asl mínima governando (T pequeno), Asl/ue não muda com φℓ, mas ue sim; se o
    arranjo final tem φℓ menor que o da volta anterior, Ae cresce e a Asl total também. A Asl descontada tem de cobrir
    a exigida em cada face: (Asl/ue)·lado ≥ a do estribo final nos dois lados."""
    r = calcular(dados(my_topo=54.0, my_base=54.0, t=2.0, estribo_mm=None))
    c = r.transversal.combinacoes[0].torcao
    a_u, (lx, ly) = r.torcao_no_arranjo["C1"]
    a_e = max(c.asl_ue, c.asl_ue_min)
    assert a_u * lx >= a_e * c.lados[0] - 1e-12 and a_u * ly >= a_e * c.lados[1] - 1e-12
    assert 2 * (c.lados[0] + c.lados[1]) == pytest.approx(c.ue, rel=1e-12)
    assert not r.pendencias
