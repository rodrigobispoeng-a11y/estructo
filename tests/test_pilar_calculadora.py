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
    M1d,mín e My = 600·(0,015 + 0,03·0,20) = 12,6): φ5 c/6; a Asl de torção ainda não entra no arranjo, então o
    resultado fica pendente (17.7.1.2, D-239)."""
    r = calcular(dados())
    assert r.transversal.texto() == "φ5 c/12" and r.transversal.governa == "18.4.3" and r.ok and not r.pendencias
    r = calcular(dados(t=10.0, estribo_mm=None))
    assert (r.escolha.arranjo.nx, r.escolha.arranjo.ny, r.escolha.arranjo.bitola_mm) == (2, 3, 10.0)
    assert (r.transversal.phi_t, r.transversal.s) == (5.0, 60.0) and r.transversal.ok
    assert not r.ok and "17.7.1.2" in r.pendencias[0]
