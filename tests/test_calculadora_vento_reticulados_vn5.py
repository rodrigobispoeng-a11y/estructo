"""VN.5: vento em barras, fios, cabos, reticulados planos e torres (NBR 6123:2023, 8.1 a 8.5; D-4091). Contas à mão.

Nos casos daqui o topo está a 10 m do terreno, com V0 = 40 m/s, categoria II e classe A: S2 = 1,00, Vk = 40 m/s e q = 0,613·40² = 980,8 N/m²."""
from __future__ import annotations

import math

import pytest

from estructo.cargas import calculadora_vento as cv
from estructo.cargas import vento_reticulados as vt
from estructo.cargas.vento_cobertura import ForaDaTabela

Q = 0.9808


def calcular(**campos) -> cv.ResultadoVento:
    return cv.calcular(cv.DadosVento(classe="A", **campos))


def forca(r, nome: str, caso: int = 0) -> float:
    return next(f.valor for f in r.incidencias[caso].forcas if f.nome == nome)


def barra(perfil: str, c: float, comprimento: float, **campos) -> cv.ResultadoVento:
    return calcular(tipo=cv.BARRA, perfil=perfil, barra=c, comprimento=comprimento, eixo_horizontal=True, afastamento=10.0 - c, **campos)


def test_perfil_i_com_os_extremos_encostados():
    r = barra("i", 0.4, 8.0, extremos=cv.CONFINADO)                       # K = 1
    assert r.incidencias[0].velocidade.q == pytest.approx(Q, rel=1e-4)
    assert forca(r, "Força Fx") == pytest.approx(2.05 * Q * 8.0 * 0.4, rel=1e-4)
    # a 90°: Cx = 0,5 e Cy = 0,9; resultante √(0,25 + 0,81) = 1,02956
    assert forca(r, "Resultante", 2) == pytest.approx(1.02956 * Q * 3.2, rel=1e-4)
    assert forca(r, "Força por metro", 2) == pytest.approx(1.02956 * Q * 0.4, rel=1e-4)
    assert [i.angulo for i in r.incidencias] == [0, 45, 90]


def test_cantoneira_de_canto_usa_a_largura_projetada_no_fator_k():
    # aberta para o vento a 0°, a cantoneira mostra a diagonal: cα = 0,1·√2 = 0,14142 m; ℓ/cα = 14,142 → K = 0,69 + 0,12·0,4142 = 0,7397
    assert forca(barra("l_de_canto", 0.1, 2.0), "Força Fx") == pytest.approx(1.8 * 0.7397 * Q * 0.2, rel=2e-4)
    # um extremo encostado dobra: 28,284 → K = 0,81 + 0,06·0,41421 = 0,83485
    assert forca(barra("l_de_canto", 0.1, 2.0, extremos=cv.UM_LIVRE), "Força Fy") == pytest.approx(1.8 * 0.83485 * Q * 0.2, rel=2e-4)


@pytest.mark.parametrize("perfil,alfa,largura", [("quadrado", 45, math.sqrt(2)), ("quadrado", 90, 1.0), ("retangulo", 90, 0.5), ("chapa", 90, 0.1), ("u", 90, 0.43),
                                                 ("caixao", 90, 1.6), ("t", 90, 1.1), ("l_desigual", 90, 0.5), ("l_duplas", 90, 0.45), ("l_em_cruz", 90, 1.0),
                                                 ("h", 90, 1.0), ("i", 90, 0.48), ("l_de_canto", 90, 1 / math.sqrt(2) + 0.08 / math.sqrt(2))])
def test_secoes_desenhadas_com_as_dimensoes_da_tabela(perfil, alfa, largura):
    assert vt.largura_projetada(perfil, alfa) == pytest.approx(largura, abs=1e-9)
    if perfil != "l_de_canto":
        assert vt.largura_projetada(perfil, 0) == pytest.approx(1.0, abs=1e-9)


@pytest.mark.parametrize("perfil", ["quadrado", "h", "caixao", "retangulo", "i"])
def test_secoes_com_dois_eixos_de_simetria_nao_tem_forca_de_lado(perfil):
    tabela = vt.PERFIS[perfil].coeficientes
    assert tabela[0][1] == 0.0 and (perfil == "i" or tabela[90][0] == 0.0)
    assert perfil != "quadrado" or tabela[0][0] == tabela[90][1] and tabela[45][0] == tabela[45][1]


def test_tubo_acima_do_critico():
    # d = 0,20 m: Re = 5,6·10⁵ → Ca = 0,6; ℓ/d = 40 → K = 0,98. No subcrítico, até V = 30 m/s, 1,2·0,82·30² = 885,6 < 0,588·40² = 940,8
    r = barra(vt.CIRCULAR, 0.2, 8.0)
    assert forca(r, "Arrasto") == pytest.approx(0.588 * Q * 1.6, rel=1e-4)


def test_tubo_com_vento_mais_fraco_mais_desfavoravel():
    # d = 0,17 m: Re = 4,76·10⁵; o subcrítico vai até V = 4,2·10⁵/(70 000·0,17) = 35,294 m/s, e 1,2·0,82·35,294² = 1225,7 > 940,8
    r = barra(vt.CIRCULAR, 0.17, 6.8)
    assert forca(r, "Arrasto") == pytest.approx(0.984 * 0.613e-3 * 35.2941 ** 2 * 6.8 * 0.17, rel=1e-4)
    assert "mais desfavorável" in r.incidencias[0].forcas[0].conta


def test_fio_e_cabo():
    # fio liso de 0,10 m: Re = 2,8·10⁵ → Ca = 1,2 − 0,7·(0,3/1,7) = 1,07647, maior que 1,2 com o vento de 2,5·10⁵ (35,71 m/s)
    assert forca(barra("fio_liso", 0.1, 10.0), "Força perpendicular à corda") == pytest.approx(1.07647 * Q, rel=1e-4)
    # cabo de fios grossos de 0,02 m: Re = 5,6·10⁴ → Ca = 1,1; a 30° com a corda, sen² = 1/4
    assert forca(barra("cabo_grosso", 0.02, 10.0, angulo_corda=30.0), "Força perpendicular à corda") == pytest.approx(1.1 * Q * 0.2 / 4, rel=1e-4)
    with pytest.raises(ForaDaTabela, match="60 diâmetros"):
        barra("cabo_grosso", 0.02, 1.2)


def test_barra_em_pe_tem_momento_na_base():
    r = calcular(tipo=cv.BARRA, perfil="quadrado", barra=0.2, comprimento=10.0, extremos=cv.CONFINADO)
    assert forca(r, "Resultante") == pytest.approx(2.0 * Q * 2.0, rel=1e-4)
    assert forca(r, "Momento no nível do terreno") == pytest.approx(2.0 * Q * 2.0 * 5.0, rel=1e-4)


def test_tres_trelicas_de_faces_planas():
    # ϕ = 0,25: na Figura 12, Ca = 2 − 0,25 = 1,75. Ae = 0,25·18·1,8 = 8,1 m². e/h = 3/1,8 = 1,6667: em ϕ = 0,6, η = 0,36667;
    # em 0,25, η = 1,1 − 0,73333·0,25/0,6 = 0,79444. Total: 1 + 2η = 2,58889
    r = calcular(tipo=cv.RETICULADO, comprimento=18.0, altura=1.8, afastamento=8.2, indice=0.25, planos=3, entre_planos=3.0)
    um = 1.75 * Q * 8.1
    assert forca(r, "Arrasto no plano de barlavento") == pytest.approx(um, rel=1e-4)
    assert forca(r, "Arrasto em cada plano protegido") == pytest.approx(0.79444 * um, rel=1e-4)
    assert forca(r, "Arrasto total") == pytest.approx(2.58889 * um, rel=1e-4)
    assert forca(r, "Momento no nível do terreno") == pytest.approx(2.58889 * um * 9.1, rel=1e-4)


def test_protecao_nas_pontas_da_figura_14():
    assert vt.protecao(0.4, 0.3) == pytest.approx(0.5)                      # a reta de e/h ≤ 0,5 cruza a grade em (0,4; 0,5)
    assert vt.protecao(0.2, 6.0) == pytest.approx(1.0) and vt.protecao(0.05, 0.5) == 1.0
    assert vt.protecao(0.9, 2.0) == pytest.approx(0.4) and vt.protecao(0.9, 8.0) == 1.0


def test_trelica_de_tubos_com_o_vento_da_mudanca_de_regime():
    # d = 0,10 m: em 40 m/s, Re = 2,8·10⁵ e Ca ≈ 0,51, 0,51·1600 = 814. Em Re = 2·10⁵, V = 28,571 m/s e Ca = 1,1: 1,1·816,3 = 898
    r = calcular(tipo=cv.RETICULADO, comprimento=10.0, altura=2.0, afastamento=8.0, indice=0.1, barras=vt.CIRCULARES, barra=0.1)
    assert forca(r, "Arrasto") == pytest.approx(1.1 * 0.613e-3 * 28.5714 ** 2 * 2.0, rel=1e-4)


@pytest.mark.parametrize("secao,ca", [(vt.QUADRADA, 2.5), (vt.TRIANGULAR, 2.3)])
def test_torre_de_faces_planas(secao, ca):
    # ϕ = 0,3 e 10 m de altura por 2 m de largura: Ae de uma face = 0,3·20 = 6 m²
    r = calcular(tipo=cv.TORRE, secao_torre=secao, altura=10.0, largura=2.0, largura_topo=2.0, indice=0.3, indice_topo=0.3)
    assert forca(r, "Arrasto") == pytest.approx(ca * Q * 6.0, rel=1e-4)
    if secao == vt.QUADRADA:
        assert forca(r, "Arrasto", 1) == pytest.approx(1.16 * ca * Q * 6.0, rel=1e-4)        # Kα a 45°
        # e/h = 1: η = 1,1 − 0,8·0,3/0,6 = 0,7; faces de barlavento e de sotavento com 1/1,7 e 0,7/1,7
        assert forca(r, "Face III, perpendicular a ela") == pytest.approx(0.7 / 1.7 * ca * Q * 6.0, rel=1e-4)
    else:
        assert len(r.incidencias) == 3 and {round(forca(r, "Arrasto", k), 9) for k in range(3)} == {round(forca(r, "Arrasto"), 9)}


def test_torre_com_barras_dos_dois_tipos():
    # d = 0,03 m: Re = 8,4·10⁴, no patamar: ϕ = 0,3 dá 1,65 na Figura 16 e 1,95 na 17. Metade de cada tipo: (2,5 + 1,65)/2 e (2,9 + 1,95)/2
    r = calcular(tipo=cv.TORRE, altura=10.0, largura=2.0, largura_topo=2.0, indice=0.3, indice_topo=0.3, barras=vt.MISTAS, parte_circular=0.5, barra=0.03)
    assert forca(r, "Arrasto") == pytest.approx(2.075 * Q * 6.0, rel=1e-4)
    assert forca(r, "Arrasto", 1) == pytest.approx(2.425 * Q * 6.0, rel=1e-4)


def test_torre_que_afina_soma_os_trechos():
    d = cv.DadosVento(tipo=cv.TORRE, altura=30.0, largura=3.0, largura_topo=1.0, trechos=3, indice=0.2, indice_topo=0.2, afastamento=2.0)
    trechos = cv.trechos_da_torre(d)
    assert [t[:2] for t in trechos] == [(2.0, 12.0), (12.0, 22.0), (22.0, 32.0)]
    # classe B, categoria II: S2 = 0,98·(z/10)^0,09 com z = 12, 22 e 32 m. Largura média de 2,667, 2 e 1,333 m; Ca = 2,9 em ϕ = 0,2
    qs = [0.613e-3 * (40.0 * 0.98 * (z / 10) ** 0.09) ** 2 for z in (12.0, 22.0, 32.0)]
    contas = [2.9 * q * 0.2 * 10.0 * b for q, b in zip(qs, (8 / 3, 2.0, 4 / 3))]
    # centro de cada trapézio: (10/3)·(b0 + 2·b1)/(b0 + b1) acima do pé dele, com as larguras 3, 7/3, 5/3 e 1 m
    centros = (2.0 + 4.79167, 12.0 + 4.72222, 22.0 + 4.58333)
    r = cv.calcular(d)
    assert forca(r, "Arrasto total") == pytest.approx(sum(contas), rel=2e-3)
    assert forca(r, "Momento no nível do terreno") == pytest.approx(sum(f * z for f, z in zip(contas, centros)), rel=2e-3)


def test_torre_mais_fechada_no_topo_tem_a_forca_mais_alta():
    # um trecho de 10 m, largura de 2 m e ϕ de 0,1 a 0,3: a área é 2·0,2·10 = 4 m². Ca·ϕ vale 3,4·0,1 no pé, 2,9·0,2 no meio e 2,5·0,3 no topo;
    # por Simpson, força = q·2·(10/6)·(0,34 + 4·0,58 + 0,75) = 11,3667·q, a (0,34·0 + 4·0,58·5 + 0,75·10)/3,41 = 5,6012 m
    r = calcular(tipo=cv.TORRE, altura=10.0, largura=2.0, largura_topo=2.0, indice=0.1, indice_topo=0.3)
    assert forca(r, "Arrasto") == pytest.approx(11.36667 * Q, rel=1e-4)
    assert forca(r, "Momento no nível do terreno") == pytest.approx(11.36667 * Q * 5.60117, rel=1e-4)


@pytest.mark.parametrize("campos", [{"indice": 0.1, "indice_topo": 0.5}, {"largura": 1.0, "largura_topo": 6.0, "indice": 0.1, "indice_topo": 0.5},
                                    {"indice": 0.15, "indice_topo": 0.5, "barras": vt.CIRCULARES, "barra": 0.12}])
def test_um_trecho_so_nao_perde_momento(campos):
    d = {"tipo": cv.TORRE, "altura": 10.0, "largura": 2.0, "largura_topo": 2.0, **campos}
    um, muitos = (calcular(**d, trechos=n) for n in (1, 100))
    for k in (0, 1):
        assert forca(um, "Momento no nível do terreno", k) > 0.99 * forca(muitos, "Momento no nível do terreno", k)


def test_aviso_de_vortices():
    def avisa(**campos) -> bool:
        return cv.AVISO_DE_VORTICES in calcular(**campos).avisos
    assert all(avisa(tipo=cv.BARRA, perfil=p, barra=0.02, comprimento=10.0) for p in ("quadrado", "chapa", "cabo_fino", vt.CIRCULAR))
    assert not avisa(tipo=cv.BARRA, perfil="quadrado", barra=0.5, comprimento=2.0)
    assert avisa(tipo=cv.TORRE, altura=24.0, largura=4.0, largura_topo=4.0) and not avisa(tipo=cv.TORRE, altura=23.0, largura=4.0, largura_topo=4.0)


@pytest.mark.parametrize("secao,k", [(s, k) for s, ventos in vt.VENTOS.items() for k in range(len(ventos))])
def test_componentes_da_tabela_30_somam_o_arrasto(secao, k):
    """A soma vetorial das faces dá Fa na direção do vento, com a folga dos dois algarismos da tabela."""
    vento = vt.VENTOS[secao][k]
    normais = (90, 180, 90, 180) if secao == vt.QUADRADA else (90, 150, 30)                   # das retas normais às faces I, II, III e IV
    w = (math.cos(math.radians(vento.direcao)), math.sin(math.radians(vento.direcao)))
    soma = [0.0, 0.0]
    for graus, partes in zip(normais, vt.faces_da_torre(vento, 0.3)):
        for a, parte in zip((graus, graus + 90), partes):
            e = (math.cos(math.radians(a)), math.sin(math.radians(a)))
            s = math.copysign(parte, e[0] * w[0] + e[1] * w[1])
            soma[0], soma[1] = soma[0] + s * e[0], soma[1] + s * e[1]
    assert soma[0] == pytest.approx(w[0], abs=0.012) and soma[1] == pytest.approx(w[1], abs=0.012)


@pytest.mark.parametrize("ca", [lambda re: vt.ca_reticulado(0.35, re), lambda re: vt.ca_torre(vt.QUADRADA, 0.35, re, False),
                                lambda re: vt.ca_torre(vt.QUADRADA, 0.35, re, True), lambda re: vt.ca_torre(vt.TRIANGULAR, 0.35, re, False)])
def test_curvas_de_reynolds_sem_degrau(ca):
    res = [1e4 * 10 ** (k / 1000) for k in range(2400)]
    assert max(abs(ca(a) - ca(b)) for a, b in zip(res, res[1:])) < 0.02


@pytest.mark.parametrize("fi,re,ca", [(0.1, 5e4, 2.1), (0.6, 5e4, 1.4), (0.05, 2e6, 1.525), (0.6, 2e6, 1.25), (0.3, 5e6, 1.40)])
def test_valores_lidos_na_figura_16(fi, re, ca):
    assert vt.ca_torre(vt.QUADRADA, fi, re, False) == pytest.approx(ca, abs=0.005)


@pytest.mark.parametrize("tipo", [cv.RETICULADO, cv.TORRE])
def test_barras_circulares_so_ate_o_fim_das_curvas(tipo):
    with pytest.raises(ForaDaTabela, match="0,6"):
        calcular(tipo=tipo, indice=0.7, indice_topo=0.7, barras=vt.CIRCULARES)
    assert calcular(tipo=tipo, indice=0.7, indice_topo=0.7).incidencias


def test_reynolds_alem_da_figura_avisa():
    r = calcular(tipo=cv.RETICULADO, comprimento=20.0, altura=5.0, barras=vt.CIRCULARES, barra=0.9)
    assert any("2·10⁶" in a for a in r.avisos)


@pytest.mark.parametrize("campos", [{"indice": 0.0}, {"indice_topo": 1.2}, {"barra": 0.0}, {"planos": 0}, {"perfil": "x"}, {"parte_circular": 1.5}, {"angulo_corda": 91.0}])
def test_entradas_impossiveis(campos):
    with pytest.raises(ValueError):
        calcular(tipo=cv.TORRE, **campos)


def test_arquivo_ida_e_volta():
    d = cv.DadosVento(tipo=cv.TORRE, secao_torre=vt.TRIANGULAR, barras=vt.MISTAS, indice=0.31, barra=0.0603)
    assert cv.de_texto(cv.para_texto(d)) == d
