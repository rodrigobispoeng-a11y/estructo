"""MET.9d: cantoneira dobrada e caixão de dois U ou Ue (NBR 14762:2010). Oráculos: ensaios e cálculo pela norma norte-americana de Maia
(dissertação, EESC-USP, 2008, Tabela 5.1); Tabelas 10 e 13 da norma (tubo retangular); o tubo retangular da MET.2; expressões
fechadas da cantoneira de cantos vivos; flambagem global pelas faixas finitas com meia-onda longa; e contas à mão em cada teste."""
import math
from dataclasses import replace

import pytest

from estructo.aco import barra_carregada as bc
from estructo.aco import caixao_dobrado as cx
from estructo.aco import dobrados as d
from estructo.aco import faixas_finitas as ff
from estructo.aco import perfis_dobrados as pd
from estructo.aco import secoes
from estructo.aco.barras import NaoPrevisto
from estructo.aco.materiais import Aco, G

A300, E = Aco("fy 300", 300.0, 400.0), 200_000.0
PLACA = math.pi ** 2 * E / 12 / (1 - 0.3 ** 2)
L50 = d.secao_dobrada(pd.L, 0.050, 0.050, 0.003)
L75 = d.secao_dobrada(pd.L, 0.075, 0.050, 0.003)


def _caixao(forma=pd.CAIXA_UE, continua=False):
    m = (0.200, 0.075, 0.002, 0.020) if forma == pd.CAIXA_UE else (0.150, 0.050, 0.003, 0.0)
    return d.secao_dobrada(forma, *m, solda_continua=continua)


# --- cantoneira ---------------------------------------------------------------------------------------------------
def test_propriedades_da_cantoneira_de_cantos_vivos():
    """Linha média de lados a: A = 2at, Iu = a³t/3, Iv = a³t/12, J = 2at³/3, centro de torção no vértice, a·√2/4 do centroide."""
    t, a = 0.002, 0.099
    s = d.nos_eixos_principais(d.secao_dobrada(pd.L, 0.1, 0.1, t, 0.0, 1e-5))
    assert math.degrees(s.giro) == pytest.approx(45)
    assert [s.area, s.ix, s.iy, s.j] == pytest.approx([2 * a * t, a ** 3 * t / 3, a ** 3 * t / 12, 2 * a * t ** 3 / 3], rel=0.01)
    assert abs(s.x0) == pytest.approx(a * math.sqrt(2) / 4, rel=0.01) and s.y0 == pytest.approx(0, abs=1e-9)
    assert s.r0 ** 2 == pytest.approx((s.ix + s.iy) / s.area + s.x0 ** 2)


@pytest.mark.parametrize("lr, publicada, ensaio, modo", [(0.615, 26.7, 31.0, "Flexo-torção"), (1.685, 22.4, 21.0, "Flexão")])
def test_cantoneira_ensaiada_por_maia(lr, publicada, ensaio, modo):
    """L 60 × 2,25 com as medidas médias dos corpos de prova (61,3 × 2,38), fy = 357 MPa, rótula no eixo de menor inércia e engaste nos
    outros. A dissertação usa as larguras efetivas e deixa de fora o L/1000; aqui, a seção efetiva com as faixas finitas."""
    s, a = d.secao_dobrada(pd.L, 0.0613, 0.0613, 0.00238), Aco("Maia", 357.0, 490.0)
    r = d._compressao_centrada(s, a, lr, lr, lr / 2)
    assert r.rd * d.GAMA_COMPRESSAO == pytest.approx(publicada, rel=0.10)
    assert d.compressao(s, a, lr, lr, lr / 2).rd < ensaio


@pytest.mark.parametrize("s", [L50, L75])
def test_flambagem_global_da_cantoneira_nas_faixas_finitas(s):
    comprimento, p = 4.0, d.nos_eixos_principais(s)
    linha = d._linha(p)
    n = ff.Secao(linha.nos, linha.paredes, ff.Tensao(1.0)).fator(1000 * comprimento) * s.area
    assert min(v for _, v in d.forcas_de_flambagem(s, comprimento, comprimento, comprimento)) == pytest.approx(n, rel=0.01)
    pg = d.propriedades_linha_media(linha.nos, linha.paredes)
    for eixo, sinal, y in (("x", 1, p.acima), ("x", -1, p.abaixo), ("y", 1, p.direita), ("y", -1, p.esquerda)):
        k = sinal / (1000 * y)
        tensao = ff.Tensao(-k * pg.yg, 0.0, k) if eixo == "x" else ff.Tensao(-k * pg.xg, k, 0.0)
        m = ff.Secao(linha.nos, linha.paredes, tensao).fator(1000 * comprimento) * (p.ix if eixo == "x" else p.iy) / y
        assert d.momento_critico(p, eixo, sinal, comprimento) == pytest.approx(m, rel=0.03), (eixo, sinal)


def test_flexao_da_cantoneira_soma_os_eixos_principais():
    """Abas iguais: M·cos 45° em cada eixo, e o inverso da soma dos aproveitamentos."""
    r = d.flexao_x(L50, A300, 1.0, sinal=1)
    p = d.nos_eixos_principais(L50)
    maior, menor = d._flexao(p, A300, "x", 1, 1.0, 1.0, 1.0, d.MSE).rd, d._flexao(p, A300, "y", 1, 1.0, 1.0, 1.0, d.MSE).rd
    assert r.rd == pytest.approx(math.sqrt(2) / (1 / maior + 1 / menor))
    # a favor da segurança em relação ao escoamento da fibra mais tensionada, com a tensão somada ponto a ponto
    pontos = [(x + 0.025 - L50.xg, y + 0.025 - L50.yg) for x, y in d.contorno(L50)]
    det = L50.ix * L50.iy - L50.ixy ** 2
    tensao = max(abs(y * L50.iy - x * L50.ixy) / det for x, y in pontos)
    assert r.rd < 300 / tensao / 1.1 * 1000
    assert d.flexao_x(L50, A300, 1.0).rd == pytest.approx(d.flexao_y(L50, A300, 1.0).rd)
    assert d.flexao_x(L75, A300, 1.0).rd > d.flexao_y(L75, A300, 1.0).rd


def test_excentricidades_da_cantoneira_comprimida():
    """L/1000 e a força na face da aba ligada: N/Nrd + ΣN·e/M/(1 − N/Ne) = 1."""
    comprimento, p = 1.0, d.nos_eixos_principais(L50)
    centrada = d._compressao_centrada(L50, A300, comprimento, comprimento, None).rd
    ne = math.pi ** 2 * E * p.iy / comprimento ** 2 * 1000
    m1 = d._flexao(p, A300, "y", 1, comprimento, 1.0, 1.0, d.MSE).rd
    m2 = d.flexao_y(L50, A300, comprimento, sinal=-1).rd
    for aba, parcela in ((False, 0.001 / m1), (True, 0.001 / m1 + L50.xg / m2)):
        n = d.compressao(L50, A300, comprimento, comprimento, por_uma_aba=aba).rd
        assert n / centrada + n * parcela / (1 - n / ne) == pytest.approx(1.0)
    grossa = d.secao_dobrada(pd.L, 0.050, 0.050, 0.00475)                    # toda efetiva: sem o L/1000
    assert d.compressao(grossa, A300, 1.0, 1.0) == d._compressao_centrada(grossa, A300, 1.0, 1.0, None)


def test_cortante_flecha_e_limites_da_cantoneira():
    assert d.cortante_y(L75, A300).rd == pytest.approx(0.6 * 300 * (75 - 6) * 3 / 1.1 / 1000)
    assert d.cortante_x(L75, A300).rd == pytest.approx(0.6 * 300 * (50 - 6) * 3 / 1.1 / 1000)
    p = d.nos_eixos_principais(L75)
    # deslocamento no plano da carga pelos eixos principais: cos²/I1 + sen²/I2
    livre = 1 / (math.cos(p.giro) ** 2 / p.ix + math.sin(p.giro) ** 2 / p.iy)
    assert d.inercia_efetiva(L75, 1e-6) == pytest.approx(livre, rel=1e-6)
    with pytest.raises(NaoPrevisto, match="Tabela 4"):
        d.compressao(d.secao_dobrada(pd.L, 0.15, 0.15, 0.002), A300, 1, 1)
    with pytest.raises(NaoPrevisto, match="Anexo D"):
        d.forca_concentrada(L50, A300, 0.05, False)


@pytest.mark.parametrize("inclinacao", [20.0, -20.0])
def test_flecha_da_cantoneira_com_carga_nos_dois_planos(inclinacao):
    """À mão, nos eixos principais: cada componente da carga dá 5qL⁴/384EI no seu eixo; vale o pior dos dois lados da aba."""
    q, vao = 0.42, 2.0
    r = bc.calcular(bc.DadosBarra(perfil="Ld 75 × 50 × 3,00", aco="NBR 6650 CF-30", vao=vao, travamentos=0, peso_proprio=False,
                                  permanente=bc.Carga(q=q), variavel=bc.Carga(), inclinacao=inclinacao))
    p, k = d.nos_eixos_principais(d.pela_designacao("Ld 75 × 50 × 3,00")), 5 * q * vao ** 4 / 384 / (E * 1e3) * 1e3
    vertical, lateral = [], []
    for lado in (1, -1):
        qy, qx = math.cos(math.radians(20)), lado * math.sin(math.radians(20))
        c, z = math.cos(p.giro), math.sin(p.giro)
        v1, v2 = k * (qy * c - qx * z) / p.ix, k * (qy * z + qx * c) / p.iy
        vertical.append(abs(v1 * c + v2 * z))
        lateral.append(abs(-v1 * z + v2 * c))
    f = {v.nome: v.solicitante for v in r.verificacoes}
    assert (f["Flecha"], f["Flecha lateral"]) == pytest.approx((max(vertical), max(lateral)), rel=0.005)
    assert max(lateral) > 5.7                                                    # o limite, vão/350


def test_flecha_lateral_da_cantoneira_so_com_carga_vertical():
    dados = bc.DadosBarra(perfil="Ld 50 × 50 × 3,00", aco="NBR 6650 CF-30", vao=1.2, travamentos=0, permanente=bc.Carga(q=0.2), variavel=bc.Carga())
    f = {v.nome: v.solicitante for v in bc.calcular(dados).verificacoes}
    s = d.pela_designacao(dados.perfil)
    assert f["Flecha lateral"] / f["Flecha"] == pytest.approx(abs(s.ixy) / s.iy, rel=1e-3)
    travada = {v.nome: v.solicitante for v in bc.calcular(replace(dados, travamentos=1)).verificacoes}
    assert travada["Flecha lateral"] == pytest.approx(f["Flecha lateral"] * 48 / 5 / 8 / 4, rel=1e-3)      # M·lb²/8 contra 5·M·L²/48
    assert "Flecha lateral" not in {v.nome for v in bc.calcular(replace(dados, mesa_contida=True)).verificacoes}


# --- caixão -------------------------------------------------------------------------------------------------------
def test_caixao_de_dois_u_e_o_tubo_retangular():
    s, tubo = _caixao(pd.CAIXA_U), secoes.secao_tubo_retangular(0.150, 0.100, 0.003, 0.006)
    for nome, tol in (("area", 0.001), ("ix", 0.001), ("iy", 0.001), ("wx", 0.001), ("wy", 0.001), ("j", 0.01)):
        assert getattr(s, nome) == pytest.approx(getattr(tubo, nome), rel=tol), nome


def test_propriedades_do_caixao_de_dois_ue_a_mao():
    """200 × 75 × 20 × 2 em cantos vivos: retângulos das almas, das mesas e dos enrijecedores."""
    s = d.secao_dobrada(pd.CAIXA_UE, 0.200, 0.075, 0.002, 0.020, 0.0)
    h, b, t, c = 200.0, 75.0, 2.0, 20.0
    pecas = [(t, h, b - t / 2, 0.0)] * 2 + [(b - 2 * t, t, b / 2, (h - t) / 2)] * 4 + [(t, c, t / 2, (h - c) / 2)] * 4        # largura, altura, x, y
    assert s.area * 1e6 == pytest.approx(sum(w * a for w, a, _, _ in pecas), rel=0.002)
    assert s.ix * 1e12 == pytest.approx(sum(w * a ** 3 / 12 + w * a * y ** 2 for w, a, _, y in pecas), rel=0.002)
    assert s.iy * 1e12 == pytest.approx(sum(a * w ** 3 / 12 + w * a * x ** 2 for w, a, x, _ in pecas), rel=0.002)


@pytest.mark.parametrize("caso, tabela", [("N", (5.67, 5.44, 5.29, 5.16, 5.03, 4.87, 4.66, 4.37, 4.00)),
                                          ("x+", (31.0, 28.9, 25.6, 19.5, 14.2, 10.6, 8.2, 6.6, 5.3))])
def test_flambagem_local_com_solda_continua_igual_as_tabelas_da_norma(caso, tabela):
    """Tabelas 10 (caso d) e 13 (caso c), com a largura do conjunto sobre a altura de 0,2 a 1,0."""
    for k, eta in zip(tabela, (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0), strict=True):
        s = d.secao_dobrada(pd.CAIXA_U, 0.2, 0.1 * eta, 0.001, solda_continua=True)
        assert d.criticos(s, caso).local.fator / (PLACA * (0.001 / 0.2) ** 2) == pytest.approx(k, rel=0.035), eta


@pytest.mark.parametrize("forma", d.CAIXAS)
def test_solda_intermitente_usa_o_perfil_isolado(forma):
    s, junta = _caixao(forma), _caixao(forma, True)
    um = d.secao_dobrada(pd.METADE[forma], s.h, s.b / 2, s.tw, s.enrijecedor)
    for caso in ("N", "x+"):
        assert d.criticos(s, caso).local.fator == pytest.approx(d.criticos(um, caso).local.fator)
    for caso in ("N", "x+", "y+"):                                           # a solda corrida só pode ajudar
        assert d.criticos(junta, caso).local.fator >= 0.999 * d.criticos(s, caso).local.fator
    assert d.criticos(junta, "N").distorcional is None
    assert (d.criticos(s, "N").distorcional is not None) == (forma == pd.CAIXA_UE)


@pytest.mark.parametrize("forma", d.CAIXAS)
def test_flambagem_global_do_caixao_nas_faixas_finitas(forma):
    s, comprimento = _caixao(forma, True), 20.0
    linha = cx.linha_fechada(forma, *(1000 * v for v in (s.h, s.b / 2, s.tw, s.enrijecedor, s.raio_interno)))
    y0 = 1000 * (s.h - s.tw) / 2
    fator = ff.Secao(linha.nos, linha.paredes, ff.Tensao(1.0)).fator(1000 * comprimento)
    assert min(v for _, v in d.forcas_de_flambagem(s, comprimento, comprimento, comprimento)) == pytest.approx(fator * s.area, rel=0.01)
    k = 2 / (1000 * s.h)
    comprimento = 150.0                                                      # só aí some a distorção das paredes, que a expressão despreza
    fator = ff.Secao(linha.nos, linha.paredes, ff.Tensao(-k * y0, 0.0, k)).fator(1000 * comprimento)
    assert d.momento_critico(s, "x", 1, comprimento) == pytest.approx(fator * s.wx, rel=0.04)
    assert d.momento_critico(s, "x", 1, 6.0) == pytest.approx(math.pi / 6 * math.sqrt(E * s.iy * G * s.j))


def test_compressao_do_caixao_a_mao():
    """2U 150 × 50 × 3 com 3 m e solda corrida: 9.7.2 com o k da Tabela 10, interpolado em bf/bw = 0,667."""
    s = _caixao(pd.CAIXA_U, True)
    npl = s.area * 300 * 1000
    lam0 = math.sqrt(npl / (math.pi ** 2 * E * s.iy / 9 * 1000))
    chi = 0.658 ** (lam0 ** 2)
    nl = (5.03 + (4.87 - 5.03) * 2 / 3) * PLACA * (3 / 150) ** 2 * s.area * 1000
    lamp = math.sqrt(chi * npl / nl)
    fator = 1.0 if lamp <= 0.776 else (1 - 0.15 / lamp ** 0.8) / lamp ** 0.8
    assert d.compressao(s, A300, 3.0, 3.0).rd == pytest.approx(chi * fator * npl / 1.2, rel=0.01)


def test_cortante_e_apoio_do_caixao():
    s, um = _caixao(), d.secao_dobrada(pd.UE, 0.200, 0.075, 0.002, 0.020)
    assert d.cortante_y(s, A300).rd == pytest.approx(2 * d.cortante_y(um, A300).rd)
    assert d.cortante_x(s, A300).rd == pytest.approx(2 * d.cortante_x(um, A300).rd)
    assert d.forca_concentrada(s, A300, 0.05, False).rd == pytest.approx(2 * d.forca_concentrada(um, A300, 0.05, False).rd)
    assert d.cortante_x(_caixao(continua=True), A300).passo("h/t") == pytest.approx((150 - 8) / 2)


def test_contornos_dos_dois_perfis():
    def area(c):
        return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(c, c[1:] + c[:1]))) / 2
    s = _caixao()
    a, b = d.contornos(s)
    assert area(a) + area(b) == pytest.approx(s.area, rel=0.002)
    assert max(x for x, _ in a) == pytest.approx(0, abs=1e-9) and min(x for x, _ in b) == pytest.approx(0, abs=1e-9)


# --- calculadora --------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("nome", ["Ld 75 × 50 × 3,00", "2U 150 × 50 × 3,00", "2Ue 200 × 75 × 20 × 2,00"])
def test_designacao_ida_e_volta(nome):
    s = d.pela_designacao(nome)
    assert s.nome == nome == d.designacao(s.forma, *(1000 * v for v in (s.h, s.b_perfil, s.enrijecedor, s.tw)))


def test_designacao_da_cantoneira_nao_se_confunde_com_a_laminada():
    with pytest.raises(ValueError, match="fora do catálogo"):
        d.pela_designacao("L 75 × 50 × 3,00")


COLUNA = bc.DadosBarra(perfil="2Ue 200 × 75 × 20 × 2,00", aco="NBR 6650 CF-30", vao=4.0, travamentos=0, permanente=bc.Carga(n=40.0),
                       variavel=bc.Carga(q=1.0, n=30.0))


def test_espacamento_da_solda():
    """9.7.5-a: cada perfil com até metade da esbeltez do conjunto; 9.8.6: um sexto do vão."""
    s, um = d.pela_designacao(COLUNA.perfil), d.pela_designacao("Ue 200 × 75 × 20 × 2,00")
    maximo = min(0.5 * 4.0 / min(s.rx, s.ry) * um.rmin, 4.0 / 6)
    assert bc.espacamento_da_solda(COLUNA, s, True, False) == pytest.approx(maximo)
    v, = [v for v in bc.calcular(replace(COLUNA, espacamento_solda=0.9)).verificacoes if v.nome == "Espaçamento da solda"]
    assert v.aproveitamento == pytest.approx(0.9 / maximo) and not v.ok
    r = bc.calcular(COLUNA)
    assert "Espaçamento da solda" not in {v.nome for v in r.verificacoes} and "solda intermitente" in r.avisos[0]
    assert "solda contínua" in bc.calcular(replace(COLUNA, solda_continua=True)).avisos[0]


def test_caixao_no_catalogo_e_o_mais_leve():
    r = bc.mais_leve(COLUNA, [bc.CAIXAO_UE])
    assert r.ok and r.secao.forma == pd.CAIXA_UE
    um = bc.perfil(r.secao.nome[1:])
    assert bc.perfil(r.secao.nome).massa == pytest.approx(2 * um.massa) and bc.massa(r.secao) == pytest.approx(2 * um.massa, rel=0.01)


def test_cantoneira_na_calculadora():
    dados = bc.DadosBarra(perfil="Ld 50 × 50 × 3,00", aco="NBR 6650 CF-30", vao=1.2, travamentos=0, permanente=bc.Carga(n=8.0),
                          variavel=bc.Carga())
    r = bc.calcular(dados)
    n, = [v for v in r.verificacoes if v.nome == "Compressão"]
    esb, = [v for v in r.verificacoes if v.nome == "Esbeltez"]
    s = d.pela_designacao(dados.perfil)
    assert n.resistente == pytest.approx(d.compressao(s, r.aco, 1.2, 1.2).rd) and n.item == "9.7"
    assert esb.solicitante == pytest.approx(1.2 / s.rmin)
    assert any("uma aba" in a for a in r.avisos)
    pior = bc.calcular(replace(dados, por_uma_aba=True))
    assert pior.critica.aproveitamento > r.critica.aproveitamento and not any("marque a opção" in a for a in pior.avisos)
    travada = bc.calcular(replace(dados, travamentos=1))                     # a contenção numa aba não segura o eixo de menor inércia
    assert next(v for v in travada.verificacoes if v.nome == "Compressão").resistente == pytest.approx(n.resistente)


@pytest.mark.parametrize("nome", ["Ld 75 × 50 × 3,00", "2U 150 × 50 × 3,00"])
def test_fora_da_terca_continua(nome):
    with pytest.raises(ValueError, match="terça contínua"):
        bc.calcular(replace(COLUNA, perfil=nome, esquema=bc.CONTINUA, permanente=bc.Carga(q=0.1), variavel=bc.Carga()))
