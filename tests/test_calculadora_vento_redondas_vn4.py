"""VN.4: cilindros, cúpulas e corpos de seção constante. Oráculos: conta manual com as Tabelas 13, 14, 21 e 22 da NBR 6123:2023 e integrais fechadas."""
import math
from dataclasses import replace

import pytest

from estructo.cargas import calculadora_vento as cv
from estructo.cargas import vento_redondas as vr
from estructo.cargas.vento_cobertura import ForaDaTabela

SILO = cv.DadosVento(tipo=cv.CILINDRO, largura=10.0, altura=12.0, flecha=2.0)


def um(d):
    r = cv.calcular(d)
    assert len(r.incidencias) == 1
    return r, r.incidencias[0]


def forca(i, nome):
    return next(f.valor for f in i.forcas if f.nome == nome)


def cpe(i, nome):
    return next(z.ce for z in i.zonas if z.nome == nome)


def q_da_norma(z, bm=1.0, p=0.085, fr=1.0, v0=40.0):
    return 0.613e-3 * (v0 * bm * fr * (z / 10) ** p) ** 2


# --- pressões e arrasto do cilindro ------------------------------------------------------------------------------------
def test_pressoes_da_parede_e_a_interpolacao():
    # 12/10 = 1,2: coluna de até 2,5. Com 62,5 m, h/d = 6,25: meio caminho entre 2,5 e 10 → β = 80°, liso: (1,3 + 1,45)/2 = 1,375; rugoso: 1,125
    _r, i = um(SILO)
    assert (cpe(i, "Parede, β = 0°"), cpe(i, "Parede, β = 80°"), cpe(i, "Parede, β = 180°")) == (1.0, -1.3, -0.25)
    _r, alto = um(replace(SILO, altura=62.5))
    assert cpe(alto, "Parede, β = 80°") == pytest.approx(-1.375)
    _r, rugoso = um(replace(SILO, altura=62.5, superficie=vr.RUGOSA_2))
    assert cpe(rugoso, "Parede, β = 80°") == pytest.approx(-1.125)


def test_forcas_do_silo_a_mao():
    # classe A, categoria II: bm 1, p 0,085. q(12) no corpo, q(14) na cobertura; Re alto, h/d 1,2 → Ca 0,5; cone de frente 10·2/2 = 10 m²
    _r, i = um(SILO)
    corpo, cobertura = 0.5 * q_da_norma(12) * 120, 0.5 * q_da_norma(14) * 10
    assert forca(i, "Arrasto") == pytest.approx(corpo) and forca(i, "Arrasto na cobertura") == pytest.approx(cobertura)
    # a sucção maior a barlavento também tomba: no cone, cpe linear em x; a parte ímpar vale −(B − S)/2·x/r, e ∫ x² dA = πr⁴/4.
    # f/d 0,2 e h/d 1: 0,9 da linha de 1/6 e 0,1 da de 1/2 → B = −1,4·0,9 + 0,8·0,1 = −1,18; S = −0,4·0,9 − 0,5·0,1 = −0,41
    succao = (1.18 - 0.41) / 2 * math.pi * 5 ** 3 / 4 * q_da_norma(14)
    assert forca(i, "Momento da sucção na cobertura") == pytest.approx(succao, rel=1e-3)
    assert forca(i, "Momento no nível do terreno") == pytest.approx(corpo * 6 + cobertura * 13 + succao, rel=1e-4)


def test_cobertura_alta_leva_a_soma_das_pressoes():
    # d 10, h 5, f 5: B 0,8 e S −0,4 → horizontal = 1,2/4 = 0,30·q·planta, mais que 0,5·q na meia-lua de 39,3 m²; a sucção não tomba, B é pressão
    _r, i = um(replace(SILO, altura=5.0, flecha=5.0, cobertura=cv.TOPO_CUPULA))
    f = 0.3 * q_da_norma(10) * math.pi * 25
    assert forca(i, "Arrasto na cobertura") == pytest.approx(f, rel=2e-3)
    assert forca(i, "Momento no nível do terreno") == pytest.approx(0.5 * q_da_norma(5) * 50 * 2.5 + f * 7.5, rel=2e-3)


def test_trechos_de_altura():
    # chaminé de 1,5 × 30 m, classe B (Fr 0,98; bm 1,0; p 0,09), h/d = 20 → Ca 0,6; três trechos com o q do topo de cada um
    _r, i = um(cv.DadosVento(tipo=cv.CILINDRO, largura=1.5, altura=30.0, cobertura=cv.TOPO_ABERTO, trechos=3))
    f = [0.6 * q_da_norma(z, 1.0, 0.09, 0.98) * 15 for z in (10, 20, 30)]
    assert [x.valor for x in i.forcas[:3]] == [pytest.approx(x) for x in f]
    assert forca(i, "Arrasto total") == pytest.approx(sum(f))
    assert forca(i, "Momento no nível do terreno") == pytest.approx(5 * f[0] + 15 * f[1] + 25 * f[2])
    assert i.cpis == (-0.8,)


def test_tabela_14_e_o_reynolds():
    liso = vr.CILINDRO[vr.LISA]
    assert vr.ca(liso, 5, 3e5) == 0.8 and vr.ca(liso, 5, 5e5) == 0.5
    assert vr.ca(liso, 5, 3.85e5) == pytest.approx(0.65)                    # meio caminho entre 3,5 e 4,2
    assert vr.ca(liso, 3.5, 1e5) == pytest.approx(0.75)                     # entre h/d 2 e 5
    assert vr.ca(liso, 40, 1e5) == pytest.approx(1.1)                       # 20/40: meio caminho entre 20 e o infinito
    assert vr.ca(liso, math.inf, 1e5) == 1.2 and vr.ca(liso, 0.2, 1e5) == 0.7
    assert all(len(v) == 7 for s in (*vr.SECOES.values(),) for _re, v in s.linhas) and len(vr.SECOES) == 18


def test_vento_mais_fraco_pode_dar_mais_forca():
    # d = 0,1 m, infinito, liso: Re 3,5·10⁵ a 50 m/s, com Ca 1,2; a 60 m/s (4,2·10⁵), Ca 0,6. 1,2·50² = 3000 passa de 0,6·60² = 2160.
    # entre as duas, Ca = 1,2 − 0,06(V − 50) = 4,2 − 0,06V; o máximo de Ca·V² seria em 2·4,2/(3·0,06) = 46,7 < 50, então fica em 50
    ca, v = vr.pior_arrasto(vr.CILINDRO[vr.LISA], math.inf, 0.1, 60.0)
    assert v == pytest.approx(50.0) and ca == pytest.approx(1.2)
    varredura = max(vr.ca(vr.CILINDRO[vr.LISA], math.inf, 70000 * x / 1000 * 0.1) * (x / 1000) ** 2 for x in range(1000, 60001, 10))
    assert ca * v ** 2 == pytest.approx(varredura, rel=1e-6)
    ca, v = vr.pior_arrasto(vr.CILINDRO[vr.LISA], math.inf, 0.1, 100.0)      # 0,6·100² = 6000: manda Vk
    assert v == 100.0 and ca == pytest.approx(0.6)
    for secao in vr.SECOES.values():                                        # contra a varredura, em todas as seções
        for razao, l1 in ((0.7, 0.13), (12.0, 0.2), (math.inf, 0.35)):
            ca, v = vr.pior_arrasto(secao.linhas, razao, l1, 45.0)
            pior = max(vr.ca(secao.linhas, razao, 70000 * x / 100 * l1) * (x / 100) ** 2 for x in range(1, 4501))
            assert v <= 45.0 and pior * (1 - 1e-9) <= ca * v ** 2 <= pior * (1 + 1e-3)


def test_cilindro_fino_so_da_forcas():
    # d = 0,1 m a 40 m/s: Re = 2,8·10⁵, abaixo do limite de 6.2.1
    r, i = um(cv.DadosVento(tipo=cv.CILINDRO, largura=0.1, altura=10.0, cobertura=cv.TOPO_ABERTO))
    assert i.zonas == () and r.locais == () and any("420 000" in a for a in r.avisos) and forca(i, "Arrasto") > 0


# --- relação altura ÷ diâmetro -----------------------------------------------------------------------------------------
def test_razao_com_extremos_livres():
    # tanque deitado de 9 × 2,5 m a 3 m do chão: metade do comprimento, 4,5/2,5 = 1,8; encostado de um lado, 3,6
    d = cv.DadosVento(tipo=cv.CILINDRO, largura=2.5, comprimento=9.0, afastamento=3.0, eixo_horizontal=True)
    assert cv.razao_do_corpo(d)[0] == pytest.approx(1.8)
    assert cv.razao_do_corpo(replace(d, extremos=cv.UM_LIVRE))[0] == pytest.approx(3.6)
    assert cv.razao_do_corpo(replace(d, extremos=cv.CONFINADO))[0] == math.inf
    r, i = um(d)
    f = 0.5 * q_da_norma(5.5) * 22.5                                         # topo a 5,5 m; Ca 0,5
    assert forca(i, "Arrasto") == pytest.approx(f) and forca(i, "Arrasto por metro de eixo") == pytest.approx(f / 9)
    with pytest.raises(ForaDaTabela, match="distância livre"):
        cv.calcular(replace(d, afastamento=1.0))


def test_reservatorio_elevado():
    # vão livre de 12 m ≥ diâmetro: metade da altura; vão de 3 m, menor que o diâmetro: a altura inteira, com aviso
    d = replace(SILO, largura=8.0, altura=6.0, afastamento=12.0)
    assert cv.razao_do_corpo(d)[0] == pytest.approx(0.375) and cv.razao_do_corpo(replace(d, afastamento=3.0))[0] == pytest.approx(0.75)
    r, i = um(replace(d, cobertura=cv.TOPO_ABERTO))
    assert forca(i, "Momento no nível do terreno") == pytest.approx(forca(i, "Arrasto") * 15) and any("torre" in a for a in r.avisos)


def test_topo_aberto():
    # 6.3.2.3: −0,8 a partir de h/d 0,3 e −0,5 abaixo. A parede de barlavento leva 1,0 + 0,8 = 1,8·q da classe A
    r, i = um(replace(SILO, cobertura=cv.TOPO_ABERTO))
    assert i.cpis == (-0.8,) and not [z for z in i.zonas if z.face == cv.TELHADO] and any("8 diâmetros" in a for a in r.avisos)
    assert max(l.pressao for l in r.locais) == pytest.approx(1.8 * q_da_norma(12))
    assert um(replace(SILO, cobertura=cv.TOPO_ABERTO, altura=2.9))[1].cpis == (-0.5,)


def test_topo_aberto_elevado_leva_os_dois_cpi():
    # 4/8 = 0,5 pela altura inteira (−0,8) e 0,25 pela metade (−0,5)
    assert um(replace(SILO, cobertura=cv.TOPO_ABERTO, largura=8.0, altura=4.0, afastamento=8.0))[1].cpis == (-0.8, -0.5)


def test_cobertura_do_reservatorio_elevado_conta_a_altura_do_terreno():
    # Figura 10: h até a borda, 14/8 > 1 → linha de h/d = 1 com f/d = 1/6
    r, i = um(cv.DadosVento(tipo=cv.CILINDRO, largura=8.0, altura=2.0, flecha=8 / 6, cobertura=cv.TOPO_CUPULA, afastamento=12.0))
    assert [z.ce for z in i.zonas if z.face == cv.TELHADO][::2] == [pytest.approx(x) for x in (-1.4, -1.1, -0.4)]


def test_aviso_de_vortices_conta_a_cobertura_e_a_torre():
    for troca, avisa in (({"altura": 58.0, "flecha": 5.0}, True), ({"largura": 4.0, "altura": 6.0, "afastamento": 24.0}, True), ({"altura": 40.0}, False)):
        assert any("vórtices" in a for a in cv.calcular(replace(SILO, **troca)).avisos) == avisa


# --- cúpulas -----------------------------------------------------------------------------------------------------------
def test_cupula_sobre_cilindro_pela_tabela_22():
    assert vr.cupula_no_cilindro(0.5, 0.5) == pytest.approx((0.8, -1.7, -0.4))
    assert vr.cupula_no_cilindro(0.1, 1.0) == pytest.approx((-1.7, -0.8, -0.4))
    # f/d = 1/3, meio caminho entre 1/6 e 1/2, h/d = 1/4: (−0,1 + 0,9)/2, (−0,9 − 1,5)/2, −0,4
    assert vr.cupula_no_cilindro(1 / 3, 0.25) == pytest.approx((0.4, -1.2, -0.4))
    # h/d = 0,625, meio caminho entre 1/4 e 1, f/d = 1/6
    assert vr.cupula_no_cilindro(1 / 6, 0.625) == pytest.approx((-0.75, -1.0, -0.4))


def test_resultantes_por_integral_fechada():
    # pressão igual em toda a cúpula: a resultante é a pressão na planta e não sobra força horizontal
    for f, cone in ((0.3, False), (1.0, False), (0.4, True)):
        cima, vento, momento = vr.resultantes((-0.7, -0.7, -0.7), 2.0, f, cone)
        assert cima == pytest.approx(0.7, rel=1e-3) and vento == pytest.approx(0.0, abs=1e-9) and momento == pytest.approx(0.0, abs=1e-9)
    # hemisfério com cpe = topo + (borda − topo)·|θ|/(π/2), θ medido no plano do vento: a média de |θ| na planta é (4/π)·(π²/16 − 1/4)
    media = (4 / math.pi) * (math.pi ** 2 / 16 - 0.25) / (math.pi / 2)
    assert vr.resultantes((0.6, -1.0, -0.2), 2.0, 1.0)[0] == pytest.approx(1.0 - (1.6 + 0.8) / 2 * media, rel=2e-3)
    # horizontal: a fatia dx do hemisfério tem área π·dx (Arquimedes) e normal n = x = sen θ; com a diferença Δ das bordas,
    # F/π = Δ·(2/π)·∫ θ·sen θ·cos θ dθ, de 0 a π/2, = Δ·(2/π)·(π/8) = Δ/4
    assert vr.resultantes((0.6, -1.0, -0.2), 2.0, 1.0)[1] == pytest.approx(0.8 / 4, rel=2e-3)
    # momento da parte vertical: −Δ/2·(2/π)·∫ θ·x·2√(1 − x²) dx = −Δ·8/(9π), sobre π·d: −Δ·4/(9π²)
    assert vr.resultantes((0.6, -1.0, -0.2), 2.0, 1.0)[2] == pytest.approx(-0.8 * 4 / (9 * math.pi ** 2), rel=2e-3)


def test_distribuicao_da_cupula_fecha_com_o_cs_da_norma():
    # faixa medida, não oráculo: a sustentação da distribuição linear fica entre 0,97 e 1,5 vezes a do Cs da Tabela 21: serve para as pressões; a força usa o Cs
    for f_d in vr.TABELA_21:
        cpes, cs = vr.cupula_no_terreno(f_d)
        assert 0.97 <= vr.resultantes(cpes, 1.0, f_d)[0] / cs <= 1.5


def test_cupula_no_terreno():
    # d = 20, f = 5: +0,4 e −0,6; Cs 0,3; q a 5 m; planta 314,16 m²; cpi 0
    _r, i = um(cv.DadosVento(tipo=cv.CUPULA, largura=20.0, flecha=5.0))
    assert [z.ce for z in i.zonas] == [pytest.approx(x) for x in (0.4, -0.1, -0.6, -0.5, -0.4)]
    assert forca(i, "Arrancamento da cobertura") == pytest.approx(0.3 * q_da_norma(5) * math.pi * 100)
    # f/d = 3/8, meio caminho entre 1/4 e 1/2
    assert vr.cupula_no_terreno(0.375) == ((pytest.approx(0.5), pytest.approx(-0.8), -0.4), pytest.approx(0.4))
    with pytest.raises(ForaDaTabela):
        cv.calcular(cv.DadosVento(tipo=cv.CUPULA, largura=20.0, flecha=1.0))


# --- corpos de seção constante -----------------------------------------------------------------------------------------
def test_corpo_de_secao_constante():
    # octógono de 1 m × 5 m: Ca 1,2; q a 5 m
    _r, i = um(cv.DadosVento(tipo=cv.CORPO, largura=1.0, altura=5.0))
    assert forca(i, "Arrasto") == pytest.approx(1.2 * q_da_norma(5) * 5) and i.zonas[0].ce == pytest.approx(1.2)


def test_contornos_tem_a_dimensao_que_recebe_o_vento():
    for chave, s in vr.SECOES.items():
        pontos = vr.contorno(chave)
        larg = max(y for _x, y in pontos) - min(y for _x, y in pontos)
        if s.forma in (vr.PONTA, vr.BASE):                                   # ℓ1 vai ao vértice: os dois cantos recuam r·(cotg 30° − 1) cada um
            assert larg == pytest.approx(1 - 2 * s.raio * (math.sqrt(3) - 1), abs=1e-6)
        else:
            assert larg == pytest.approx(1.0, abs=1e-6)
        if s.forma in (vr.ELIPSE, vr.RETANGULO):
            assert max(x for x, _y in pontos) - min(x for x, _y in pontos) == pytest.approx(s.l2)


# --- entrada -----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("troca, texto", [({"aberturas": cv.DOMINANTE}, "aberturas"), ({"secao": "x"}, "opção"), ({"trechos": 0}, "trechos"), ({"flecha": 6.0}, "metade"),
                                          ({"afastamento": -1.0}, "afastamento"), ({"cobertura": cv.TOPO_CUPULA, "flecha": 0.0}, "flecha"),
                                          ({"relevo": cv.TALUDE, "desnivel": 0.0}, "desnível"), ({"tipo": cv.CUPULA, "flecha": 1e-300}, "flecha")])
def test_entrada_invalida(troca, texto):
    with pytest.raises(ValueError, match=texto):
        cv.calcular(replace(SILO, **troca))


def test_arquivo_vai_e_volta():
    d = replace(SILO, eixo_horizontal=True, afastamento=20.0, trechos=4, superficie=vr.RUGOSA_8, extremos=cv.UM_LIVRE)
    assert cv.de_texto(cv.para_texto(d)) == d
