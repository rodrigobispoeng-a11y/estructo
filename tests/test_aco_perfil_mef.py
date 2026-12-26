"""MET.24: barra de aço por elementos finitos de casca. Oráculos independentes: elástica do balanço (Bisshopp e Drucker, 1945), fórmula do
momento crítico com a altura da carga (Clark e Hill, 1960), Euler e a teoria de Vlasov, faixas finitas (MET.7), V·Q/I, momento de
plastificação e o primeiro escoamento da barra torta (Perry-Robertson)."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import barra_carregada as bc
from estructo.aco import barras as ba
from estructo.aco import caixao_dobrado as cx
from estructo.aco import cantoneira_dupla as cd
from estructo.aco import faixas_finitas as ff
from estructo.aco import ligacoes as lg
from estructo.aco import perfil_malha as pm
from estructo.aco import perfil_mef as pf
from estructo.aco import perfil_mef_processo as pp
from estructo.aco import perfis_dobrados as pd
from estructo.aco.materiais import E, G
from estructo.mef import analise as an
from estructo.mef import cascas_lote as cl
from estructo.mef import corrotacional as co
from estructo.mef import nao_linear as nl
from estructo.processos_trabalho import um_fio_de_algebra

NADA = bc.Carga()


def _dados(**k) -> bc.DadosBarra:
    return bc.DadosBarra(**({"permanente": NADA, "variavel": NADA, "vento": NADA, "peso_proprio": False, "travamentos": 0, "gama_q": 1.0} | k))


def _analise(d, op=None):
    m = pf.Modelo(d, op)
    f = m.carga({bc.Q: 1.0})
    u = m.linear(f)
    e = m.esforcos(u)
    return m, f, u, e


def _modulos(m):
    """Área e módulo plástico das chapas da malha, à mão."""
    a = m.malha.larguras * m.malha.t
    y = m.malha.sec[m.malha.tiras, 1].mean(axis=1)
    return a.sum(), (a * np.abs(y - (a * y).sum() / a.sum())).sum()


# ------------------------------------------------------------------------------------------------ casca com grandes deslocamentos
def test_rotacao_e_vetor_sao_inversos():
    w = np.array([[0.3, -0.7, 1.1], [1e-9, 0, 0], [0, 0, 0], [2.0, 1.0, -1.5]])
    R = co.rotacao(w)
    assert R @ R.transpose(0, 2, 1) == pytest.approx(np.tile(np.eye(3), (4, 1, 1)), abs=1e-12)
    assert co.vetor(R) == pytest.approx(w, abs=1e-12)


def test_elastica_do_balanco():
    """P·L²/EI = 1 e 2: flecha 0,3017·L e 0,4935·L, encurtamento 0,0564·L e 0,1606·L (Bisshopp e Drucker, 1945)."""
    n, L, b, t, e = 20, 1.0, 0.05, 0.004, 2e8
    x = np.linspace(0, L, n + 1)
    nos = np.array([(a, y, 0.0) for a in x for y in (0, b)])
    quads = np.array([(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n)])
    um = np.ones(n)
    xy = nos[quads][:, :, :2]
    lote = cl.Lote(xy - xy.mean(axis=1, keepdims=True), e * um, 0 * um, t * um, 0 * um, e * um, 0 * um, um > 0)
    casca = co.CascaCorrotacional(lote, quads, 1e9 * um, 1e5 * um, nos)
    k = an._espalhar(casca.gl, casca.avaliar(np.zeros(6 * len(nos)), True)[1], 6 * len(nos))
    livres = np.arange(12, 6 * len(nos))
    f = np.zeros(6 * len(nos))
    f[[-10, -4]] = e * b * t ** 3 / 12 / L ** 2 / 2                                  # P·L²/EI = 1
    sis = nl.Sistema(pf._Montagem(k, k[livres][:, livres].tocsr(), livres, type("N", (), {"nos": nos})()), [casca], f, em_frentes=True)
    sis.livre = np.isin(np.arange(len(f)), livres)
    u, achados = np.zeros(len(f)), []
    for p in (0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0):
        u = pf._equilibrar(sis, u, p, np.linalg.norm(f))
        achados.append(u.reshape(-1, 6)[-1, [2, 0]])
    assert achados[3] == pytest.approx([0.3017, -0.0564], abs=0.002)
    assert achados[7] == pytest.approx([0.4935, -0.1606], abs=0.004)


def test_giro_do_triedro_pela_diferenca_dos_triedros():
    x = np.array([[[0, 0, 0], [1, 0, 0.05], [1.1, 0.9, 0], [0, 1, 0.03]]]) @ co.rotacao(np.array([0.3, 0.5, 0.2]))
    r, h = co.triedros(x), 1e-6
    g = co.giro_do_triedro(x, r)[0]
    for j in range(12):
        d = np.zeros(12)
        d[j] = h
        S = (co.triedros(x + d.reshape(1, 4, 3))[0] - co.triedros(x - d.reshape(1, 4, 3))[0]).T @ r[0] / (2 * h)
        assert g[:, j] == pytest.approx([S[2, 1], S[0, 2], S[1, 0]], abs=1e-7)


def test_tangente_com_grandes_giros_pela_diferenca_das_forcas():
    """O elemento gira 1 rad como corpo rígido e se deforma pouco: a tangente é a derivada das forças, com o acréscimo dos giros composto (MET.24f)."""
    nos = np.array([[0.0, 0, 0], [0.05, 0, 0], [0.05, 0.04, 0], [0, 0.04, 0]])
    um = np.ones(1)
    lote = cl.Lote(nos[None, :, :2], 2e8 * um, 0.3 * um, 0.002 * um, 0 * um, 2e8 * um, 0.3 * um, um > 0)
    casca = co.CascaCorrotacional(lote, np.arange(4)[None], 1e9 * um, 1e5 * um, nos)
    w = np.array([0.6, -0.5, 0.62])
    u = np.column_stack([nos @ co.rotacao(w).T - nos, np.tile(w, (4, 1))])
    u[2] += [1e-5, -2e-5, 3e-5, 0, 2e-3, 1e-3]
    def forca(du):
        v = u.copy()
        v[:, :3] += du[:, :3]
        v[:, 3:] = co.compor(u[:, 3:], du[:, 3:])
        return casca.avaliar(v.ravel(), False)[0][0]
    k, h, achada = casca.avaliar(u.ravel(), True)[1][0], 1e-6, np.empty((24, 24))
    for j in range(24):
        d = np.zeros(24)
        d[j] = h
        achada[:, j] = (forca(d.reshape(4, 6)) - forca(-d.reshape(4, 6))) / (2 * h)
    achada = (achada + achada.T) / 2
    escala = np.sqrt(np.outer(np.diag(k), np.diag(k)))
    assert (np.abs(k - achada) / escala).max() < 0.01


# ------------------------------------------------------------------------------------------------ seção
@pytest.mark.parametrize("nome", ["W 360 × 39,0", "HP 310 × 110,0", 'U 8" × 17,10', "VS 400 × 53", "CS 300 × 62", 'L 4" × 3/8"', "TQ 100 × 3,00",
                                  "TC 101,60 × 6,30", "U 100 × 40 × 3,35", "Ue 200 × 75 × 25 × 2,65", "Ze 200 × 75 × 20 × 2,00",
                                  "Cartola 100 × 80 × 20 × 2,00"])
def test_a_malha_tem_a_area_e_as_inercias_da_secao(nome):
    s = bc.secao_da_barra(nome)
    m = pm.gerar(pm.contorno(s), 2.0)
    a = m.larguras * m.t
    p, q = m.sec[m.tiras[:, 0]], m.sec[m.tiras[:, 1]]
    c = (p + q) / 2 - pm.centroide(m)
    iy, ix = (a[:, None] * (c ** 2 + (q - p) ** 2 / 12)).sum(axis=0)
    assert a.sum() == pytest.approx(s.area, rel=0.045)
    assert ix == pytest.approx(s.ix, rel=0.05)
    assert iy == pytest.approx(s.iy, rel=0.05)


@pytest.mark.parametrize("nome", ["W 360 × 39,0", 'U 8" × 17,10', "Ue 200 × 75 × 25 × 2,65", "Ze 200 × 75 × 20 × 2,00", "TQ 100 × 3,00", 'L 4" × 3/8"'])
def test_carga_no_centro_de_cisalhamento_e_equivalente_e_nao_dobra_as_chapas(nome):
    m = pm.gerar(pm.contorno(bc.secao_da_barra(nome)), 2.0)
    f = pm.nas_chapas(m, c := pm.centro_de_cisalhamento(m.contorno), 3.0, -10.0)
    r = m.sec - np.array(c)
    assert f.sum(axis=0) == pytest.approx([3.0, -10.0], abs=1e-9)
    assert (r[:, 0] * f[:, 1] - r[:, 1] * f[:, 0]).sum() == pytest.approx(0.0, abs=1e-9)


@pytest.mark.parametrize("perfil", ['U 8" × 17,10', "U 100 × 40 × 3,35"])
def test_u_carregado_no_centro_de_cisalhamento_nao_torce(perfil):
    """O giro com a carga no centro é menos de 3 % do giro com ela sobre a alma: o centro que a malha tem cai a 3 % do da linha média. No U
    laminado a mesa afina para a ponta e puxa o centro para a alma."""
    giros = []
    for onde in (pm.NO_CENTRO, pm.SOBRE_A_ALMA):
        m, _, u, _ = _analise(_dados(perfil=perfil, aco="ASTM A36", vao=3.0, variavel=bc.Carga(q=5.0)), pf.Opcoes(ponto_da_carga=onde))
        v = u.reshape(-1, 6)[m.malha.nos_da_secao(len(m.malha.x) // 2), 1]
        alma = np.flatnonzero(np.abs(m.malha.sec[:, 0] - m.malha.sec[:, 0].min()) < 1e-9)
        z = m.malha.sec[alma, 1]
        giros.append(v[alma[z.argmax()]] - v[alma[z.argmin()]])
    assert abs(giros[0]) < 0.03 * abs(giros[1])


# ------------------------------------------------------------------------------------------------ análise linear
def _flecha(esquema, q, L, ei, ga):
    """Viga de Timoshenko com carga distribuída, à mão: meio do vão (ponta, no balanço). No engaste com apoio, a reação sai da flecha nula."""
    if esquema == bc.BIAPOIADA:
        return 5 * q * L ** 4 / 384 / ei + q * L * L / 8 / ga
    if esquema == bc.BIENGASTADA:
        return q * L ** 4 / 384 / ei + q * L * L / 8 / ga
    if esquema == bc.BALANCO:
        return q * L ** 4 / 8 / ei + q * L * L / 2 / ga
    r, a = (q * L ** 4 / 8 / ei + q * L * L / 2 / ga) / (L ** 3 / 3 / ei + L / ga), L / 2
    return q * a * a * (6 * L * L - 4 * L * a + a * a) / 24 / ei + (q * L * a - q * a * a / 2) / ga - r * a * a * (3 * L - a) / 6 / ei - r * a / ga


@pytest.mark.parametrize("esquema", [bc.BIAPOIADA, bc.ENGASTE_APOIO, bc.BIENGASTADA, bc.BALANCO])
def test_flecha_igual_a_da_viga(esquema):
    d = _dados(perfil="VS 300 × 46", vao=9.0, esquema=esquema, variavel=bc.Carga(q=3.0))
    m, _, u, _ = _analise(d, pf.Opcoes(finura=5))
    x, s = m.malha.x, m.secao
    w = -u.reshape(len(x), m.malha.ns, 6)[:, 0, 2]
    onde = np.argmax(w) if esquema == bc.BALANCO else np.argmin(np.abs(x - 4.5))
    assert w[onde] == pytest.approx(_flecha(esquema, 3.0, 9.0, E * s.ix * 1e3, G * s.tw * (s.h - s.tf) * 1e3), rel=0.02)


def test_solda_alma_mesa_pela_formula_de_jourawski():
    """No quarto do vão: V·Q/I na mesa; com a carga sobre a mesa de cima, ela toda passa pelo cordão de cima. Filete e metal-base à mão."""
    q, L = 100.0, 4.0
    m, _, u, _ = _analise(_dados(perfil="VS 400 × 53", vao=L, variavel=bc.Carga(q=q)), pf.Opcoes(ponto_da_carga=pm.SOBRE_A_ALMA, perna=5.0))
    s, x = m.secao, m.malha.x
    i = int(np.argmin(np.abs(x - 1.0)))
    f = {k: np.abs(v[i]) for k, v in m.forcas_na_solda(u).items()}
    jourawski = q * (L / 2 - x[i]) * s.b * s.tf * (s.h - s.tf) / 2 / s.ix
    for mesa, vertical in (("Mesa de cima", q), ("Mesa de baixo", 0.0)):
        assert f[mesa][0] == pytest.approx(jourawski, rel=0.03)
        assert f[mesa][2] == pytest.approx(vertical, abs=0.06 * q)
    pior = next(k for k in m.soldas("Q", u) if k.mesa == "Mesa de cima")
    fl, fv = pior.longitudinal / 2, pior.transversal / 2 + 1000 * pior.momento / (1000 * s.tw)
    a, fr, teta = 5 / math.sqrt(2), math.hypot(fl, fv), math.atan2(fv, fl)
    assert pior.conferencias[0].aproveitamento == pytest.approx(fr / (0.6 * 485 * a * (1 + 0.5 * math.sin(teta) ** 1.5) / 1.35), rel=1e-6)
    assert pior.conferencias[1].rd == pytest.approx(0.6 * 345 * 1000 * s.tw / 1.10)
    assert pior.conferencias[2].titulo == lg.conferir_perna(5, 6).titulo
    assert pior.x < 0.5                                                              # onde o cortante é maior


# ------------------------------------------------------------------------------------------------ flambagem elástica
@pytest.mark.parametrize("perfil, vao, tol", [("CS 300 × 62", 8.0, 0.01), ("VS 400 × 53", 10.0, 0.025)])
def test_momento_critico_com_a_altura_da_carga(perfil, vao, tol):
    """Carga distribuída no centro, em cima e embaixo: C1 = 1,127 e C2 = 0,454 (Clark e Hill, 1960). A alma esbelta se deforma e tira
    um pouco no VS."""
    for onde, lado in ((pm.NO_CENTRO, 0), (pm.SOBRE_A_ALMA, 1), (pm.NA_MESA_DE_BAIXO, -1)):
        m, _, _, e = _analise(_dados(perfil=perfil, vao=vao, variavel=bc.Carga(q=10.0)), pf.Opcoes(ponto_da_carga=onde, finura=6))
        s, z = m.secao, lado * (m.secao.h - m.secao.tf) / 2
        n = math.pi ** 2 * E * s.iy / vao ** 2
        mcr = 1.127 * n * (math.sqrt(s.cw / s.iy + G * s.j / n + (0.454 * z) ** 2) - 0.454 * z) * 1e3
        modo = m.flambagem(e)[0]
        assert modo.tipo == pf.LATERAL
        assert modo.fator * 10 * vao ** 2 / 8 == pytest.approx(mcr, rel=tol)


@pytest.mark.parametrize("perfil, vao", [("CVS 300 × 57", 5.0), ('L 4" × 3/8"', 2.0), ("TQ 100 × 3,00", 4.0), ('U 8" × 17,10', 3.0)])
def test_forca_critica_da_coluna(perfil, vao):
    m, _, _, e = _analise(_dados(perfil=perfil, vao=vao, variavel=bc.Carga(n=100.0)))
    s = m.secao
    menor = min(n for _, n in ba.forcas_de_flambagem(s, vao, vao, vao)) * 1e3
    modo = m.flambagem(e)[0]
    assert modo.tipo == pf.FLEXAO
    assert 100 * modo.fator == pytest.approx(menor, rel=0.035)


def test_flambagem_local_e_flexo_torcao_iguais_as_faixas_finitas():
    nome = "Ue 150 × 60 × 20 × 2,00"
    s = bc.secao_da_barra(nome)
    linha = pd.perfil_dobrado(pd.UE, 150, 60, 2, 20)
    faixas = ff.Secao(linha.nos, linha.paredes, ff.Tensao(1.0))
    m, _, _, e = _analise(_dados(perfil=nome, aco="NBR 6650 CF-30", vao=2.5, variavel=bc.Carga(n=1000 * s.area)))         # 1 MPa
    modos = m.flambagem(e)
    assert modos[0].tipo == pf.TORCAO and modos[0].fator == pytest.approx(faixas.fator(2500), rel=0.02)
    local = next(x for x in modos if x.tipo == pf.LOCAL)
    assert local.fator == pytest.approx(ff.criticos(linha, ff.Tensao(1.0)).local.fator, rel=0.02)


def test_flambagem_distorcional_igual_a_das_faixas_finitas():
    """Coluna com o comprimento de uma meia-onda da distorcional."""
    nome = "Ue 150 × 60 × 20 × 3,00"
    linha = pd.perfil_dobrado(pd.UE, 150, 60, 3, 20)
    s, faixas = bc.secao_da_barra(nome), ff.Secao(linha.nos, linha.paredes, ff.Tensao(1.0))
    meia = ff.criticos(linha, ff.Tensao(1.0)).distorcional.meia_onda
    m, _, _, e = _analise(_dados(perfil=nome, aco="NBR 6650 CF-30", vao=meia / 1000, variavel=bc.Carga(n=1000 * s.area)))
    modo = next(x for x in m.flambagem(e) if x.tipo == pf.DISTORCIONAL)
    assert modo.fator == pytest.approx(faixas.fator(meia), rel=0.02)


def test_travar_so_a_mesa_de_baixo_quase_nao_ajuda():
    fatores = {}
    for travada in (None, *pm.TRAVADAS):
        op = pf.Opcoes(finura=5, travada=travada or pm.AS_DUAS_MESAS)
        m, _, _, e = _analise(_dados(perfil="VS 300 × 46", vao=8.0, travamentos=1 if travada else 0, variavel=bc.Carga(q=10.0)), op)
        fatores[travada] = m.flambagem(e)[0].fator
    assert fatores[pm.SO_EM_CIMA] == pytest.approx(fatores[pm.AS_DUAS_MESAS], rel=0.05)
    assert fatores[pm.AS_DUAS_MESAS] > 2 * fatores[None]
    assert fatores[None] < fatores[pm.SO_EM_BAIXO] < 0.6 * fatores[pm.AS_DUAS_MESAS]


# ------------------------------------------------------------------------------------------------ colapso
def test_viga_compacta_travada_chega_a_plastificacao():
    q, vao = 150.0, 3.0
    d = _dados(perfil="CVS 300 × 57", vao=vao, variavel=bc.Carga(q=q), mesa_contida=True, travamentos=3)
    m, f, _, e = _analise(d, pf.Opcoes(finura=5, residual=False, torta=0, ondulada=0))
    z = _modulos(m)[1]
    c = m.colapso(f, m.flambagem(e), 1.8)
    assert c.fator * 1.10 == pytest.approx(345e3 * z / (q * vao ** 2 / 8), rel=0.03)
    assert c.plastica.max() > 0.003 and c.aproveitamento == pytest.approx(1 / c.fator)


def test_viga_deitada_chega_a_plastificacao_e_nao_passa():
    """Carga no plano das mesas: o garfo não pode segurar o giro das mesas (já deu 40 % a mais). Meio do vão, com 1/1.000 de endurecimento."""
    q, vao = 12.0, 4.0
    m, f, _, e = _analise(_dados(perfil="W 360 × 39,0", vao=vao, variavel=bc.Carga(qx=q)), pf.Opcoes(finura=5, residual=False, torta=0, ondulada=0))
    a, x = m.malha.larguras * m.malha.t, m.malha.sec[m.malha.tiras, 0]
    z = (a * np.where((x[:, 0] * x[:, 1] >= 0), np.abs(x.mean(axis=1)), np.abs(x).max(axis=1) / 2)).sum()
    c = m.colapso(f, m.flambagem(e), 1.2)
    assert c.fator * 1.10 == pytest.approx(345e3 * z / (q * vao ** 2 / 8), rel=0.05)


def test_barra_torta_entra_mesmo_com_os_primeiros_modos_todos_locais():
    d = _dados(perfil="Ue 300 × 100 × 25 × 2,00", aco="NBR 6650 CF-30", vao=7.0, variavel=bc.Carga(n=40.0))
    m, _, _, e = _analise(d, pf.Opcoes(finura=4))
    modos = m.flambagem(e)
    assert all(x.tipo not in pf.GLOBAIS for x in modos)
    glob = m.modo_global(e, modos)
    menor = min(n for _, n in ba.forcas_de_flambagem(m.secao, 7.0, 7.0, 7.0)) * 1e3
    assert 40 * glob.fator == pytest.approx(menor, rel=0.08)                          # a seção impedida de se deformar é um pouco mais rígida
    notas = m.imperfeicao(modos, glob)[1]
    assert len(notas) == 2 and notas[0].endswith("7,0 mm")


def test_u_comprimido_fica_com_o_pior_lado_da_imperfeicao():
    d = _dados(perfil='U 8" × 17,10', aco="ASTM A36", vao=2.0, variavel=bc.Carga(n=200.0))
    m, f, _, e = _analise(d, pf.Opcoes(finura=4))
    modos = m.flambagem(e)
    lados = [m.colapso(f, modos, 1.2, glob=m.modo_global(e, modos), lado=k).fator for k in (1, -1)]
    assert abs(lados[0] - lados[1]) > 0.05
    assert m.pior_colapso({bc.Q: 1.0}, e, modos, 1.2).fator == pytest.approx(min(lados), rel=0.02)


def test_quando_o_lado_da_imperfeicao_importa():
    def importa(perfil, **k):
        m, _, _, e = _analise(_dados(perfil=perfil, vao=4.0, variavel=bc.Carga(**k)), pf.Opcoes(finura=4))
        return m.lado_importa(m.modo_global(e, m.flambagem(e)).forma, {bc.Q: 1.0})
    assert not importa("CVS 300 × 57", n=100.0)
    assert not importa("CVS 300 × 57", n=100.0, q=5.0)
    assert importa("CVS 300 × 57", n=100.0, q=5.0, qx=1.0)
    assert importa('U 8" × 17,10', n=100.0)


def test_coluna_torta_fica_entre_o_primeiro_escoamento_e_euler():
    """Sem tensão residual a barra passa um pouco do primeiro escoamento (Perry); com ela, resiste menos que ele."""
    vao = 4.0
    d = _dados(perfil="CVS 300 × 57", vao=vao, variavel=bc.Carga(n=1000.0))
    r = {}
    for residual in (False, True):
        m, f, _, e = _analise(d, pf.Opcoes(finura=5, residual=residual, ondulada=0))
        r[residual] = m.colapso(f, m.flambagem(e), 1.4).fator * 1100
    s = m.secao
    ne, ny = math.pi ** 2 * E * s.iy / vao ** 2 * 1e3, 345e3 * _modulos(m)[0]
    b = ny + (1 + vao / 1000 * s.b / 2 * s.area / s.iy) * ne
    perry = (b - math.sqrt(b * b - 4 * ny * ne)) / 2
    assert 0.99 * perry < r[False] < 1.06 * perry < ne
    assert 0.85 * perry < r[True] < perry


def test_verificar_junta_tudo_e_aceita_cancelar():
    d = _dados(perfil="VS 250 × 27", vao=2.0, variavel=bc.Carga(q=60.0), permanente=bc.Carga(q=10.0))
    andou = []
    r = pf.verificar(d, pf.Opcoes(finura=4, perna=4.0), avanco=lambda t, p: andou.append(p))
    assert [c.nome for c in r.combinacoes] == [bc.texto_da_combinacao(c) for c in bc.combinacoes_ultimas(d)]
    assert r.critica.nome == "1,5·G + Q" and r.critica.colapso.fator > 0
    assert {s.mesa for s in r.soldas} == {"Mesa de cima", "Mesa de baixo"} and all(s.aproveitamento > 0 for s in r.soldas)
    assert r.ok == (r.critica.colapso.fator >= 1 and max(s.aproveitamento for s in r.soldas) <= 1)
    assert andou == sorted(andou) and andou[-1] < 1
    with pytest.raises(pf.Cancelado):
        pf.verificar(d, cancelar=lambda: True)


def test_o_que_nao_cobre_avisa():
    for k in ({"perfil": '2L 2.1/2" × 3/8"', "apoio": 0.05}, {"perfil": 'L 4" × 3/8"', "apoio": 0.05}):
        with pytest.raises(ba.NaoPrevisto):
            pf.Modelo(_dados(**k))


# ------------------------------------------------------------------------------------------------ MET.24d: o mesmo resultado em qualquer máquina
def test_modos_nao_dependem_do_sinal_nem_da_base_que_o_autovetor_traz():
    acaso = np.random.default_rng(7)
    x = np.linalg.qr(acaso.standard_normal((60, 4)))[0]
    mi = np.array([1.0, 0.5, 0.5 * (1 - 1e-9), 0.2])                                # os do meio são o mesmo autovalor
    giro = np.eye(4)
    giro[1:3, 1:3] = np.linalg.qr(acaso.standard_normal((2, 2)))[0]
    giro[[0, 3]] *= -1
    a, b = pf._repetivel(mi, x), pf._repetivel(mi, x @ giro)
    assert np.abs(a - b).max() < 1e-12
    assert np.abs(a[:, [0, 3]]) == pytest.approx(np.abs(x[:, [0, 3]]))                # sozinhos, só o sinal muda
    assert a.T @ a == pytest.approx(np.eye(4), abs=1e-12)


@pytest.mark.parametrize("perfil, aco, vao, q", [("VS 250 × 27", "ASTM A36", 2.0, 62.0),
                                                 pytest.param("TQ 100 × 3,00", "ASTM A36", 1.35, 48.0, marks=pytest.mark.lento)])
def test_colapso_fica_com_o_pior_sentido_da_onda_da_chapa(monkeypatch, perfil, aco, vao, q):
    """A onda da chapa soma com a barra torta ou a alivia: fica o pior dos dois, qualquer que seja o sinal com que os modos saíram."""
    m, f, u, e = _analise(_dados(perfil=perfil, aco=aco, vao=vao, variavel=bc.Carga(q=q)), pf.Opcoes(finura=4, ponto_da_carga=pm.SOBRE_A_ALMA))
    modos = m.flambagem(e)
    glob = m.modo_global(e, modos)
    assert m._modo_de_chapa(modos) is not None and not m.lado_importa(glob.forma, {bc.Q: 1.0})
    estimado = pf._estimativa(pf.Combinacao("", {bc.Q: 1.0}, u, m.von_mises(e), modos), m.aco.fy)
    cada = {onda: m.colapso(f, modos, estimado, glob=glob, onda=onda) for onda in (1, -1)}
    fatores = [c.fator for c in cada.values()]
    assert max(fatores) > 1.003 * min(fatores)                                       # o caso tem mesmo dois sentidos
    # o modo da chapa saindo com o sinal que alivia: o primeiro sentido calculado é o mais resistente
    sinal, monta = max(cada, key=lambda k: cada[k].fator), m.imperfeicao
    monkeypatch.setattr(m, "imperfeicao", lambda modos, glob, lado, onda: monta(modos, glob, lado, onda * sinal))
    assert m.pior_colapso({bc.Q: 1.0}, e, modos, estimado).fator == pytest.approx(min(fatores), rel=0.003)


def test_dois_lados_ao_mesmo_tempo_dao_o_mesmo_que_um_depois_do_outro():
    """MET.24f: o segundo lado no processo de trabalho. E a flambagem com a matriz deslocada dá os modos da procura direta."""
    d, op = _dados(perfil="VS 250 × 27", aco="ASTM A36", vao=2.0, variavel=bc.Carga(q=62.0)), pf.Opcoes(finura=3, ponto_da_carga=pm.SOBRE_A_ALMA)
    with um_fio_de_algebra():
        m, _, u, e = _analise(d, op)
        for _ in range(2):                                                            # sem e com as formas da combinação anterior
            modos, direta = m.flambagem(e), m._modos(m._geometrica(e), m.kl, m.lu, pf.MODOS)
            assert [k.fator for k in modos] == pytest.approx([k.fator for k in direta], rel=1e-6)
            assert max(np.abs(a.forma - b.forma).max() for a, b in zip(modos, direta, strict=True)) < 1e-3
        estimado = pf._estimativa(pf.Combinacao("", {bc.Q: 1.0}, u, m.von_mises(e), modos), m.aco.fy)
        sozinho, cargas = m.pior_colapso({bc.Q: 1.0}, e, modos, estimado), []
        with pp.Ajudante(d, op) as ajudante:
            ajudante.serve = True
            junto = m.pior_colapso({bc.Q: 1.0}, e, modos, estimado, avanco=cargas.append, ajudante=ajudante)
            assert ajudante.serve and cargas
        assert junto.fator == pytest.approx(sozinho.fator, rel=1.5 * pf.PRECISAO)
        ajudante = pp.Ajudante(d, op)
        ajudante.serve = False                                                        # sem memória para outro processo
        assert m.pior_colapso({bc.Q: 1.0}, e, modos, estimado, ajudante=ajudante).fator == pytest.approx(sozinho.fator, rel=1e-9)


# ------------------------------------------------------------------------------------------------ MET.24c: força que entra pela mesa
def _travada(perfil, onde, **k):
    d = _dados(perfil=perfil, travamentos=1, **k)
    m, f, _, e = _analise(d, pf.Opcoes(ponto_da_carga=onde, finura=6))
    return m, f, e, m.flambagem(e)


def test_flambagem_da_alma_sob_a_carga_concentrada():
    """Fcr = 0,9·kF·E·tw³/hw com kF = 6 + 2·(hw/a)² (EN 1993-1-5, 6.4 e figura 6.1), para a chapa simplesmente apoiada nas mesas."""
    vao = 2.0
    m, _, _, modos = _travada("VS 400 × 53", pm.SOBRE_A_ALMA, vao=vao, posicao_p=1.0, apoio_p=0.1, mesa_contida=True, variavel=bc.Carga(p=100.0))
    s = m.secao
    hw = s.h - 2 * s.tf
    assert modos[0].tipo == pf.ENRUGAMENTO
    assert 100 * modos[0].fator == pytest.approx(0.9 * (6 + 2 * (hw / vao) ** 2) * E * 1e3 * s.tw ** 3 / hw, rel=0.08)


def test_enrugamento_no_perfil_soldado_fica_entre_a_formula_e_a_flambagem_elastica():
    """NBR 8800:2024, 5.7.4.2-a e 5.7.3.2-a sem γa1, à mão: a alma enruga acima da fórmula e abaixo do dobro dela."""
    m, f, e, modos = _travada("VS 400 × 53", pm.SOBRE_A_ALMA, vao=2.0, posicao_p=1.0, apoio_p=0.1, mesa_contida=True, variavel=bc.Carga(p=100.0))
    s, fy = m.secao, 345e3
    enruga = 0.66 * s.tw ** 2 * (1 + 3 * 0.1 / s.h * (s.tw / s.tf) ** 1.5) * math.sqrt(E * 1e3 * fy * s.tf / s.tw)
    achado = 100 * m.colapso(f, modos, 2.0).fator * 1.10
    assert enruga < achado < 1.4 * enruga and achado < 100 * modos[0].fator


@pytest.mark.parametrize("no_apoio, menor, maior", [(False, 0.72, 1.0), (True, 0.85, 1.0)])
def test_enrugamento_no_perfil_dobrado_contra_o_anexo_d(no_apoio, menor, maior):
    """NBR 14762:2010, Anexo D, Ue com a mesa solta: Pn = α·t²·fy·(1 − αr·√(ri/t))·(1 + αc·√(c/t))·(1 − αh·√(h/t)), sem γ. A malha fica abaixo, a favor da
    segurança (D-3191)."""
    t, c, fy = 2.0, 50.0, 300.0
    alfa, ar, ac, ah = (4.3, 0.14, 0.35, 0.02) if no_apoio else (15.8, 0.23, 0.14, 0.01)
    pn = alfa * t ** 2 * fy * (1 - ar) * (1 + ac * math.sqrt(c / t)) * (1 - ah * math.sqrt((200 - 4 * t) / t)) / 1e3
    k = {"apoio": 0.05} if no_apoio else {"apoio_p": 0.05}
    m, f, e, modos = _travada("Ue 200 × 75 × 20 × 2,00", pm.SOBRE_A_ALMA, aco="NBR 6650 CF-30", vao=1.2, posicao_p=0.6, variavel=bc.Carga(p=20.0), **k)
    assert modos[0].tipo == pf.ENRUGAMENTO
    achado = m.colapso(f, modos, 0.8).fator * 1.10 * 20 / (2 if no_apoio else 1)
    assert menor * pn < achado < maior * pn


def _arco(lado, dobra=0.0045):
    """Um nó no fim de uma dobra, preso à chapa por uma mola de 1.000 kN/m."""
    return pf.Rolagem(pf.Assento(np.array([0]), np.array([[1000.0]]), lado, True, np.array([dobra])), np.zeros(1))


@pytest.mark.parametrize("lado, sentido", [(0, 1), (1, -1)])
def test_dobra_rola_na_chapa_como_um_circulo(lado, sentido):
    """À mão: a dobra de raio 4,5 mm gira 0,2 rad e a mesa levanta. O contato fica na vertical do centro do arco, a 4,5·sen 0,2 = 0,894 mm do fim da
    dobra, e a força R na chapa dá ali o momento R·0,894 mm, que se opõe ao giro."""
    r, giro, w = 4.5e-3, 0.2, -sentido * 2e-3
    p, u = _arco(lado), np.zeros(6)
    u[2], u[3] = w, sentido * giro
    contato = w - sentido * r * (1 - math.cos(giro))                                 # o que a chapa sente
    f = p.avaliar(u, False)[0][0]
    assert 1000 * w + f[0] == pytest.approx(1000 * contato)
    assert f[1] == pytest.approx(sentido * 1000 * abs(contato) * r * math.sin(giro))
    assert f[1] * u[3] > 0                                                           # força interna no sentido do giro: resiste
    k, passo = p.avaliar(u, True)[1][0], 1e-7
    for j, g in enumerate((2, 3)):
        a, b = u.copy(), u.copy()
        a[g], b[g] = a[g] + passo, b[g] - passo
        assert k[:, j] == pytest.approx((p.avaliar(a, False)[0][0] - p.avaliar(b, False)[0][0]) / (2 * passo), rel=1e-5, abs=1e-6)
    u[3] *= -1                                                                       # a mesa encosta na chapa: a força fica no fim da dobra
    assert not p.avaliar(u, False)[0].any()


def test_so_rola_o_que_e_empurrado_contra_a_chapa():
    d = _dados(perfil="Ue 200 × 75 × 20 × 2,00", aco="NBR 6650 CF-30", vao=1.2, posicao_p=0.6, apoio=0.05, apoio_p=0.05, variavel=bc.Carga(p=10.0))
    def rolagens(d, onde=pm.SOBRE_A_ALMA):
        m = pf.Modelo(d, pf.Opcoes(ponto_da_carga=onde, finura=4))
        return [(r.a.lado, r.a.e_apoio) for r in m._rolagens(m.carga({bc.Q: 1.0}))]
    assert rolagens(d) == [(0, True), (0, True), (1, False)]
    assert rolagens(d, pm.NO_MEIO_DA_MESA) == [(0, True), (0, True)]
    assert rolagens(replace(d, variavel=bc.Carga(p=-10.0))) == []                    # arrancamento: quem segura é a fixação
    assert rolagens(replace(d, perfil="VS 200 × 25", aco="ASTM A572 Gr. 50")) == []


def test_mesa_apoiada_nao_engasta():
    """A flecha da barra apoiada em 100 mm da mesa é a da biapoiada (Timoshenko)."""
    d = _dados(perfil="VS 300 × 46", vao=6.0, apoio=0.1, variavel=bc.Carga(q=3.0))
    m, f, u, _ = _analise(d, pf.Opcoes(finura=5))
    s, x = m.secao, m.malha.x
    w = -u.reshape(len(x), m.malha.ns, 6)[np.argmin(np.abs(x - 3.0)), 0, 2]
    assert x[0] == pytest.approx(-0.05) and f.reshape(-1, 6)[:, 2].sum() == pytest.approx(-18.0)
    assert w == pytest.approx(_flecha(bc.BIAPOIADA, 3.0, 6.0, E * s.ix * 1e3, G * s.tw * (s.h - s.tf) * 1e3), rel=0.03)


# ------------------------------------------------------------------------------------------------ MET.24c: terça contínua
def _reacoes(m, f, u):
    r = ((m.K - m.extra) @ u - f).reshape(len(m.malha.x), -1, 6)[:, :, 2].sum(axis=1)
    return [float(r[m.malha.secao(x)]) for x in m.apoios]


def test_linha_corrida_de_tres_vaos_pela_tabela():
    """q em três vãos iguais: 0,4·qL e 1,1·qL; com carga só nos extremos, 0,45·qL e 0,55·qL. Flecha do vão extremo carregado inteiro: 0,0069·qL⁴/EI."""
    q, L = 1.5, 6.0
    d = _dados(perfil="Cartola 100 × 80 × 20 × 2,00", aco="NBR 6650 CF-30", esquema=bc.CONTINUA, vao=L, variavel=bc.Carga(q=q))
    m = pf.Modelo(d, pf.Opcoes(finura=4))
    for acao, tabela in ((bc.Q, (0.4, 1.1, 1.1, 0.4)), ("Q(ímpares)", (0.45, 0.55, 0.55, 0.45))):
        f = m.carga({acao: 1.0})
        u = m.linear(f)
        assert _reacoes(m, f, u) == pytest.approx([k * q * L for k in tabela], rel=0.01)
        if acao == bc.Q:
            alma = m.contorno.almas[0][0]
            w = -u.reshape(len(m.malha.x), m.malha.ns, 6)[:, alma, 2]
            assert w[m.malha.x < L].max() == pytest.approx(0.0069 * q * L ** 4 / (E * m.secao.ix * 1e3), rel=0.05)


def test_no_transpasse_a_inercia_e_a_soma_dos_dois_perfis():
    """Espessuras diferentes no vão extremo: área em cada trecho e reações iguais às da viga de inércia variável, montada aqui por integração."""
    d = _dados(perfil="Ze 200 × 75 × 20 × 2,00", aco="NBR 6650 CF-30", esquema=bc.CONTINUA, numero_vaos=2, vao=5.0, transpasses=(0.4,) * 3,
               variavel=bc.Carga(q=1.0))
    m = pf.Modelo(d, pf.Opcoes(finura=4))
    x = m.malha.nos[m.malha.quads[:, 0], 0]
    larg, dx = m.malha.larguras[m.malha.tira], m.malha.nos[m.malha.quads[:, 1], 0] - x
    def area(a, b):
        k = (x >= a - 1e-9) & (x < b - 1e-9)
        return (larg * dx * m.malha.espessura)[k].sum() / (b - a)
    assert area(4.6, 5.4) == pytest.approx(2 * area(0.0, 4.6), rel=1e-6)
    f = m.carga({bc.Q: 1.0})
    # reação central pela flecha nula no apoio: ∫M·m/EI, com EI dobrado a 0,4 m do apoio
    z = np.linspace(0, 5, 20001)
    ei = np.where(z > 4.6, 2.0, 1.0)
    central = np.trapezoid((5 * z - z * z / 2) * (z / 2) / ei, z) / np.trapezoid((z / 2) ** 2 / ei, z)
    assert _reacoes(m, f, m.linear(f))[1] == pytest.approx(central, rel=0.01)


def test_terca_de_muitos_vaos_nao_alonga_a_malha():
    """Com o elemento muito comprido a flambagem das chapas sairia alta: a linha que não cabe é recusada."""
    longa = _dados(perfil="Ze 150 × 60 × 20 × 2,00", esquema=bc.CONTINUA, vao=6.0, numero_vaos=8, transpasses=(0.3, 0.3, 0.3), variavel=bc.Carga(q=1.0))
    with pytest.raises(pm.NaoPrevisto, match="menos vãos"):
        pf.malha_da_barra(longa)
    m = pf.malha_da_barra(replace(longa, numero_vaos=5))
    assert np.diff(m.x).max() < 2.6 * 1.25 * 0.15 / 8 and not m.avisos


@pytest.mark.parametrize("perfil", ['L 4" × 1/4"', '2L 4" × 1/4"', "TC 101,60 × 6,30"])
def test_carga_que_assenta_na_cantoneira_e_no_tubo(perfil):
    m, _, _, e = _analise(_dados(perfil=perfil, aco="ASTM A36", vao=0.4, posicao_p=0.2, apoio_p=0.05, variavel=bc.Carga(p=5.0)),
                          pf.Opcoes(finura=5, ponto_da_carga=pm.SOBRE_A_ALMA))
    assert all(k.fator > 1 for k in m.flambagem(e))


@pytest.mark.parametrize("ponto", pm.PONTOS_DA_CARGA)
def test_dupla_cantoneira_com_a_carga_em_cada_ponto_da_secao(ponto):
    """A carga no plano de simetria não torce: nos quatro pontos, a flecha do meio é 5·q·L⁴/(384·E·I), mais o cisalhamento."""
    L, q = 2.0, 1.0
    m, _, u, _ = _analise(_dados(perfil='2L 3" × 1/4"', aco="ASTM A36", vao=L, ligacoes=5, variavel=bc.Carga(q=q)), pf.Opcoes(finura=5, ponto_da_carga=ponto))
    meio = u.reshape(-1, 6)[m.malha.nos_da_secao(m.malha.secao(L / 2))]
    assert -meio[:, 2].mean() == pytest.approx(5 * q * L ** 4 / (384 * E * 1000 * m.secao.ix), rel=0.05)
    assert np.abs(meio[:, 1].mean()) < 0.01 * np.abs(meio[:, 2].mean())


def test_carga_na_ponta_do_balanco_assenta_inteira():
    d = _dados(perfil="Ue 200 × 75 × 20 × 2,00", aco="NBR 6650 CF-30", esquema=bc.BALANCO, vao=1.0, posicao_p=1.0, apoio_p=0.1, variavel=bc.Carga(p=2.0))
    m = pf.Modelo(d, pf.Opcoes(finura=5, ponto_da_carga=pm.SOBRE_A_ALMA))
    f = m.acoes[bc.Q].reshape(-1, 6)[:, 2]
    assert -f.sum() == pytest.approx(2.0) and -f @ m.malha.nos[:, 0] == pytest.approx(2.0 * 1.0)


# ------------------------------------------------------------------------------------------------ MET.24c: dupla cantoneira
def test_dupla_cantoneira_flamba_inteira_ou_um_perfil_de_cada_vez():
    """Bem ligada, a força de Euler do conjunto; ligada só nas pontas, um perfil sozinho entre rotulado (K = 1) e engastado (K = 0,5) no menor raio."""
    nome, L, n = '2L 3" × 1/4"', 2.5, 100.0
    achado = {}
    for ligacoes in (0, 5):
        m, _, _, e = _analise(_dados(perfil=nome, aco="ASTM A36", vao=L, ligacoes=ligacoes, variavel=bc.Carga(n=n)), pf.Opcoes(finura=5))
        achado[ligacoes] = m.flambagem(e)[0]
        assert len(m.malha.ligados) == ligacoes + 2 and m.malha.area == pytest.approx(m.secao.area, rel=0.01)
    s = m.secao
    euler = math.pi ** 2 * E * s.ix * 1e3 / L ** 2
    um = math.pi ** 2 * E * s.area * s.rmin_componente ** 2 * 1e3 / L ** 2
    assert achado[5].tipo == pf.FLEXAO and n * achado[5].fator == pytest.approx(euler, rel=0.03)
    assert achado[0].tipo == pf.COMPONENTE and um < n * achado[0].fator < 4 * um


# ------------------------------------------------------------------------------------------------ MET.24g: ligação da dupla cantoneira
def _dupla(op=None, **k):
    return _analise(_dados(**({"perfil": '2L 3" × 1/4"', "aco": "ASTM A36", "vao": 2.0, "ligacoes": 5} | k)), op or pf.Opcoes(finura=5, parafuso=12.7))


def test_forca_na_ligacao_da_dupla_cantoneira():
    """Fletida no plano das abas horizontais, cada chapa passa o que muda na força normal de uma cantoneira: sem carga ao longo da barra, é o
    equilíbrio dela. Com as chapas flexíveis, fica um pouco abaixo de V·Q/I vezes o espaçamento, e a soma até o meio não passa de M·Q/I."""
    q, L = 3.0, 2.0
    m, _, u, _ = _dupla(variavel=bc.Carga(qx=q))
    x = m.malha.nos[m.malha.quads[:, :2], 0]

    def normal(corte: float) -> float:
        e = np.flatnonzero((x[:, 0] < corte) & (x[:, 1] > corte) & (m.malha.nos[m.malha.quads, 1].mean(axis=1) < 0))
        return np.einsum("mij,mj->mi", m.ke[e], u[m.gl[e]]).reshape(-1, 4, 6)[:, [1, 2], 0].sum()                  # na face da direita

    f = m.forcas_nas_ligacoes(u)
    centros = [(a + b) / 2 for a, b in m.malha.ligados[1:-1]]
    assert len(f) == 5
    for c, v in zip(centros, f):
        assert v[0] == pytest.approx(normal(c + 0.08) - normal(c - 0.08), abs=1e-6)          # N à direita − N à esquerda − o que a chapa leva = 0
    um = m.secao.area / 2
    e = math.sqrt((m.secao.iy - m.secao.ix) / m.secao.area)                             # abas iguais: as duas inércias próprias são iguais
    cheia = q * (L / 2 - centros[0]) * um * e / m.secao.iy * L / 6
    assert 0.7 * cheia < abs(f[0, 0]) < cheia
    assert abs(f[2, 0]) < 1e-6 * cheia                                                  # no meio do vão não há cortante


def test_o_que_separa_as_cantoneiras_e_tracao_no_parafuso():
    m, *_ = _dupla(variavel=bc.Carga(q=1.0))
    f = np.zeros((len(m.malha.nos), 6))
    nos = m.malha.nos_da_secao(m.malha.secao(1.0))
    y = m.malha.nos[nos, 1]
    for lado in (-1, 1):
        k = nos[np.sign(y) == lado]
        f[k, 1] = lado * 2.0 / len(k)
    v = m.forcas_nas_ligacoes(m.linear(f.ravel()))
    assert 1.0 < v[2, 1] <= 2.5 and cd.Forcas(*v[2]).tracao(76.2) >= v[2, 1]
    assert cd.Forcas(0, -5.0, 0).tracao(76.2) == 0


def test_forca_minima_na_ligacao_comprimida():
    """EN 1993-1-1, 6.4.1, à mão: e0 = L/500, M = N·e0/(1 − N/Ncr), V = π·M/L e V·Q/I no espaçamento."""
    n, L = 100.0, 2.5
    m, *_ = _dupla(vao=L, ligacoes=2, variavel=bc.Carga(n=n))
    s = m.secao
    e = math.sqrt((s.iy - s.ix) / s.area)
    ncr = math.pi ** 2 * 200e6 * s.iy / L ** 2
    v = math.pi / L * n * L / 500 / (1 - n / ncr)
    assert m.forca_minima_na_ligacao({bc.Q: 1.0}) == pytest.approx(v * s.area / 2 * e / s.iy * L / 3, rel=0.02)
    assert m.forca_minima_na_ligacao({bc.Q: -1.0}) == 0


def test_parafuso_da_ligacao_a_mao():
    """A325 de 1/2" protendido numa aba de 76,2 × 6,35 mm (A36), chapa de 8 mm: 12 kN de corte, 1 kN que separa e 6 kN·cm."""
    aco, f = bc.buscar_aco("ASTM A36"), cd.Forcas(12.0, 1.0, 0.0, mz=0.06)
    c = {k.titulo: k for k in cd.conferir_parafuso(f, 12.7, "ASTM A325", 76.2, 6.35, 8.0, aco, True)}
    ab, k = math.pi * 12.7 ** 2 / 4, 1 - 0.4 * (8 / 25.4 - 0.25)
    corte, tracao = k * 0.4 * ab * 825 / 1.35 / 1000, 0.75 * ab * 825 / 1.35 / 1000
    ft = 1.0 + 0.06 / 0.03
    assert c["Cisalhamento no parafuso"].rd == pytest.approx(corte) and c["Tração no parafuso"].rd == pytest.approx(tracao)
    assert c["Tração no parafuso"].sd == pytest.approx(ft)
    assert c["Tração e cisalhamento combinados"].sd == pytest.approx((12 / corte) ** 2 + (ft / tracao) ** 2)
    lf = 30 - 14.2 / 2
    assert c["Pressão de contato na aba"].rd == pytest.approx(min(1.2 * lf, 2.4 * 12.7) * 6.35 * 400 / 1.35 / 1000)
    assert c["Pressão de contato na chapa"].rd == pytest.approx(min(1.2 * lf, 2.4 * 12.7) * 8 * 400 / 1.35 / 1000)
    assert c["Deslizamento em serviço"].rd == pytest.approx(0.8 * 0.3 * 53 * (1 - 0.7 * ft / (0.8 * 53)))
    assert "Deslizamento em serviço" not in {k.titulo for k in cd.conferir_parafuso(f, 12.7, "4.6", 76.2, 6.35, 8.0, aco, False)}


def test_solda_da_ligacao_a_mao():
    """Dois filetes de 60 mm, a 76,2 mm um do outro, perna de 4 mm: cada esforço sozinho e depois juntos."""
    aco, lw, h = bc.buscar_aco("ASTM A36"), 0.06, 0.0762

    def total(**k):
        return cd.conferir_solda(cd.Forcas(**({"longitudinal": 0.0, "lateral": 0.0, "vertical": 0.0} | k)), 4.0, "E70", 76.2, 6.35, 8.0, aco)[0]
    assert total(longitudinal=12.0).sd == pytest.approx(12 / 0.12)
    assert total(mx=0.06).sd == pytest.approx(0.06 / h / lw)
    assert total(mz=0.06).sd == pytest.approx(0.06 / 2 / (lw ** 2 / 6))
    raio, polar = math.hypot(lw / 2, h / 2), 2 * lw ** 3 / 12 + 2 * lw * (h / 2) ** 2
    assert total(my=0.06).sd == pytest.approx(0.06 * raio / polar)
    a = 4 / math.sqrt(2)
    assert total(longitudinal=12.0).rd == pytest.approx(0.6 * 485 * a / 1.35)
    assert total(vertical=12.0).rd == pytest.approx(1.5 * 0.6 * 485 * a / 1.35)


def test_barra_so_atende_com_a_ligacao(monkeypatch):
    d = _dados(perfil='2L 3" × 1/4"', aco="ASTM A36", vao=2.0, ligacoes=2, variavel=bc.Carga(n=60.0))
    r = pf.verificar(d, pf.Opcoes(finura=4, parafuso=12.7))
    g = r.ligacao
    assert g.minima and r.ok and g.pela_forca < 1 and not any("não são verificadas" in a for a in r.avisos)
    ruim = lg.Conferencia("x", "", 2.0, 1.0)
    assert not replace(r, ligacao=replace(g, conferencias=(ruim,))).ok
    sem = pf.Modelo(replace(d, afastamento=0.0), pf.Opcoes(finura=4, perna=3.0))
    assert not sem.confere_ligacoes and any("não há onde soldar" in a for a in pf._avisos(sem))


# ------------------------------------------------------------------------------------------------ MET.24c: caixão e a solda dele
@pytest.mark.parametrize("perfil", ["2U 150 × 50 × 3,00", "2Ue 150 × 60 × 20 × 2,65"])
@pytest.mark.parametrize("continua", [True, False])
def test_forca_na_junta_do_caixao_pela_formula_de_jourawski(perfil, continua):
    """Carga no plano das mesas, no centro: em cada junta passa metade de V·Q/I, com Q de um dos dois perfis. Na intermitente, cada cordão junta o fluxo do
    trecho dele; somadas da ponta ao meio do vão, as duas dão a força normal de um perfil, M·Q/I."""
    q, L = 5.0, 3.0
    m, _, u, _ = _analise(_dados(perfil=perfil, aco="NBR 6650 CF-30", vao=L, solda_continua=continua, variavel=bc.Carga(qx=q)), pf.Opcoes(finura=5))
    s, x = m.secao, m.malha.x
    um = bc.secao_da_barra(perfil[1:])
    Q = um.area * (s.b / 2 - um.xg)
    assert m.malha.area == pytest.approx(s.area, rel=0.015)
    junta = m.forcas_na_junta(u)
    metade = x < L / 2 - 1e-6
    for k in (0, 1):
        assert abs(junta[k, metade, 0].sum()) == pytest.approx(q * L ** 2 / 8 * Q / s.iy / 2, rel=0.04)
    if continua:
        i = m.malha.secao(L / 4)
        assert abs(junta[0, i, 0]) / m.malha.tributaria()[i] == pytest.approx(q * L / 4 * Q / s.iy / 2, rel=0.05)


def test_solda_do_caixao_a_mao():
    """10.2.2 (dois U) e 10.2.4 (dois Ue), por metro de cordão."""
    aco = bc.buscar_aco("NBR 6650 CF-30")                                             # fy 300, fu 420 ou o da tabela
    normal, corte, juntas = cx.conferir_solda(pd.CAIXA_U, 3.0, 6.0, aco, 100.0, 20.0, 30.0, 0.05, 485.0)
    assert normal.sd == pytest.approx(20 + 6 * 0.05 / 0.003) and normal.rd == pytest.approx(3 * aco.fy / 1.1)
    assert corte.sd == pytest.approx(math.hypot(100, 30)) and corte.rd == pytest.approx(3 * min(0.6 * 485 / 1.25, 0.6 * aco.fy / 1.1))
    assert juntas.aproveitamento == pytest.approx(math.hypot(normal.aproveitamento, corte.aproveitamento))
    a, b, c, d = cx.conferir_solda(pd.CAIXA_UE, 2.65, 5.3, aco, 100.0, 20.0, 30.0, 0.0, 485.0)
    assert a.sd == pytest.approx(math.hypot(20, 30)) and a.rd == pytest.approx(0.83 * 2.65 * aco.fu / 1.65)
    assert b.sd == 100 and b.rd == pytest.approx(0.75 * 2.65 * aco.fu / 1.80)
    assert d.sd == pytest.approx(math.hypot(100, 20, 30)) and d.rd == pytest.approx(0.75 * 0.5 * 5.3 * 485 / 1.65)
    assert len(cx.conferir_solda(pd.CAIXA_UE, 2.0, 4.0, aco, 1.0, 0.0, 0.0, 0.0, 485.0)) == 3     # até 2,5 mm só o metal-base


def test_cordoes_do_caixao():
    """De eixo a eixo, no máximo o pedido; contínuos numa altura junto dos apoios e da carga concentrada."""
    d = _dados(perfil="2U 150 × 50 × 3,00", aco="NBR 6650 CF-30", vao=3.0, espacamento_solda=0.3, posicao_p=1.0, variavel=bc.Carga(p=5.0))
    lig = pf.malha_da_barra(d, pf.Opcoes(cordao=0.06)).ligados
    assert lig[0] == pytest.approx((0.0, 0.15)) and lig[-1] == pytest.approx((2.85, 3.0))
    assert any(p == pytest.approx((0.925, 1.075)) for p in lig)
    assert all(b - a <= 0.24 + 1e-9 for (_, a), (b, _) in zip(lig, lig[1:]))
    assert len(pf.malha_da_barra(bc.replace(d, espacamento_solda=0.05), pf.Opcoes(cordao=0.06)).ligados) == 1
    assert pf.malha_da_barra(bc.replace(d, solda_continua=True)).ligados == ((0.0, 3.0),)


def test_coluna_em_caixao_perde_pouco_com_a_solda_intermitente():
    """Local da contínua igual à das faixas finitas; a intermitente fica entre ela e a de um perfil isolado."""
    nome, n = "2U 150 × 50 × 2,00", 100.0
    fator = {}
    for continua in (True, False):
        m, _, _, e = _analise(_dados(perfil=nome, aco="NBR 6650 CF-30", vao=1.2, solda_continua=continua, variavel=bc.Carga(n=n)), pf.Opcoes(finura=6))
        fator[continua] = n / m.secao.area / 1e3 * m.flambagem(e)[0].fator
    mm = (pd.CAIXA_U, 150.0, 50.0, 2.0, 0.0, 2.0)
    fechada, isolada = (cx.criticos(*mm, continua, "N").local.fator for continua in (True, False))
    assert fator[True] == pytest.approx(fechada, rel=0.04)
    assert isolada < fator[False] < fator[True]
