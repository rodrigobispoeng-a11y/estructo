"""AS.4b: I soldado de altura variável. Os oráculos são contas fechadas independentes do código, refeitas no próprio teste."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aco import altura_variavel as av
from estructo.aco import barras as ba
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import E, G, aco
from estructo.aco.secoes import na_altura, secao
from estructo.modelo import perfis_metalicos as pf
from tests.test_barras_no_portico_met20c2 import _barra, _da, _galpao, _snap, ss
from tests.test_verificacao_metalica_met21 import _de, _v, _verificar

IV = "IV 300/600 × 200 × 8 × 12,5"
A572 = aco("ASTM A572 Gr. 50")


# --- o perfil -------------------------------------------------------------------------------------------------------
def test_o_nome_traz_as_medidas():
    assert pf.nome_variavel(300, 600, 200, 8, 12.5) == IV
    p = pf.perfil(IV)
    assert (p.h, p.b, p.tw, p.tf, p.alturas) == (600, 200, 8, 12.5, (300, 600))
    assert IV in pf.catalogo() and IV not in list(pf.catalogo())              # acha pelo nome, sem entrar nas listas
    assert p.massa == pytest.approx(7850 * (2 * 0.2 * 0.0125 + 0.425 * 0.008))      # as três chapas, com a altura média
    assert secao(IV).area * 7850 == pytest.approx(p.massa)
    assert pf.na_altura(p, 0.5).h == 450 and pf.invertido(IV) == "IV 600/300 × 200 × 8 × 12,5"


@pytest.mark.parametrize("nome", ["IV 300/300 × 200 × 8 × 12,5", "IV 300/600 x 200 x 8 x 12,5", "IV 50/600 × 200 × 8 × 12,5",
                                  "IV 300,0/600 × 200 × 8 × 12,5", "IV 300/600 × 20 × 8 × 12,5", "", None])
def test_nome_que_nao_vale(nome):
    assert nome not in pf.catalogo()
    assert pf.catalogo().get(nome) is None


# --- a força de flambagem ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("razao", [1.5, 2.0, 3.0, 5.0])
def test_flambagem_com_inercia_do_quadrado_da_altura(razao):
    """EI·(x/x2)²·v″ + P·v = 0 é a equação de Euler-Cauchy: v = √x·sen(β·ln(x/x1)), com β² = P·x2²/(E·I2) − 1/4 e β·ln(x2/x1) = π.
    Barra biapoiada de x1 a x2, P = E·I2/x2²·(1/4 + π²/ln²(x2/x1)). É a coluna de duas mesas sem alma (Timoshenko e Gere, 2.14)."""
    L, x1 = 6.0, 6.0 / (razao - 1)
    x2 = x1 + L
    exato = 50.0 / x2 ** 2 * (0.25 + (math.pi / math.log(x2 / x1)) ** 2)
    achado = av.forca_critica(lambda t: 50.0 * ((x1 + t * L) / x2) ** 2, lambda t: 0.0, lambda t: 1.0, L)
    assert achado == pytest.approx(exato, rel=1e-3)


def test_torcao_da_barra_prismatica():
    assert av.forca_critica(lambda t: 3.0, lambda t: 2.0, lambda t: 0.5, 4.0) == pytest.approx((math.pi ** 2 * 3.0 / 16 + 2.0) / 0.5)


def test_flambagem_do_perfil_entre_a_da_menor_e_a_da_maior():
    modos = dict(av.flambagem(IV, 0.0, 1.0, 6.0, 6.0, 2.0))
    fina, alta = (math.pi ** 2 * E * na_altura(IV, t).ix / 36 for t in (0.0, 1.0))
    assert 1.5 * fina < modos["Flexão em x"] < alta
    assert modos["Flexão em y"] == pytest.approx(math.pi ** 2 * E * na_altura(IV, 0.0).iy / 4)
    solta = dict(av.flambagem(IV, 0.0, 1.0, 6.0, 9.0, 2.0))                    # flamba com outra barra: vale a menor
    assert solta["Flexão em x"] == pytest.approx(math.pi ** 2 * E * na_altura(IV, 0.0).ix / 81)


# --- as resistências, com a conta à mão ---------------------------------------------------------------------------------
def test_compressao_pela_menor_altura():
    """Seção de 300 mm: Ag = 2·20·1,25 + 27,5·0,8 = 72 cm². Alma 275/8 = 34,4 abaixo de 1,49·√(E/fy) = 35,9; mesa 100/12,5 = 8 abaixo de
    0,64·√(kc·E/fy) = 12,8, com kc = 4/√34,4 = 0,682: sem redução. Iy = 2·1,25·20³/12 + 27,5·0,8³/12 = 1667,8 cm⁴."""
    fy, iy = A572.fy, 2 * 0.0125 * 0.2 ** 3 / 12 + 0.275 * 0.008 ** 3 / 12
    ne = math.pi ** 2 * E * iy / 3.0 ** 2
    lam2 = 72e-4 * fy / ne
    r = av.compressao(IV, A572, 0.0, 1.0, 6.0, 6.0, 3.0)
    por_modo = dict(r.modos)
    assert por_modo["Flexão em y"] == pytest.approx(0.658 ** lam2 * 72e-4 * fy / 1.1 * 1e3, rel=1e-6)
    assert r.rd == min(por_modo.values())
    assert av.tracao(IV, A572, 0.0, 1.0).rd == pytest.approx(72e-4 * fy / 1.1 * 1e3)


def test_torcao_do_perfil_com_as_chapas_a_mao():
    """Mesma forma de deslocamento (meia onda de seno), integrada por Simpson com as propriedades das chapas: teto do autovalor, a menos de 2 %."""
    L, f, a = 6.0, 0.0125 * 0.2, 0.2 ** 3 * 0.0125 / 12
    x = np.linspace(0, 1, 2001)
    h = 0.3 + 0.3 * x
    hw, h0 = h - 0.025, h - 0.0125
    iy = 2 * a + hw * 0.008 ** 3 / 12
    ix = 2 * (f * (h0 / 2) ** 2 + 0.2 * 0.0125 ** 3 / 12) + 0.008 * hw ** 3 / 12
    j = (2 * 0.2 * 0.0125 ** 3 + hw * 0.008 ** 3) / 3
    r2 = (ix + iy) / (2 * f + hw * 0.008)
    w = np.ones_like(x)
    w[1:-1:2], w[2:-1:2] = 4, 2
    sen, cos, k = np.sin(math.pi * x) ** 2, np.cos(math.pi * x) ** 2, math.pi / L
    teto = ((E * iy * h0 ** 2 / 4 * k ** 4 * sen + G * j * k ** 2 * cos) * w).sum() / (r2 * k ** 2 * cos * w).sum()
    achado = dict(av.flambagem(IV, 0.0, 1.0, L, L, 2.0))["Torção"]
    assert 0.85 * teto < achado <= teto * (1 + 1e-6)


def test_flexao_pela_maior_altura_e_reducao_na_menor():
    """600 mm: Ix = [20·60³ − 19,2·57,5³]/12 = 55.826 cm⁴; W = 1.860,9; Z = 20·1,25·58,75 + 0,8·57,5²/4 = 2.130,0 cm³. Alma 575/8 = 71,9 abaixo de
    3,76·√(E/fy) = 90,6 e mesa 8 abaixo de 9,15; travada a 1 m, abaixo de 1,76·ry·√(E/fy): plastificação, Z·fy/1,1."""
    r = av.flexao_x(IV, A572, 0.0, 1.0, 1.0)
    assert r.modo == "Plastificação da seção"
    assert r.rd == pytest.approx(2130.0e-6 * A572.fy / 1.1 * 1e3, rel=1e-4)
    w = {h: (20 * h ** 3 - 19.2 * (h - 2.5) ** 3) / 12 / (h / 2) for h in (30, 60)}
    z = {h: 25 * (h - 1.25) + 0.2 * (h - 2.5) ** 2 for h in (30, 60)}
    assert w[60] == pytest.approx(1860.9, abs=0.1) and z[60] == pytest.approx(2130.0, abs=0.1)
    assert av.reducao_x(IV, 0.0, 1.0, 0.0) == pytest.approx(min(w[30] / w[60], z[30] / z[60]))
    assert av.reducao_x(IV, 0.0, 1.0, 1.0) == 1.0


def test_a_reducao_fica_a_favor_da_seguranca():
    """Em nenhuma seção o momento passa do que a barra prismática com a altura dela resistiria."""
    for nome in (IV, "IV 900/300 × 200 × 6,3 × 9,5", "IV 250/1000 × 250 × 9,5 × 16"):
        for lb in (1.0, 3.0, 6.0):
            r = av.flexao_x(nome, A572, 0.0, 1.0, lb)
            for t in np.linspace(0, 1, 9):
                assert r.rd * av.reducao_x(nome, 0.0, 1.0, t) <= ba.flexao_x(na_altura(nome, float(t)), A572, lb).rd * (1 + 1e-9)


def test_lb_maior_que_a_peca_vale_na_flexao():
    """D-3509 com altura variável: 3 m de peça num trecho de 6 m sem contenção lateral. O momento resistente é o da seção maior com Lb = 6 m e Cb = 1."""
    x = np.array([0.0, 1.5, 3.0])
    esf = np.zeros((1, 3, 6))
    esf[0, :, 4] = 0.0, 50.0, 100.0
    rd = {}
    for lb in ({}, {0: 6.0}):
        pior = ve._Pior()
        av.verificar(pior, IV, A572, ["C1"], x, esf, fracao=lambda v: v / 3.0, comprimento=3.0, lx=3.0, ly=3.0, trechos=[(0.0, 3.0)], viga=True,
                     axial_de_viga=ve.AXIAL_DE_VIGA, destravados=lb)
        rd[bool(lb)] = pior[ve.MX].resistente
    maior = na_altura(IV, 1.0)
    assert rd[True] == pytest.approx(ba.flexao_x(maior, A572, 6.0, 1.0).rd) and rd[False] == pytest.approx(ba.flexao_x(maior, A572, 3.0, 1.0).rd)
    assert rd[True] < rd[False]


def test_a_alma_mais_alta_pode_resistir_menos_ao_cortante():
    """tw = 4,75: h/tw = 275/4,75 = 57,9 e 875/4,75 = 184, elástica: V = 0,6·fy·d·tw·1,24·(λp/λ)²."""
    nome = "IV 300/900 × 200 × 4,75 × 12,5"
    fy, lp = A572.fy, 1.10 * math.sqrt(5.34 * E / A572.fy)
    assert av.cortante_y(nome, A572, 0.0).rd == pytest.approx(0.6 * fy * 0.3 * 0.00475 / 1.1 * 1e3)
    esperado = 0.6 * fy * 0.9 * 0.00475 * 1.24 * (lp / (0.875 / 0.00475)) ** 2 / 1.1 * 1e3
    assert av.cortante_y(nome, A572, 1.0).rd == pytest.approx(esperado)


def test_cortante_das_mesas_inclinadas():
    """Equilíbrio da seção: a força da mesa é M/h0 e a componente dela no plano da seção, M/h0·dh/dx. Balanço com carga P na ponta, M = P·x:
    com a altura crescendo para o engaste a mesa alivia; diminuindo, soma P·x/h0·|h′|."""
    x = np.linspace(0, 5, 11)
    m = 10.0 * x[None, :]
    assert not av.cortante_das_mesas(x, m, 0.3 + 0.06 * x).any()
    h = 0.6 - 0.06 * x
    assert av.cortante_das_mesas(x, -m, h)[0] == pytest.approx(10.0 * x / h * 0.06)


# --- no modelo e no 3D ----------------------------------------------------------------------------------------------------
def _obra(**k):
    p, e = _galpao()
    return p, e, _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0), perfil=k.pop("perfil", IV), **k)


def test_o_3d_tem_as_duas_alturas_e_o_volume_das_chapas():
    from estructo.geometria.solidos import solidos_do_elemento
    _p, e, b = _obra()
    s, = solidos_do_elemento(e, b.id)
    v = np.array(s.vertices)
    for x, h in ((0.0, 0.3), (6.0, 0.6)):
        z = v[np.abs(v[:, 0] - x) < 1e-9][:, 2]
        assert (z.min(), z.max()) == (pytest.approx(2.0 - h / 2), pytest.approx(2.0 + h / 2))
    assert s.volume == pytest.approx(6.0 * (2 * 0.2 * 0.0125 + 0.425 * 0.008))
    t = v[np.array(s.triangulos)]                                                                  # a malha fecha o mesmo volume
    assert np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6 == pytest.approx(s.volume, rel=1e-9)


def test_mesa_de_fora_reta_como_no_portico_de_galpao():
    """Abaixo da linha: a mesa de cima segue a linha lançada e só a de baixo inclina."""
    from estructo.geometria.solidos import solidos_do_elemento
    _p, e, b = _obra(pos_altura="Abaixo")
    v = np.array(solidos_do_elemento(e, b.id)[0].vertices)
    assert v[:, 2].max() == pytest.approx(2.0) and np.ptp(v[np.abs(v[:, 2] - 2.0) < 1e-9][:, 0]) == pytest.approx(6.0)
    assert v[:, 2].min() == pytest.approx(1.4) and v[np.abs(v[:, 0]) < 1e-9][:, 2].min() == pytest.approx(1.7)


# --- no pórtico -----------------------------------------------------------------------------------------------------------
def test_flecha_no_portico_e_a_da_integral():
    """Biapoiada de 6 m com 2 kN/m: δ no meio = ∫ M·m/(E·I(x)) dx, com M = q·x·(L − x)/2 e m = x/2, inércia das três chapas em cada seção."""
    p, e, b = _obra(articulada_inicio=True, articulada_fim=True, carga_permanente=2.0)
    s = _snap(p, e)
    bs = _da(s, b.id)
    assert len(bs) == 8 and len({x.secao_id for x in bs}) == 8
    w = [ss.resolver_snapshot(s, "Permanente").deslocamentos[n][2] for n in (bs[0].no_i, bs[3].no_j, bs[-1].no_j)]
    x = np.linspace(0, 6, 6001)
    h = 0.3 + 0.05 * x
    inercia = 2 * (0.2 * 0.0125 ** 3 / 12 + 0.0025 * ((h - 0.0125) / 2) ** 2) + 0.008 * (h - 0.025) ** 3 / 12
    y = x * (6 - x) * np.minimum(x, 6 - x) / 2 / (E * 1e3 * inercia)
    assert (w[0] + w[2]) / 2 - w[1] == pytest.approx(((y[1:] + y[:-1]) / 2 * np.diff(x)).sum(), rel=5e-3)


def test_peso_proprio_acompanha_a_altura():
    p, e, b = _obra(articulada_inicio=True, articulada_fim=True)
    s = _snap(p, e)
    f = ss.resolver_snapshot(s, "PP").esforcos
    pesos = [f[x.id][2] + f[x.id][8] for x in _da(s, b.id)]
    alturas = [0.3 + 0.3 * (k + 0.5) / 8 for k in range(8)]
    esperado = [77.0 * 0.75 * (0.005 + (h - 0.025) * 0.008) for h in alturas]
    assert pesos == pytest.approx(esperado, rel=1e-3)


def test_a_excentricidade_varia_com_a_mesa_reta():
    """Mesa de cima na linha: o eixo do perfil desce 0,15 m no início e 0,30 m no fim."""
    p, e, b = _obra(pos_altura="Abaixo")
    s = _snap(p, e)
    z, desvio = {n.id: n.z for n in s.nos}, {o.id: o.vetor[2] for o in s.offsets}
    bs = _da(s, b.id)
    altura = [z[bs[0].no_i] + desvio[bs[0].offset_i]] + [z[x.no_j] + desvio[x.offset_j] for x in bs]
    assert altura == pytest.approx([2.0 - 0.15 - 0.15 * k / 8 for k in range(9)], abs=1e-6)


# --- a verificação no edifício ----------------------------------------------------------------------------------------------
def test_travessa_do_edificio_a_mao():
    """Biapoiada de 6 m, sem travamento, 4 de permanente e 10 de variável: em cada estação, M contra Mrd(600)·menor(W, Z)/W, Z(600)."""
    p, e, b = _obra(articulada_inicio=True, articulada_fim=True, carga_permanente=4.0, carga_variavel=10.0)
    q, = _de(_verificar(p, e), b)
    assert q.verificado, q.motivo
    v = _v(q, "Flexão no plano da alma (Mx)")
    material = aco("ASTM A572 Gr. 50") if "A572" in str(getattr(q, "aco", "A572")) else aco(q.aco)
    x = np.linspace(0, 6, 601)
    pp = 77.0 * (0.005 + 0.425 * 0.008)                                      # a média basta aqui: 3 % da carga
    m = (1.25 * pp + 1.25 * 4 + 1.5 * 10) * x * (6 - x) / 2
    rd = av.flexao_x(IV, material, 0.0, 1.0, 6.0).rd * np.array([av.reducao_x(IV, 0.0, 1.0, t / 6) for t in x])
    assert v.solicitante / v.resistente == pytest.approx((m / rd).max(), rel=0.05)
    assert _v(q, "Cortante na alma").solicitante < 0.55 * 6 * (1.25 * (4 + pp) + 15)


# --- a fabricação e o que sai do programa ------------------------------------------------------------------------------------
def _marcas(e):
    from estructo.aco import fabricacao as fb
    return fb.fabricacao(e)


def test_fabricacao_peso_e_marca_unica_lida_de_qualquer_ponta():
    """A mesma peça lançada do fim para o começo, com as alturas trocadas, é a mesma marca; a de altura diferente não."""
    _p, e, b = _obra()
    _barra(e, (6.0, 5.0, 2.0), (0.0, 5.0, 2.0), perfil=pf.invertido(IV))
    _barra(e, (0.0, 2.5, 3.0), (6.0, 2.5, 3.0), perfil="IV 300/500 × 200 × 8 × 12,5")
    f = _marcas(e)
    m = next(m for m in f.barras if b.id in m.elementos)
    assert m.quantidade == 2 and len(f.barras) == 2
    assert m.peca.peso == pytest.approx(6.0 * pf.perfil(IV).massa, rel=1e-6)
    assert m.peca.pintura == pytest.approx(6.0 * (4 * 0.2 + 2 * 0.45 - 2 * 0.008), rel=1e-6)


def test_a_prancha_desenha_as_duas_alturas():
    from estructo.aplicacoes import metalica_folha as mf
    _p, e, b = _obra(pos_altura="Abaixo")
    m, = _marcas(e).barras
    pontos = np.array([p for a, z, *_x in mf._arestas(m.peca) for p in (a, z)])                    # noqa: SLF001
    for s, h in ((0.0, 300.0), (6000.0, 600.0)):
        assert np.ptp(pontos[np.abs(pontos[:, 0] - s) < 1e-6][:, 2]) == pytest.approx(h)
    topo = pontos[pontos[:, 2] > pontos[:, 2].max() - 1e-6]
    assert np.ptp(topo[:, 0]) == pytest.approx(6000.0)                       # a mesa de fora sai reta


def test_a_prancha_cota_a_altura_de_cada_ponta():
    from estructo.aplicacoes import metalica_desenho as md
    p, e, _b = _obra()
    d = next(d for d in md.documentos(e, p.criterios)[0] if d.nome == "BR.1")
    textos = repr(d.objetos)
    assert all(f"'{h}'" in textos for h in (300, 600, 6000))


def test_ifc_leva_a_secao_do_inicio_e_a_do_fim(tmp_path):
    import ifcopenshell

    from estructo.bim.exportar_ifc import exportar_edificio
    p, e, b = _obra()
    exportar_edificio(e, tmp_path / "a.ifc", p)
    f = ifcopenshell.open(str(tmp_path / "a.ifc"))
    u, = f.by_type("IfcMaterialProfileSetUsageTapering")
    assert [x.MaterialProfiles[0].Profile.OverallDepth for x in (u.ForProfileSet, u.ForProfileEndSet)] == [0.3, 0.6]
    rel, = (r for r in f.by_type("IfcRelAssociatesMaterial") if r.RelatingMaterial == u)
    assert [x.Tag for x in rel.RelatedObjects] == [b.id]


def test_tekla_e_cnc_dizem_por_que_ficou_de_fora():
    from estructo.aco import cnc_pecas as cp
    from estructo.tekla.enviar import edificio_para_tekla
    _p, e, b = _obra()
    aviso, = (a for a in edificio_para_tekla(e)["avisos"] if "altura variável" in a)
    assert b.nome in aviso
    with pytest.raises(cp.SemNC, match="altura variável"):
        cp.do_perfil("B1", IV, "ASTM A36", [])


# --- onde não cabe -------------------------------------------------------------------------------------------------------------
def test_so_se_lanca_como_barra():
    from estructo.aplicacoes import vista_de_trabalho as vt
    from estructo.modelo import barras_de_aco as bda
    from estructo.modelo import comandos as cm
    p, e = _galpao()
    a, z = (0.0, 0.0, 4.0), (0.0, 5.0, 4.0)
    assert vt.tipo_do_traco(e, a, z, perfil=IV) == "Barra"
    cm.Historico(p).executar(vt.lancar(e, a, z, IV))
    assert e.barras_metalicas[-1].perfil == IV
    with pytest.raises(cm.ComandoRecusado, match="só se lança como barra"):
        bda.trocar_perfis(e, [{"id": e.pavimentos[1].vigas[0].id, "perfil": IV}])


def test_a_ligacao_recusa_a_altura_variavel():
    """Desde a AS.4j a chapa de topo aceita e, desde a MET.36d, os enrijecedores avulsos; a chapa de nó continua a recusar (D-3696)."""
    from estructo.geometria import ligacoes_metalicas as gl
    from estructo.modelo import ligacoes_modelo as lgm
    _p, e = _galpao()
    apoio = _barra(e, (0.0, 0.0, 2.0), (0.0, 5.0, 2.0), perfil="W 610 × 101,0")
    chega = _barra(e, (0.0, 2.5, 2.0), (6.0, 2.5, 2.0), perfil="W 310 × 38,7")
    nova, = gl.candidatas(e, lgm.TOPO, [chega.id, apoio.id], {})
    solto = lgm.LigacaoMetalica(tipo=lgm.ENRIJECEDORES, pecas=[chega.id], parametros=lgm.padroes(lgm.ENRIJECEDORES))
    gl.gerar(e, solto)
    chega.perfil = IV
    assert gl.gerar(e, nova).chapas and gl.gerar(e, solto).chapas
    with pytest.raises(gl.LigacaoInvalida, match="altura variável"):
        gl.gerar(e, lgm.LigacaoMetalica(tipo=lgm.NO, pecas=[apoio.id, chega.id]))


def test_salva_e_abre_com_o_mesmo_nome(tmp_path):
    from estructo.modelo import arquivo_provisorio as persistencia
    p, _e, _b = _obra()
    persistencia.salvar(p, tmp_path / "a.estructo")
    lido = persistencia.abrir(tmp_path / "a.estructo")
    assert lido.edificios[0].barras_metalicas[-1].perfil == IV


# --- as telas -----------------------------------------------------------------------------------------------------------------
def _digitar(campo, texto: str) -> None:
    campo.editor.setText(texto)
    campo.editor.textEdited.emit(texto)


def test_janela_das_medidas(qtbot):
    from estructo_ui.janelas.perfil_variavel import JanelaPerfilVariavel
    j = JanelaPerfilVariavel(IV)
    qtbot.addWidget(j)
    assert j.nome() == IV and "kg/m" in j.resumo.text()
    _digitar(j.campos[1], "750")
    assert j.nome() == "IV 300/750 × 200 × 8 × 12,5"
    j.inverter()
    assert j.nome() == "IV 750/300 × 200 × 8 × 12,5"
    _digitar(j.campos[0], "300")
    assert not j.nome() and "iguais" in j.resumo.text() and not j.barra.botao_aplicar.isEnabled()
    _digitar(j.campos[0], "20")
    assert not j.nome() and "vermelho" in j.resumo.text()
    padrao = JanelaPerfilVariavel("W 310 × 38,7")                            # sem medidas de partida: as do padrão
    qtbot.addWidget(padrao)
    assert padrao.nome().startswith("IV 300/600")


def test_vista_de_trabalho_escolhe_a_serie_e_lanca(qtbot):
    from estructo.modelo import barras_de_aco as bda
    from estructo_ui.vista_trabalho.macros import _CampoPerfil
    from estructo_ui.janela_principal import JanelaPrincipal
    p, _e = _galpao()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(p)
    w = j.abrir_vista_de_trabalho()
    assert not w.acao_medidas.isVisible()
    w.campos["familia"].definir_valor(pf.VARIAVEL)
    w.campos["familia"].escolhaAlterada.emit(pf.VARIAVEL)
    assert w.acao_medidas.isVisible() and w.campos["perfil"].valor() == bda.VARIAVEL_PADRAO
    w.definir_perfil(IV)
    assert (w.campos["perfil"].valor(), w.campos["perfil"].count()) == (IV, 1)
    macro = _CampoPerfil("W 310 × 38,7")                                     # as macros calculam com perfis de tabela
    qtbot.addWidget(macro)
    assert macro.campos["familia"].findData(pf.VARIAVEL) < 0
    w.close()


def test_painel_propriedades_muda_as_medidas():
    from estructo.modelo import comandos as cm
    from estructo_ui.janelas import elementos as je
    p, e, b = _obra()
    o = je.AtributosBarraMetalica(b, e)
    chaves = [q.chave for q in je.descricao_barra_metalica(e, [o]).propriedades]
    assert [c for c in chaves if c.startswith("medida_")] == [f"medida_{k}" for k in range(5)]
    assert [o.get(f"medida_{k}") for k in range(5)] == [300, 600, 200, 8, 12.5]
    h = cm.Historico(p)
    h.executar(o.comando(e, [o], {"medida_1": 800.0, "medida_4": 16.0}))
    assert b.perfil == "IV 300/800 × 200 × 8 × 16"
    with pytest.raises(cm.ComandoRecusado, match="iguais"):
        o.comando(e, [o], {"medida_0": 800.0})
    h.executar(o.comando(e, [o], {"perfil_familia": pf.W_HP}))
    assert pf.perfil(b.perfil).familia == pf.W_HP
    assert not [q for q in je.descricao_barra_metalica(e, [o]).propriedades if q.chave.startswith("medida_")]


def test_mao_francesa_chega_a_mesa_de_baixo_de_cada_secao():
    """Vigas de cobertura de 6 m com a mesa de cima na linha: a mão a 3 m do começo desce a altura dali, 0,45 m, e liga à viga no pórtico."""
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import conjuntos_metalicos as cj
    from tests.test_macros_metalicas_met20d import _por
    p, e = _galpao()
    vigas = [_barra(e, (x, 0.0, 7.0), (x, 6.0, 7.0), perfil=IV, funcao="Viga de cobertura", pos_altura="Abaixo") for x in (0.0, 6.0, 12.0)]
    _por(e, cj.TERCAS, base=[vigas[0].id], u=(0.0, 1.0, 0.0), normal=(1.0, 0.0, 0.0), posicao=cj.ESPACAMENTO, espacamento=3.0)
    _por(e, cj.MAOS, base=[vigas[0].id], u=(0.0, 1.0, 0.0), normal=(1.0, 0.0, 0.0), cada=1)
    baixo = {round(min((b.inicio, b.fim), key=lambda q: q[2])[1], 3): min(b.inicio[2], b.fim[2]) for b in e.barras_metalicas if b.funcao == bm.MAO}
    assert baixo == pytest.approx({0.0: 6.7, 3.0: 6.55, 6.0: 6.4})
    s = _snap(p, e)
    maos = [b for b in s.barras if b.origem[0].elemento_id in {x.id for x in e.barras_metalicas if x.funcao == bm.MAO}]
    das_vigas = {n for v in vigas for b in _da(s, v.id) for n in (b.no_i, b.no_j)}
    assert maos and all({b.no_i, b.no_j} & das_vigas for b in maos)
