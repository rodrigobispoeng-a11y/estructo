"""PRE.14: cálice do pilar pré-moldado (NBR 9062:2017, 7.7).

Oráculos:
- R: Rachanicchi, artigo técnico de cálice (pilar 40 x 40, Nd = 250 kN, Md = 200 kN.m, Vd = 50 kN, fck 20, parede 15 cm). Lisa com
  80 cm: Hsup = 284,40 kN; As,hp = 3,27 cm² por parede; tan β = 1,17; Fvd = 166,88 kN; As,vp = 3,84 cm²; Rc = 219,25 kN na largura 18,27 cm.
  Com chaves e 64 cm: As de 1,92 cm² em cada canto, com o aço distribuído nas quatro paredes.
- U: artigo da REEC/UFG sobre a NBR 9062:2017 (pilar 50 x 50, Nd = 250 kN, Md = 11,25 kN.m, Vd = 10 kN; chaves, 60 cm): Hsfd = 56,92 kN.
- E: equilíbrio do pilar resolvido à parte, por sistema linear.
"""
import dataclasses
import math

import numpy as np
import pytest

from estructo.concreto import calice as ca

R = ca.DadosCalice(hx=0.4, hy=0.4, lemb=0.8, interface=ca.LISA, parede=0.15, colarinho=0.8, altura=0.8, fck=20.0, gama_n=1.0,
                   cargas=(ca.Carga(250.0, 200.0, 50.0),))


def com(d=R, **k):
    return dataclasses.replace(d, **k)


def test_lisa_do_artigo():
    r = ca.calcular(R)
    assert r.x.forcas.hsf == pytest.approx(284.40, abs=0.05)
    assert r.as_h == pytest.approx(3.27, abs=0.01)


def test_parede_longa_do_artigo():
    v = ca.parede_como_consolo(284.40, 0.79, 0.08, 0.80, 0.15, 20.0, ca.LISA)
    assert v.tipo == ca.LONGO and v.tan_beta == pytest.approx(1.17, abs=0.005)
    assert v.fv == pytest.approx(166.88, rel=0.002) and v.as_canto == pytest.approx(3.84, abs=0.01)
    assert v.sigma == pytest.approx(219.25 / (18.27 * 15) * 10, rel=0.005)
    assert v.tau_lim * 0.15 * 0.725 * 1000 == pytest.approx(385.91, rel=0.002)
    assert ca._as_flexao(100.96, 0.15, 0.725, 20 / 1.4) == pytest.approx(3.39, abs=0.01)


def test_chaves_do_artigo_de_2017():
    d = com(hx=0.5, hy=0.5, lemb=0.6, colarinho=0.6, interface=ca.CHAVES, cargas=(ca.Carga(250.0, 11.25, 10.0),))
    assert ca.calcular(d).x.forcas.hsf == pytest.approx(56.92, abs=0.01)


def test_colarinho_vazado_perto_do_artigo_e_seguro():
    """O artigo distribui o aço nas quatro paredes; aqui só o da parede tracionada conta e o canto não pode sair menor."""
    area, x = ca.colarinho_vazado(250.0, 232.0, 0.80, 0.80, 0.15, 20.0)
    assert 1.92 <= area / 2 <= 1.92 * 1.25
    # equilíbrio refeito com o x encontrado, todo na parede da frente
    c = 0.85 * 20 / 1.4 * 1000 * 0.80 * 0.8 * x
    assert 0.8 * x < 0.15 and c - 250.0 == pytest.approx(area * ca.FYD / 10, rel=1e-6)
    assert c * (0.725 - 0.4 * x) == pytest.approx(232.0 + 250.0 * (0.725 - 0.40), rel=1e-6)


def test_colarinho_vazado_com_o_bloco_nas_paredes():
    """Bloco passando da parede da frente: confere por integração em faixas da seção vazada."""
    n, m = 1500.0, 700.0
    area, x = ca.colarinho_vazado(n, m, 0.80, 0.80, 0.15, 25.0)
    assert 0.8 * x > 0.15
    ys = (np.arange(200000) + 0.5) / 200000 * 0.8 * x
    larg = np.where(ys < 0.15, 0.80, 0.30)
    faixa = 0.85 * 25 / 1.4 * 1000 * larg * (0.8 * x / 200000)
    assert faixa.sum() - n == pytest.approx(area * ca.FYD / 10, abs=0.5)
    assert (faixa * (0.40 - ys)).sum() + area * ca.FYD / 10 * 0.325 == pytest.approx(m, rel=1e-3)


def _sistema(n, m, v, lemb, h, mu, e, a):
    """E: o pilar empurrado para +x. Incógnitas Hsup (na face +x, a L − a do fundo, para −x), Hinf (na face −x, a `a` do fundo, para +x)
    e Nb (no fundo, a e do eixo, do lado +x). O pilar gira: a face +x desce (atrito para cima), a face −x sobe (atrito para
    baixo) e o fundo escorrega para −x (atrito para +x). Giro em torno do centro do fundo."""
    A = np.array([[1.0, -1.0, -mu],                                     # Hsup − Hinf − µ·Nb = V
                  [mu, -mu, 1.0],                                       # µ·Hsup − µ·Hinf + Nb = N
                  [lemb - a + mu * h / 2, -a + mu * h / 2, e]])         # M + V·L
    return np.linalg.solve(A, [v, n, m + v * lemb])


@pytest.mark.parametrize("n, m, v, lemb, h, mu", [(800, 960, 60, 1.2, 0.6, 0.3), (250, 200, 50, 0.8, 0.4, 0.6), (500, 600, 0, 1.0, 0.5, 0.3)])
def test_grande_excentricidade_pelo_equilibrio(n, m, v, lemb, h, mu):
    interface = ca.LISA if mu == 0.3 else ca.RUGOSA
    hs, hi, nb = _sistema(n, m, v, lemb, h, mu, h / 4, lemb / 10)
    assert ca.forca_sem_chaves(n, m, v, lemb, h, interface) == pytest.approx((hs, nb), rel=1e-9)


def test_excentricidades_pequena_e_do_meio():
    n, v, lemb, h = 800.0, 20.0, 1.0, 0.5
    hs, _hi, nb = _sistema(n, 0.10 * n * h, v, lemb, h, 0.3, 0.0, lemb / 6)
    assert ca.forca_sem_chaves(n, 0.10 * n * h, v, lemb, h, ca.RUGOSA) == pytest.approx((max(hs, 0), nb))
    # Md/(Nd·h) = 1,075 é o meio exato entre 0,15 e 2
    m = 1.075 * n * h
    g, p = _sistema(n, m, v, lemb, h, 0.6, h / 4, lemb / 10), _sistema(n, m, v, lemb, h, 0.3, 0.0, lemb / 6)
    assert ca.forca_sem_chaves(n, m, v, lemb, h, ca.RUGOSA)[0] == pytest.approx((g[0] + p[0]) / 2)


@pytest.mark.parametrize("m, interface, lemb", [(0.0, ca.LISA, 0.75), (30.0, ca.RUGOSA, 0.75), (400.0, ca.LISA, 1.0), (215.0, ca.LISA, 0.875),
                                                (0.0, ca.CHAVES, 0.60), (400.0, ca.CHAVES, 0.80)])
def test_embutimento_minimo(m, interface, lemb):
    """h = 0,50 e Nd = 400: 1,5h, 2h e, com Md/(Nd·h) = 1,075, 1,75h; com chaves 1,2h e 1,6h."""
    assert ca.embutimento_minimo(400.0, m, 0.5, interface) == pytest.approx(lemb)


def test_embutimento_de_40_cm_e_tracionado():
    assert ca.embutimento_minimo(400.0, 0.0, 0.20, ca.CHAVES) == 0.40
    assert ca.embutimento_minimo(-50.0, 0.0, 0.40, ca.CHAVES) == pytest.approx(0.80)
    curto = ca.calcular(com(lemb=0.6, altura=0.9, colarinho=0.6))
    assert not curto.ok and not curto.verificacoes[0].ok


def test_tracionado():
    with pytest.raises(ValueError, match="lisa"):
        ca.calcular(com(cargas=(ca.Carga(-50.0, 100.0, 20.0),)))
    # sem atrito: braço entre as resultantes 0,8·L; Hsf = (100 + 20·0,9·0,8)/(0,8·0,8)
    r = ca.calcular(com(interface=ca.RUGOSA, cargas=(ca.Carga(-50.0, 100.0, 20.0),)))
    assert r.x.forcas.hsf == pytest.approx((100 + 20 * 0.72) / 0.64) and any("tracionado" in a for a in r.avisos)
    sem = ca.parede_como_consolo(r.x.forcas.hsf, 0.8, 0.12, 0.80, 0.15, 20.0, ca.RUGOSA)
    assert r.as_canto - sem.as_canto == pytest.approx(50 / 4 / 43.478, rel=1e-3) and r.n_susp == 0


def test_envoltoria_e_direcoes():
    """O pilar 40 x 60 com o mesmo momento nas duas direções: cada uma com o seu h; γn multiplica as forças."""
    cs = (ca.Carga(250.0, 200.0, 50.0), ca.Carga(900.0, 0.0, 0.0, 200.0, 50.0))
    d = com(hx=0.4, hy=0.6, lemb=1.2, altura=1.2, gama_n=1.2, cargas=cs)
    r = ca.calcular(d)
    assert r.x.forcas.carga is cs[0] and r.y.forcas.carga is cs[1]
    assert r.x.forcas.hsf == pytest.approx(1.2 * ca.forca_sem_chaves(250, 200, 50, 1.2, 0.4, ca.LISA)[0])
    assert r.y.forcas.hsf == pytest.approx(1.2 * ca.forca_sem_chaves(900, 200, 50, 1.2, 0.6, ca.LISA)[0])
    # as duas direções juntas numa combinação: por padrão a maior; com o critério, a soma
    obliqua = com(cargas=(ca.Carga(250.0, 200.0, 50.0, 200.0, 50.0),))
    assert ca.calcular(com(obliqua, somar_direcoes=True)).as_canto == pytest.approx(2 * ca.calcular(obliqua).as_canto)


def test_suspensao_e_minimos():
    r = ca.calcular(R)
    assert r.as_susp == pytest.approx(0.4 * 250 / 43.478, rel=1e-3) and r.as_susp_ef >= r.as_susp
    assert r.as_h_ef >= r.as_h and r.as_canto_ef >= r.as_canto
    # 0,25 % de 15 cm = 3,75 cm²/m nas duas direções
    assert r.as_h2 >= 3.75 and 2 * r.n_h2 * ca._area(r.phi_h2) >= 3.75 * (0.85 - 0.8 / 3)
    assert 2 * r.n_parede[0] * ca._area(r.phi_parede) >= 3.75 * 0.5
    cima, resto = r.niveis
    assert len(cima) == r.n_h and cima[-1] < 0.8 / 3 and resto[-1] < R.furo
    assert ca.calcular(com(interface=ca.CHAVES)).n_susp == 0


def test_puncao_do_fundo():
    """Fundo de 25 cm, d = 25 − 5 − 1 = 19 cm; pilar 40 x 40, u = 1,60 m. Sapata de 3 x 3 m: a 2d = 0,38 m, u = 1,6 + 2π·0,38 = 3,988 m e
    a área dentro é 0,16 + 0,38·1,6 + π·0,38² = 1,2216 m²."""
    d = com(colarinho=0.6, altura=0.5, n_montagem=100.0, lado_x=3.0, lado_y=3.0)
    p = {q.nome: q for q in ca.calcular(d).puncoes}
    junto = p["Punção do fundo na montagem, junto da área carregada"]
    assert junto.tau == pytest.approx(100 / (1.6 * 0.19) / 1000) and junto.limite == pytest.approx(0.27 * 0.92 * 20 / 1.4)
    fora = p["Punção do fundo em uso, a 2d"]
    assert fora.f == pytest.approx(0.6 * 250 * (1 - 1.2216 / 9), rel=1e-4) and fora.u == pytest.approx(3.988, abs=1e-3)
    assert fora.limite == pytest.approx(0.13 * 2 * (0.15 * 20) ** (1 / 3))
    # bloco de 4 estacas: as que estão a 0,7 m do pilar ficam fora do contorno; duas dentro levam metade direto
    q = {x.nome: x for x in ca.calcular(com(d, estacas=((0.9, 0.9), (-0.9, -0.9), (0.3, 0.3), (-0.3, -0.3)))).puncoes}
    assert q["Punção do fundo em uso, a 2d"].f == pytest.approx(75.0)


@pytest.mark.parametrize("campos, texto", [(dict(altura=0.02), "atravessa"), (dict(colarinho=1.0), "acima do topo"), (dict(parede=0.08), "cobrimentos"),
                                           (dict(alfa=0.6), "α"), (dict(cargas=()), "esforços"), (dict(hx=0.0), "dimensões")])
def test_dados_recusados(campos, texto):
    with pytest.raises(ValueError, match=texto):
        ca.calcular(com(**campos))


def test_parede_automatica_e_fundo():
    assert com(parede=0.0).hc == pytest.approx(0.20)            # furo de 50: 16,7 sobe para 20
    assert com(parede=0.0, hx=0.2, hy=0.2).hc == pytest.approx(0.15)
    r = ca.calcular(com(altura=0.20))
    assert r.dados.fundo == pytest.approx(0.15) and not next(v for v in r.verificacoes if v.nome == "Espessura do fundo").ok


def test_dados_padrao_atendem():
    r = ca.calcular(ca.DadosCalice())
    assert r.ok, [v for v in r.verificacoes if not v.ok]
    assert math.isfinite(r.as_canto)


def test_area_da_base_na_puncao():
    """A sapata de divisa alivia pela área real, não pelo retângulo centrado no pilar."""
    d = com(colarinho=0.6, altura=0.5, lado_x=3.0, lado_y=3.0, area=18.0)
    p = {q.nome: q for q in ca.calcular(d).puncoes}["Punção do fundo em uso, a 2d"]
    assert p.f == pytest.approx(150 * (1 - 1.2216 / 18), rel=1e-4)


def test_puncao_com_a_estaca_embutida():
    """Pilar 40 x 40, fundo de 25 cm, estacas embutidas 10 cm: d = 25 − 10 − 1 = 14 cm; u = 1,60 + 4π·0,14 = 3,359 m;
    τ = 0,6·400/(3,359·0,14) = 510 kPa contra 0,13·2·(100·0,0015·25)^(1/3) = 0,404 MPa."""
    estacas = ((-0.7, -0.7), (0.7, -0.7), (0.7, 0.7), (-0.7, 0.7))
    d = ca.DadosCalice(cobrimento_fundo=0.10, estacas=estacas, cargas=(ca.Carga(400.0),))
    p = next(q for q in ca.calcular(d).puncoes if q.nome.endswith("a 2d"))
    assert (p.d, p.u) == pytest.approx((0.14, 3.3593), rel=1e-4) and (p.tau, p.limite) == pytest.approx((0.5103, 0.4040), rel=1e-3)


@pytest.mark.parametrize("interface, tem", [(ca.LISA, 40.0), (ca.RUGOSA, 40.0), (ca.CHAVES, 80.0)])
def test_ancoragem_da_barra_do_pilar(interface, tem):
    """7.7.5: a partir de 0,5·Lemb em lisa e rugosa, o embutimento todo com chaves. ø16 no C40: fbd = 2,25·0,7·0,3·40^(2/3)/1,4 = 3,947 MPa;
    lb = 1,6/4 · 434,8/3,947 = 44,1 cm."""
    r = ca.calcular(ca.DadosCalice(interface=interface, phi_pilar=16.0))
    v = next(q for q in r.verificacoes if q.nome.startswith(ca.ANCORAGEM))
    assert (v.solicitante, v.limite) == pytest.approx((44.06, tem), rel=1e-3) and v.ok == (interface == ca.CHAVES)
    assert any("com gancho" in a for a in r.avisos) == (not v.ok)


def test_puncao_com_chaves_cresce_com_o_colarinho():
    """A área carregada vai do furo (50 x 50) à face do colarinho (90 x 90) quando ele sobe a espessura da parede, sem salto; d = 1,20 − 0,06."""
    def u(colarinho):
        d = ca.DadosCalice(interface=ca.CHAVES, colarinho=colarinho, altura=1.20)
        q = ca.calcular(d).puncoes[0]
        assert q.d == pytest.approx(1.14)
        return q.u
    assert [u(c) for c in (0.0, 0.01, 0.20, 0.45)] == pytest.approx([2.0, 2.08, 3.6, 3.6])


def test_suspensao_sem_ancoragem_avisa():
    """Pilar 30 x 30, embutimento de 45 cm, Nd = 1200 kN: As = 1,2·0,4·1200/43,48 = 13,25 cm²."""
    r = ca.calcular(ca.DadosCalice(hx=0.30, hy=0.30, lemb=0.45, colarinho=0.20, cargas=(ca.Carga(1200.0),)))
    uso = r.as_susp / r.as_susp_ef
    lb = max(uso * 10 * r.phi_susp / 4 * 434.78 / 2.886, 0) / 100       # C25: fbd = 2,886 MPa
    assert r.as_susp == pytest.approx(13.25, abs=0.01) and any("suspensão" in a for a in r.avisos) == (lb > 42)


def test_puncao_com_chaves_na_sapata_chanfrada():
    """Sapata 2,40, 70 cm no colarinho de 90 e 25 na borda, cobrimento 3: a r da face, h = 0,70 − 0,45·r/0,75; r = 2·(h − 0,04) dá r = 0,60 e
    d = 0,30; u = 3,60 + 2π·0,60 = 7,37 m; dentro do contorno, 0,81 + 3,60·0,60 + π·0,36 = 4,101 de 5,76 m²; τ = 1500·0,288/(7,37·0,30) = 195 kPa."""
    d = ca.DadosCalice(interface=ca.CHAVES, altura=0.70, altura_borda=0.25, lado_x=2.4, lado_y=2.4, fck=30.0, cobrimento_fundo=0.03,
                       cargas=(ca.Carga(1500.0),))
    p = next(q for q in ca.calcular(d).puncoes if q.nome.endswith("a 2d"))
    assert (p.d, p.u, p.tau) == pytest.approx((0.30, 7.3699, 0.1954), rel=1e-3) and p.limite == pytest.approx(0.390, abs=0.001)


def test_estaca_que_chega_ao_furo_e_recusada():
    for embutida in (0.24, 0.28):
        with pytest.raises(ValueError, match="altura útil"):
            ca.calcular(ca.DadosCalice(cobrimento_fundo=embutida))


def test_colarinho_maior_que_a_base():
    r = ca.calcular(ca.DadosCalice(lado_x=0.80))
    assert [v.nome for v in r.verificacoes if not v.ok] == ["Base em volta do colarinho, direção x"]


@pytest.mark.parametrize("montagem", [0.0, 150.0])
def test_contorno_em_uso_que_passa_da_borda_avisa(montagem):
    """Sapata de 3,50 com o pilar a 80 cm do centro: o contorno em uso não fecha; o da montagem, menor, fecha e não cala o aviso."""
    r = ca.calcular(ca.DadosCalice(hx=0.5, hy=0.5, interface=ca.CHAVES, colarinho=0.65, altura=0.70, altura_borda=0.30, lado_x=1.9, lado_y=3.5,
                                   bordas=(0.95, 2.55, 1.75, 1.75), fck=30.0, n_montagem=montagem, cargas=(ca.Carga(2500.0),)))
    assert any("não foi verificado" in a for a in r.avisos)
