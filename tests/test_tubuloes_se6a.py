"""SE.6a: tubulão e bases no solo. Oráculos: contas à mão e integração numérica independente."""
import math

import numpy as np
import pytest

from estructo.fundacoes import kv_nspt
from estructo.fundacoes import tubuloes as tb
from estructo.fundacoes.estacas.calculadora import CamadaSolo
from estructo.fundacoes.estacas.fundacalc import armadura as ar
from estructo.fundacoes.estacas.fundacalc import parametros as pm
from estructo.fundacoes.interacao import armadura_fuste as af
from estructo.fundacoes.interacao import bases as bs
from estructo.fundacoes.interacao import discretizada as di
from estructo.fundacoes.interacao import perfis, profundas

KGF_CM2 = 98.0665


def furo(nome="SP-01", n=12.0, fim=25, solo="Argila", **k):
    return perfis.Perfil(nome, (CamadaSolo(0.0, float(fim), solo),), tuple((float(z), float(n)) for z in range(1, fim + 1)), **k)


def tubulao(**k):
    return tb.Tubulao(**{"fuste": 1.00, "base": 1.80, "comprimento": 8.00, "altura_base": 1.20, "rodape": 0.25, **k})


# ------------------------------------------------------------------------------------------------ geometria
def test_volume_peso_e_angulo():
    """Fuste π·1²/4·6,8 = 5,3407; rodapé π·1,8²/4·0,25 = 0,6362; tronco π/12·0,95·(1,8² + 1,8 + 1) = 1,5022: 7,4791 m³ e
    187,0 kN. β = arctg(0,95/0,40) = 67,2°."""
    t = tubulao()
    assert t.volume == pytest.approx(7.4791, abs=1e-4)
    assert t.peso == pytest.approx(186.98, abs=0.01)
    assert t.beta == pytest.approx(67.17, abs=0.01)
    reto = tubulao(base=1.00, altura_base=0.0, rodape=0.0)
    assert reto.volume == pytest.approx(math.pi * 0.25 * 8.0) and reto.beta == 90.0


def test_altura_da_base_com_60_graus():
    """0,20 + tg 60°·(2,0 − 1,0)/2 = 1,066 → 1,10 m."""
    assert tb.altura_da_base(1.0, 2.0) == pytest.approx(1.10)
    assert tb.altura_da_base(1.0, 1.0) == pytest.approx(0.20)


def test_conferencias_da_norma():
    assert tb.conferir(tubulao()) == []
    faltas = tb.conferir(tubulao(fuste=0.80, base=3.0, comprimento=15.0, rodape=0.10), cabeca=0.5)
    assert [f.referencia for f in faltas] == ["NBR 6122:2022, 8.2.3.6.1"] * 2 + ["NR-18, 18.7.2.17", "NR-18, 18.7.2.16"]
    assert "15,50 m de profundidade" in faltas[-1].texto
    assert tb.conferir(tubulao(comprimento=20.0), manual=False) == []
    assert "1,90 m de altura" in tb.conferir(tubulao(altura_base=1.90), manual=False)[0].texto


@pytest.mark.parametrize("erro", [{"base": 0.70}, {"rodape": 1.30}, {"comprimento": 1.20}, {"altura_base": 0.0, "rodape": 0.0},
                                  {"fuste": math.nan}])
def test_medidas_impossiveis(erro):
    with pytest.raises(ValueError):
        tubulao(**erro)


# ------------------------------------------------------------------------------------------------ contato
def test_contato_no_nucleo_central():
    """D = 2 m, N = 1000 kN, M = 100 kN·m: N/A = 318,31 kPa; M/W = 100·32/(π·8) = 127,32 kPa."""
    c = tb.contato(2.0, 1000.0, -100.0)
    assert (c.qmax, c.qmin, c.fracao) == pytest.approx((445.63, 190.99, 1.0), abs=0.01)
    limite = tb.contato(2.0, 1000.0, 250.0)                      # e = D/8
    assert limite.qmin == pytest.approx(0.0, abs=1e-9)
    assert tb.contato(2.0, 1000.0, 250.0 + 1e-6).qmax == pytest.approx(limite.qmax, rel=1e-4)


def test_contato_com_meia_base_comprimida():
    """Linha neutra no centro: N = k·∫x = k·2R³/3 e M = k·∫x² = k·πR⁴/8, logo e = 3πR/16 e qmáx = k·R = 1,5·N/R²."""
    r, n = 1.25, 800.0
    c = tb.contato(2.0 * r, n, n * 3.0 * math.pi * r / 16.0)
    assert c.fracao == pytest.approx(0.5) and c.neutra == pytest.approx(0.0, abs=1e-9)
    assert c.qmax == pytest.approx(1.5 * n / r ** 2)


@pytest.mark.parametrize("e", [0.05, 0.30, 0.45, 0.70, 0.90])
def test_equilibrio_do_contato_por_integracao(e):
    """A pressão devolvida, integrada em faixas do círculo, dá de volta N e M."""
    base, n = 2.0, 500.0
    c = tb.contato(base, n, n * e)
    xs = (np.arange(200000) + 0.5) / 100000.0 - 1.0
    q = np.array([c.pressao(x, base) for x in xs[::20]])
    cordas = 2.0 * np.sqrt(1.0 - xs[::20] ** 2)
    assert (q * cordas).sum() * 2e-4 == pytest.approx(n, rel=1e-3)
    assert (q * cordas * xs[::20]).sum() * 2e-4 == pytest.approx(n * e, rel=1e-3)


def test_base_que_nao_se_sustenta():
    for n, m in ((-10.0, 0.0), (100.0, 100.0)):
        with pytest.raises(ValueError):
            tb.contato(2.0, n, m)
        assert not tb.verificar_base(tubulao(base=2.0), n, m, 300.0).atende


def test_verificacao_e_vento():
    """445,63 kPa: 1,114 de 400 e 0,969 de 400·1,15. Com 2/3 da área no limite, a borda pode folgar e a base não atender."""
    t = tubulao(base=2.0)
    assert tb.verificar_base(t, 1000.0, 100.0, 400.0).aproveitamento == pytest.approx(1.1141, abs=1e-4)
    assert tb.verificar_base(t, 1000.0, 100.0, 400.0, vento=True).atende
    levanta = tb.verificar_base(t, 100.0, 58.9, 1e4)
    assert levanta.aproveitamento < 0.1 and not levanta.atende


def test_base_necessaria_e_a_menor():
    """1500 kN e 400 kPa com o peso: a de 5 cm a menos passa da tensão. À mão, 1500 + 25·V ≤ 400·A."""
    t = tb.base_necessaria(1.0, 9.0, 1500.0, 0.0, 400.0)
    assert (1500.0 + t.peso) / t.area <= 400.0 and t.beta >= 60.0
    menor = tb.Tubulao(1.0, t.base - 0.05, 9.0, tb.altura_da_base(1.0, t.base - 0.05))
    assert (1500.0 + menor.peso) / menor.area > 400.0
    assert tb.base_necessaria(1.0, 9.0, 15000.0, 0.0, 200.0) is None
    assert tb.base_necessaria(0.92, 9.0, 100.0, 0.0, 400.0).base == 0.92


# ------------------------------------------------------------------------------------------------ fuste
def test_tabela_do_tubulao_nao_mexe_nas_estacas():
    par = tb.parametros_do_fuste()
    assert (par.tipos[tb.TIPO]["fck"], par.tipos[tb.TIPO]["gama_c"]) == (25.0, 2.2)
    assert tb.TIPO not in pm.TIPOS_PADRAO and pm.TIPOS_PADRAO[pm.ESC_SECO]["gama_c"] == 3.1


def test_fuste_pouco_carregado_leva_a_armadura_minima():
    """800 kN num fuste de 0,90 m: 1,26 MPa < 5,0, armadura em 3,0 m com 0,4 % de 6361,7 cm² = 25,4 cm²."""
    par, t = tb.parametros_do_fuste(), tubulao(fuste=0.90)
    res = tb.fuste_para_armar(t, par, 800.0)
    assert (res.estrutural.fck, res.estrutural.gama_c) == (25.0, 2.2) and not res.estrutural.precisa_armar
    assert res.estrutural.sigma == pytest.approx(1.2575, abs=1e-4)
    gaiola = ar.Armadura(cobrimento_cm=5.0, comprimento_m=3.0, barras_min=6, n_barras=6)
    a = ar.armadura_minima(res, gaiola, par, ar.Cargas(fz=800.0), None, None)
    assert a.as_cm2 >= 25.44 and ar.comprimento_minimo(res, par, False)[0] == 3.0
    cheio = tb.fuste_para_armar(t, par, 5.1 * 1000.0 * math.pi * 0.2025)
    assert cheio.estrutural.precisa_armar and ar.comprimento_minimo(cheio, par, False)[0] == pytest.approx(8.0)


def test_fuste_com_os_esforcos_do_modelo():
    """Momento e força na cabeça pelo modelo de molas até a armadura: MRd do arranjo cobre o maior momento de cálculo."""
    t, p = tubulao(fuste=1.0, base=2.0), furo()
    f = profundas.tubulao(p, t.fuste, t.base, 0.0, t.comprimento)
    s = di.Subestrutura([di.Estaca(0.0, 0.0, f)], (0.0, 0.0, 0.0), 0.0)
    e = s.esforcos(s.deslocamentos([140.0, 0.0, -1400.0, 0.0, 700.0, 0.0]))
    par = tb.parametros_do_fuste()
    r = af.dimensionar(tb.fuste_para_armar(t, par, 1000.0), par, e, 1000.0, 1000.0, 3.0)
    assert r.adotada is not None and af.razao(r) <= 1.0
    assert 3.0 <= r.adotada.comprimento_m <= t.comprimento


def test_concreto_abaixo_do_c25():
    with pytest.raises(ValueError, match="C25"):
        tb.fuste_para_armar(tubulao(), tb.parametros_do_fuste(), 100.0, fck=20.0)


# ------------------------------------------------------------------------------------------------ bases no solo
def base(nome="T1", x=0.0, y=0.0, diametro=2.0, cota=-9.0):
    return bs.Base.circular(nome, x, y, cota, diametro)


def test_solo_pela_media_das_sondagens():
    """Furos a 3 m e a 1 m: pesos 1/4 e 3/4. Tubulão N/4: 12/4 = 3 e 20/4 = 5 kgf/cm², média 4,5; sapata N/5: 3,6 kgf/cm²."""
    furos = [furo("A", 12.0, x=3.0), furo("B", 20.0, x=-1.0)]
    s = bs.solo(base(), furos)
    assert s.tensao == pytest.approx(4.5 * KGF_CM2) and s.regra == kv_nspt.N4
    sapata = bs.Base("S1", 0.0, 0.0, -2.0, 1.5, 2.0)
    assert bs.solo(sapata, furos).tensao == pytest.approx(3.6 * KGF_CM2)
    digitado = bs.solo(base(), furos, kv=5e4, tensao=300.0)
    assert (digitado.kv, digitado.tensao) == (5e4, 300.0)


def test_aviso_de_crv_alto():
    """O recalque elástico médio com 1 kPa × CRV: com o dobro do CRV que iguala os dois, sai o aviso; com ele, não."""
    [m] = bs.solo(base(), [furo()], kv=1.0).meios
    igual = 1.0 / m.medio
    assert not bs.solo(base(), [furo()], kv=1.9 * igual).avisos
    assert "2,1 vezes" in bs.solo(base(), [furo()], kv=2.1 * igual).avisos[0]


def test_recalque_da_base_sozinha_e_o_das_molas():
    """q ÷ CRV na média da base, retangular girada ou circular."""
    for b in (base(), bs.Base("S1", 4.0, -2.0, -2.0, 1.2, 3.0, 30.0)):
        s = bs.solo(b, [furo()], kv=40000.0)
        assert bs.recalques([b], [s], [[600.0], [-600.0]])[:, 0] == pytest.approx([600.0 / b.area / 40000.0, 0.0])


def test_bacia_longe_da_base_contra_a_carga_concentrada():
    """Boussinesq: a carga Q na superfície recalca w(r, z) = Q(1 + ν)/(2πE)·[z²/R³ + 2(1 − ν)/R]. A camada até H encurta w(0) − w(H). A razão entre o
    ponto distante e a média da própria base não depende de Q nem de E. A média com 1 kPa usa o E da argila com N = 12: 80 kgf/cm²."""
    b, p = base(diametro=2.0), furo()
    s = bs.solo(b, [p], kv=40000.0)
    [m] = s.meios
    h, nu = m.limite - m.prof, m.camadas[-1].nu

    def w(r):
        alto = np.sqrt(r ** 2 + h ** 2)
        return 2.0 * (1.0 - nu) / r - h ** 2 / alto ** 3 - 2.0 * (1.0 - nu) / alto
    n = 40
    t = ((np.arange(n) + 0.5) / n - 0.5) * b.bx
    fonte = np.array([(x, y) for x in t for y in t])
    alvo = np.array([(x, y) for x in t[::5] + 0.013 for y in t[::5] + 0.017])
    dist = np.hypot(*(alvo[:, None] - fonte[None]).transpose(2, 0, 1))
    media = w(dist).mean()
    assert m.medio == pytest.approx((1.0 + nu) / (2.0 * math.pi * 80.0 * KGF_CM2) * media * b.area, rel=0.03)
    longe = w(np.hypot(*(np.array([4.0, 1.0]) - fonte).T)).mean()
    obtido = bs.bacia([b], [s], [[500.0]], [(4.0, 1.0)])[0, 0] / (500.0 / b.area / 40000.0)
    assert obtido == pytest.approx(longe / media, rel=0.03)


def test_bacia_soma_as_bases_e_as_vizinhas_recalcam_mais():
    p = furo()
    bases = [base("T1"), base("T2", x=4.0), bs.Base("S1", 8.0, 0.0, -2.0, 2.0, 2.0)]
    solos = [bs.solo(b, [p], kv=30000.0) for b in bases]
    pts = [(1.0, 1.0), (3.0, 0.0), (20.0, 5.0)]
    junto = bs.bacia(bases, solos, [[800.0, 900.0, 300.0]], pts)
    partes = sum(bs.bacia([b], [s], [[q]], pts) for b, s, q in zip(bases, solos, (800.0, 900.0, 300.0)))
    assert junto == pytest.approx(partes)
    w = bs.recalques(bases, solos, [[800.0, 900.0, 300.0]])[0]
    assert w[1] > 900.0 / bases[1].area / 30000.0 and w[1] > w[0]
    assert bs.recalques(bases[:1], solos[:1], [[800.0]])[0, 0] < w[0]


def test_vizinha_nunca_levanta_a_base():
    """Rocha a 1 m da base: na camada rasa a solução elástica dá levantamento ao lado da carga, que não entra."""
    camadas = (CamadaSolo(0.0, 10.0, "Argila"), CamadaSolo(10.0, 20.0, pm.ROCHA_SA))
    p = perfis.Perfil("SP-01", camadas, tuple((float(z), 12.0) for z in range(1, 21)))
    bases = [base("T1"), base("T2", x=2.4, diametro=1.2)]
    solos = [bs.solo(b, [p], kv=40000.0) for b in bases]
    so, junto = bs.recalques(bases, solos, [[0.0, 60.0], [1200.0, 60.0]])[:, 1]
    assert junto >= so
    assert bs.bacia(bases[:1], solos[:1], [[1200.0]], [(x, 0.0) for x in range(30)]).min() >= 0.0


def test_base_girada():
    """Um ponto ao lado da sapata girada de 90° é o ponto trocado da sapata sem giro."""
    p = furo()
    reta, girada = (bs.Base("S", 1.0, 2.0, -2.0, 1.0, 3.0, a) for a in (0.0, 90.0))
    w = [bs.bacia([b], [bs.solo(b, [p], kv=3e4)], [[400.0]], [q])[0, 0] for b, q in ((reta, (1.4, 4.0)), (girada, (-1.0, 2.4)))]
    assert w[0] == pytest.approx(w[1])


def test_base_na_rocha_so_recalca_ela():
    camadas = (CamadaSolo(0.0, 8.0, "Argila"), CamadaSolo(8.0, 20.0, pm.ROCHA_SA))
    p = perfis.Perfil("SP-01", camadas, tuple((float(z), 12.0) for z in range(1, 21)))
    b = base()
    s = bs.solo(b, [p], tensao=1500.0)
    w = bs.bacia([b], [s], [[2000.0]], [(0.0, 0.0), (3.0, 0.0)])[0]
    assert w[0] == pytest.approx(2000.0 / b.area / s.kv) and w[1] == 0.0


def test_tensoes_e_verificacao_das_bases():
    """Sapata 2 × 3 m, N = 600 kN, Mx = 60, My = 90: 100·(1 ± 6·0,1/2 ± 6·0,15/3) = 160 e 40 kPa."""
    sapata = bs.Base("S1", 0.0, 0.0, -2.0, 2.0, 3.0)
    t = bs.tensoes(sapata, 600.0, 60.0, 90.0)
    assert (t.media, t.maxima, t.minima, t.comprimida) == pytest.approx((100.0, 160.0, 40.0, 1.0))
    redonda = bs.tensoes(base(), 1000.0, 60.0, 80.0)
    assert (redonda.media, redonda.maxima) == pytest.approx((318.31, 445.63), abs=0.01)
    s = bs.solo(sapata, [furo()], tensao=150.0)
    assert not bs.verificar(sapata, s, 600.0, 60.0, 90.0, 0.005, 0.025).atende
    assert bs.verificar(sapata, s, 600.0, 60.0, 90.0, 0.005, 0.025, vento=True).atende
    assert not bs.verificar(sapata, s, 600.0, 60.0, 90.0, 0.030, 0.025, vento=True).atende
    assert bs.verificar(sapata, s, -5.0, 0.0, 0.0, 0.0, 0.025).tensoes is None


def test_dados_impossiveis_das_bases():
    with pytest.raises(ValueError, match="acima da boca"):
        bs.solo(base(cota=1.0), [furo()])
    with pytest.raises(ValueError, match="abaixo do fim"):
        bs.solo(base(cota=-26.0), [furo()], kv=1e4, tensao=100.0)
    with pytest.raises(ValueError, match="CRV"):
        bs.solo(base(), [furo()], kv=0.0)
    with pytest.raises(ValueError, match="tração"):
        bs.tensoes(bs.Base("S1", 0.0, 0.0, -2.0, 2.0, 3.0), -1.0, 0.0, 0.0)
