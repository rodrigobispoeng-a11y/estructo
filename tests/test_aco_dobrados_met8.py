"""MET.8: resistências dos perfis formados a frio (NBR 14762:2010). Oráculos: exemplo resolvido de compressão das notas de aula de perfis
formados a frio do portal eduCAPES (objeto 572684, Ue 250 × 85 × 25 × 2,00); Tabelas 10 e 13 da norma; flambagem global pelas faixas
finitas da MET.7, com meia-onda longa; e contas à mão feitas em cada teste."""
import math

import pytest

from estructo.aco import dobrados as d
from estructo.aco import faixas_finitas as ff
from estructo.aco import perfis_dobrados as pd
from estructo.aco import secoes
from estructo.aco.barras import NaoPrevisto
from estructo.aco.materiais import Aco, aco
from estructo.aco.parede_fina import propriedades_linha_media

A300, E = Aco("fy 300", 300.0, 400.0), 200_000.0
UE = d.secao_dobrada(pd.UE, 0.250, 0.085, 0.002, 0.025)
PLACA = math.pi ** 2 * E / 12 / (1 - 0.3 ** 2)
BARRAS = {f: d.secao_dobrada(f, *(v / 1000 for v in m)) for f, m in {
    pd.U: (150, 60, 3), pd.UE: (200, 75, 2, 25), pd.Z: (150, 50, 3), pd.ZE: (200, 75, 2, 20), pd.CARTOLA: (100, 80, 2.65, 25)}.items()}


def _valor(r, nome):
    return dict(r.modos)[nome]


def test_propriedades_e_compressao_do_exemplo_resolvido():
    s = UE
    assert [s.area * 1e4, s.ix * 1e8, s.iy * 1e8, s.j * 1e8, -s.x0 * 100, s.r0 * 100] == pytest.approx(
        [9.14, 871.52, 88.98, 0.12, 6.09, 11.93], rel=0.02)
    assert s.cw * 1e12 == pytest.approx(11477, rel=0.03)                   # o exemplo usa as expressões de cantos vivos
    r = d.compressao(s, A300, 2.40, 1.20, 1.20)
    assert r.passo("Ne") == pytest.approx(984.96, rel=0.02)
    assert [r.passo("λ0"), r.passo("χ"), r.passo("λp"), r.passo("Aef")] == pytest.approx([0.528, 0.890, 2.021, 4.76], rel=0.015)
    assert r.rd == pytest.approx(105.91, rel=0.01) and r.modo == "Flexo-torção"
    assert r.passo("Nl") == pytest.approx(59.72, rel=0.03)                 # Tabela 10 contra as faixas finitas
    # o exemplo lê 143,87 kN na curva distorcional; daqui saem 4 % a menos
    assert _valor(r, "Flambagem distorcional") == pytest.approx(128.81, rel=0.03)


@pytest.mark.parametrize("forma, caso, tabela", [
    (pd.U, "N", (4.52, 4.33, 3.71, 2.88, 2.17, 1.67, 1.32, 1.06, 0.88)),
    (pd.UE, "N", (6.04, 5.73, 5.55, 5.40, 5.26, 5.11, 4.89, 4.56, 4.10)),
    (pd.UE, "x+", (32.0, 29.3, 24.8, 18.7, 13.6, 10.2, 7.9, 6.2, 5.1)),
    (pd.Z, "x+", (18.4, 9.6, 5.6, 3.6, 2.6, 1.9, 1.5, 1.2, 1.0))])
def test_flambagem_local_igual_as_tabelas_da_norma(forma, caso, tabela):
    """Tabelas 10 e 13, com bf/bw de 0,2 a 1,0; chapa fina, para a dobra não pesar."""
    for k, eta in zip(tabela, (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0)):
        s = d.secao_dobrada(forma, 0.2, 0.2 * eta, 0.001, 0.04 if forma == pd.UE else 0.0)
        assert d.criticos(s, caso).local.fator / (PLACA * (0.001 / 0.2) ** 2) == pytest.approx(k, rel=0.035), eta


def _fator_global(s, eixo, sinal, comprimento):
    """Momento crítico (MN·m) das faixas finitas na meia-onda `comprimento` (m)."""
    linha = pd.perfil_dobrado(s.forma, *(1000 * v for v in (s.h, s.b, s.tw, s.enrijecedor, s.raio_interno)))
    p = propriedades_linha_media(linha.nos, linha.paredes)
    y = {("x", 1): s.acima, ("x", -1): s.abaixo, ("y", 1): s.direita, ("y", -1): s.esquerda}[eixo, sinal]
    k = sinal / (1000 * y)
    tensao = ff.Tensao(-k * p.yg, 0.0, k) if eixo == "x" else ff.Tensao(-k * p.xg, k, 0.0)
    return ff.Secao(linha.nos, linha.paredes, tensao).fator(1000 * comprimento) * (s.ix if eixo == "x" else s.iy) / y


@pytest.mark.parametrize("forma", BARRAS)
@pytest.mark.parametrize("eixo, sinal", [("x", 1), ("x", -1), ("y", 1), ("y", -1)])
def test_momento_critico_da_barra_longa(forma, eixo, sinal):
    """9.8.2.2 e Anexo E contra as faixas finitas, com meia-onda em que só o modo global conta."""
    s = BARRAS[forma]
    comprimento = 16.0
    razao = d.momento_critico(s, eixo, sinal, comprimento) / _fator_global(s, eixo, sinal, comprimento)
    if forma in (pd.Z, pd.ZE) and eixo == "x":
        assert 0.7 < razao < 0.9                                           # o 0,5 da norma fica abaixo do elástico
    else:
        assert razao == pytest.approx(1.0, rel=0.02)


@pytest.mark.parametrize("forma", BARRAS)
def test_forca_critica_da_barra_longa(forma):
    s, comprimento = BARRAS[forma], 10.0
    linha = pd.perfil_dobrado(forma, *(1000 * v for v in (s.h, s.b, s.tw, s.enrijecedor, s.raio_interno)))
    n = ff.Secao(linha.nos, linha.paredes, ff.Tensao(1.0)).fator(1000 * comprimento) * s.area
    ne = min(v for _, v in d.forcas_de_flambagem(s, comprimento, comprimento, comprimento))
    assert ne == pytest.approx(n, rel=0.01)


def test_flexao_da_terca_a_mao():
    """Ue 200 × 75 × 25 × 2, fy = 300 MPa, travada a cada 3 m: 9.8.2.1 a 9.8.2.3 com os Ml e Mdist das faixas finitas."""
    s = BARRAS[pd.UE]
    r = d.flexao_x(s, A300, 3.0, 1.0)
    w, ml, mdist, me = (r.passo(n) for n in ("W", "Ml", "Mdist", "Me"))
    my = w * 1e-3 * 300                                                    # kN·m
    lam = math.sqrt(my / ml)
    escoamento = my * (1 if lam <= 0.673 else (1 - 0.22 / lam) / lam) / 1.10
    lam0 = math.sqrt(my / me)
    assert 0.6 < lam0 < 1.336
    chi = 1.11 * (1 - 0.278 * lam0 ** 2)
    lam = math.sqrt(chi * my / ml)
    flt = chi * my * (1 if lam <= 0.673 else (1 - 0.22 / lam) / lam) / 1.10
    lam = math.sqrt(my / mdist)
    dist = my * (1 - 0.22 / lam) / lam / 1.10
    assert [m for _, m in r.modos] == pytest.approx([escoamento, flt, dist], rel=1e-9)
    assert r.rd == pytest.approx(min(escoamento, flt, dist))
    assert w == pytest.approx(s.ix / 0.1 * 1e6, rel=1e-6)
    assert d.flexao_x(s, A300, 3.0, 1.3).rd > r.rd > d.flexao_x(s, A300, 6.0).rd


def test_flexao_no_plano_das_mesas_escoa_na_ponta():
    """U com a alma comprimida: o escoamento começa nas pontas, tracionadas, e a FLT conta com o módulo da alma."""
    s = BARRAS[pd.U]
    r = d.flexao_y(s, A300, 2.0, sinal=-1)
    assert r.passo("W") == pytest.approx(s.iy / s.direita * 1e6) and r.passo("Wc") == pytest.approx(s.iy / s.esquerda * 1e6)
    assert r.rd <= r.passo("W") * 1e-3 * 300 / 1.10 + 1e-9
    assert d.flexao_y(s, A300, 2.0).rd == min(r.rd, d.flexao_y(s, A300, 2.0, sinal=1).rd)


@pytest.mark.parametrize("forma", BARRAS)
def test_seccao_efetiva_e_resistencia_direta(forma):
    """D-3042: na compressão os dois métodos coincidem; na flexão a seção efetiva dá menos nestes perfis, no pior sentido."""
    for eixo in (d.flexao_x, d.flexao_y):
        for lb in (0.0, 1.0, 3.0, 6.0):
            efetiva, direta = eixo(BARRAS[forma], A300, lb), eixo(BARRAS[forma], A300, lb, metodo=d.MRD)
            assert efetiva.rd <= direta.rd * (1 + 1e-9)
            assert efetiva.rd >= 0.9 * direta.rd


def test_cortante_a_mao():
    """9.8.3: os três trechos, com a parte plana da alma e kv = 5."""
    for h, t, v in ((0.100, 0.003, 0.6 * 300 * 88 * 3), (0.200, 0.003, 0.65 * 9 * math.sqrt(5 * 300 * E)),
                    (0.250, 0.002, 0.905 * E * 5 * 8 / 242)):
        s = d.secao_dobrada(pd.UE, h, 0.075, t, 0.02)
        assert d.cortante_y(s, A300).rd == pytest.approx(v / 1.10 / 1000)
    cartola = BARRAS[pd.CARTOLA]
    assert d.cortante_y(cartola, A300).rd == pytest.approx(2 * 0.6 * 300 * (100 - 4 * 2.65) * 2.65 / 1.10 / 1000)
    # enrijecedores a cada altura plana: kv = 10
    s = d.secao_dobrada(pd.UE, 0.250, 0.075, 0.002, 0.02)
    assert d.cortante_y(s, A300, s.alma_plana).rd == pytest.approx(0.905 * E * 10 * 8 / 242 / 1.10 / 1000)


def test_tracao_a_mao():
    r = d.tracao(UE, A300, 7e-4, 0.8, 8e-4)
    assert [v for _, v in r.modos] == pytest.approx([UE.area * 1e6 * 300 / 1.1e3, 800 * 400 / 1.35e3, 0.8 * 700 * 400 / 1.65e3])


def test_forca_concentrada_a_mao():
    """Anexo D: reação de apoio extremo, uma mesa solta, Ue 200 × 75 × 25 × 2 com ri = t em 50 mm de apoio."""
    s = BARRAS[pd.UE]
    f = 4.3 * 4 * 300 * (1 - 0.14) * (1 + 0.35 * 5) * (1 - 0.02 * math.sqrt(96)) / 1.35 / 1000
    assert d.forca_concentrada(s, A300, 0.050, interna=False).rd == pytest.approx(f)
    interna = 15.8 * 4 * 300 * (1 - 0.23) * (1 + 0.14 * 5) * (1 - 0.01 * math.sqrt(96)) / 1.35 / 1000
    assert d.forca_concentrada(s, A300, 0.050, interna=True).rd == pytest.approx(interna)
    assert d.forca_concentrada(s, A300, 0.001, interna=True).rd == d.forca_concentrada(s, A300, 0.020, interna=True).rd
    with pytest.raises(NaoPrevisto):
        d.forca_concentrada(s, A300, 0.45, interna=True)


@pytest.mark.parametrize("forma, h, b, continua, r", [
    (pd.UE, 150, 50, False, 0.70), (pd.UE, 200, 60, False, 0.65), (pd.UE, 250, 75, False, 0.40), (pd.ZE, 250, 75, False, 0.50),
    (pd.UE, 250, 75, True, 0.60), (pd.ZE, 200, 60, True, 0.70)])
def test_terca_com_succao(forma, h, b, continua, r):
    """Tabela F.1 sobre a seção efetiva da 9.8.2.1."""
    s = d.secao_dobrada(forma, h / 1000, b / 1000, 0.002, 0.02)
    escoamento = dict(d.flexao_x(s, A300, 0.0).modos)["Início de escoamento da seção efetiva"]
    assert d.flexao_sob_telha(s, A300, 6.0, continua).rd == pytest.approx(r * escoamento)


def test_terca_fora_das_condicoes():
    for s, vao in ((BARRAS[pd.U], 6.0), (d.secao_dobrada(pd.UE, 0.2, 0.06, 0.002, 0.02), 11.0), (d.secao_dobrada(pd.UE, 0.2, 0.1, 0.002, 0.02), 6.0)):
        with pytest.raises(NaoPrevisto):
            d.flexao_sob_telha(s, A300, vao)


def test_inercia_para_as_flechas():
    s = BARRAS[pd.UE]
    ml = d.flexao_x(s, A300, 0.0).passo("Ml")
    assert d.inercia_efetiva(s, 0.4 * ml) == s.ix                          # λ = 0,632
    assert d.inercia_efetiva(s, ml) == pytest.approx(0.78 * s.ix)          # λ = 1


def test_acos_da_tabela_1_e_comprimentos_invalidos():
    assert [(aco(n).fy, aco(n).fu) for n in ("NBR 7008 ZAR 345", "NBR 5004 Q-40", "NBR 5920/5921 CFR 400")] == [
        (345, 430), (380, 480), (250, 380)]
    with pytest.raises(ValueError):
        d.flexao_x(UE, A300, -1.0)
    with pytest.raises(ValueError):
        d.compressao(UE, A300, 0.0, 3.0)


def test_esforcos_combinados():
    assert d.interacao(-10, 100, 2, 10, -1, 4) == pytest.approx(0.55)
    assert d.momento_e_cortante(6, 10, 8, 10) == pytest.approx(1.0)
    assert d.momento_e_cortante(9, 10, 8, 10, enrijecida=True) == pytest.approx((0.54 + 0.8) / 1.3)
    assert d.momento_e_cortante(4, 10, 8, 10, enrijecida=True) == pytest.approx(0.8)


def test_catalogo_inteiro_e_limites():
    """Os U e Ue do catálogo entram direto; a resistência cai com o comprimento e nunca passa do escoamento."""
    from estructo.modelo.perfis_metalicos import catalogo
    nomes = [p.nome for p in catalogo().values() if p.forma in (pd.U, pd.UE) and secoes.secao(p.nome).raio][::12]
    assert len(nomes) > 10
    for nome in nomes:
        s = secoes.secao(nome)
        try:
            n = [d.compressao(s, A300, c, c, c).rd for c in (0.5, 1.5, 1.6, 3.0)]
            m = [d.flexao_x(s, A300, c).rd for c in (0.5, 1.5, 3.0)]
        except NaoPrevisto as erro:
            assert "Tabela 4" in str(erro)
            continue
        assert n == sorted(n, reverse=True) and m == sorted(m, reverse=True)
        assert n[0] <= s.area * 300 / 1.2 * 1000 and m[0] <= s.wx * 300 / 1.1 * 1000 * (1 + 1e-9)
    with pytest.raises(NaoPrevisto):
        d.compressao(d.secao_dobrada(pd.U, 0.3, 0.05, 0.002), A300, 3, 3)  # alma com b/t > 90
    with pytest.raises(NaoPrevisto):
        d.compressao(d.secao_dobrada(pd.CARTOLA, 0.3, 0.1, 0.0012, 0.025), A300, 3, 3)      # alma ligada à aba, b/t > 60
    with pytest.raises(NaoPrevisto):
        d.flexao_x(secoes.secao(next(p.nome for p in catalogo().values() if p.nome.startswith("W "))), A300, 3.0)
