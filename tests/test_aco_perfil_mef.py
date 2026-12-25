"""MET.24: barra de aço por elementos finitos de casca. Oráculos independentes: elástica do balanço (Bisshopp e Drucker, 1945), fórmula do
momento crítico com a altura da carga (Clark e Hill, 1960), Euler e a teoria de Vlasov, faixas finitas (MET.7), V·Q/I, momento de
plastificação e o primeiro escoamento da barra torta (Perry-Robertson)."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aco import barra_carregada as bc
from estructo.aco import barras as ba
from estructo.aco import faixas_finitas as ff
from estructo.aco import ligacoes as lg
from estructo.aco import perfil_malha as pm
from estructo.aco import perfil_mef as pf
from estructo.aco import perfis_dobrados as pd
from estructo.aco.materiais import E, G
from estructo.mef import analise as an
from estructo.mef import cascas_lote as cl
from estructo.mef import corrotacional as co
from estructo.mef import nao_linear as nl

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
    sis = nl.Sistema(pf._Montagem(k, k[livres][:, livres].tocsr(), livres, type("N", (), {"nos": nos})()), [casca], f)
    u, achados = np.zeros(len(f)), []
    for p in (0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0):
        u = pf._equilibrar(sis, u, p, np.linalg.norm(f))
        achados.append(u.reshape(-1, 6)[-1, [2, 0]])
    assert achados[3] == pytest.approx([0.3017, -0.0564], abs=0.002)
    assert achados[7] == pytest.approx([0.4935, -0.1606], abs=0.004)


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
    for k in ({"perfil": '2L 2.1/2" × 3/8"'}, {"esquema": bc.CONTINUA, "perfil": "Ze 200 × 75 × 20 × 2,00"}, {"perfil": "2Ue 200 × 75 × 25 × 2,65"}):
        with pytest.raises(ba.NaoPrevisto):
            pf.Modelo(_dados(**k))
