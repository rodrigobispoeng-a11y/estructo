"""AS.4a: dupla cantoneira e caixão de dois dobrados lançados no edifício: geometria, pórtico e verificação.

Oráculos: Steiner e estática à mão (NBR 8800:2024, 5.2.8, 5.3.6 e Anexo D; NBR 14762:2010, 9.7.5 e 9.8.6) e a calculadora de perfil, que
chega às mesmas forças por outro caminho (viga de um vão, sem pórtico)."""
import math

import numpy as np
import pytest

from estructo.aco import barra_carregada as bc
from estructo.aco import barras as ba
from estructo.aco import monossimetricas as mono
from estructo.aco import secoes as sc
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import aco
from estructo.geometria import poligonos as pg
from estructo.modelo import barras_de_aco as bda
from estructo.modelo import perfis_metalicos as pf
from tests.test_barras_no_portico_met20c2 import _barra
from tests.test_verificacao_metalica_met21 import _de, _peca, _v, _verificar
from tests.test_vistas_de_trabalho_met20c import _galpao

A36, DUPLA = aco("ASTM A36"), '2L 2.1/2" × 1/4" (8 mm)'
DUPLO_U = '2U 6" × 12,20 (8 mm)'
CAIXA_U, CAIXA_UE = "2U 100 × 50 × 3,00", "2Ue 200 × 75 × 20 × 2,00"
COMPOSTOS = [p for p in pf.catalogo().values() if p.forma.startswith("2")]
ROTULADA = {"articulada_inicio": True, "articulada_fim": True}


def _area(p) -> float:
    return sum(pg.area_assinada(c.contorno) - (pg.area_assinada(c.vazio) if c.vazio else 0.0) for c in pf.contornos(p))


# --- a geometria --------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("p", COMPOSTOS[::7], ids=lambda p: p.nome)
def test_o_desenho_e_a_soma_dos_dois_perfis(p):
    um = pf.componente(p)
    assert _area(p) == pytest.approx(2 * _area(um), rel=1e-9) and p.massa == pytest.approx(2 * um.massa)
    pontos = np.array([q for c in pf.contornos(p) for q in c.contorno])
    assert np.ptp(pontos, axis=0) * 1000 == pytest.approx([p.b, p.h]) and pontos.min(0) == pytest.approx(-pontos.max(0))
    assert p.b == pytest.approx(2 * um.b + p.folga)
    from shapely.geometry import Polygon
    assert all(Polygon(c.contorno, [c.vazio] if c.vazio else []).is_valid for c in pf.contornos(p))


def test_dupla_cantoneira_sao_dois_corpos_com_as_mesas_em_cima():
    p = pf.perfil(DUPLA)
    a, b = pf.contornos(p)
    assert max(x for x, _y in a.contorno) == pytest.approx(-0.004) and min(x for x, _y in b.contorno) == pytest.approx(0.004)
    for c in (a, b):                                                              # a aba encostada na folga vai até embaixo; a de fora, em cima
        fora = max(c.contorno, key=lambda q: abs(q[0]))
        assert fora[1] > p.h / 2000 - 1.01 * p.tf / 1000 and len(c.geratrizes) == 3
    assert pf.vazio(p) == [] and len(pf.contorno(p)) == 8


def test_caixao_e_um_contorno_com_vazio():
    for nome in (CAIXA_U, CAIXA_UE):
        p = pf.perfil(nome)
        corpo, = pf.contornos(p)
        assert corpo.vazio and list(corpo.contorno) == pf.contorno(p)
        na_junta = sorted(y * 1000 for x, y in corpo.contorno if abs(x) < 1e-12)
        # nos U as mesas se encontram na face de cima; nos Ue a dobra de raio 2t deixa a reentrância da solda
        assert na_junta == pytest.approx([-p.h / 2, p.h / 2] if p.forma == "2U" else [-p.h / 2 + 2 * p.tw, p.h / 2 - 2 * p.tw])


def test_o_catalogo_da_calculadora_nao_muda():
    c = bc.catalogo()
    assert c[CAIXA_U] == pf.perfil(CAIXA_U) and c[CAIXA_U].familia == bc.CAIXAO_U
    assert len(bc.perfis_da_familia(bc.CAIXAO_UE)) == len(bc.perfis_da_familia(pf.UE_DOBRADO))
    assert not set(pf.DUPLA_CANTONEIRA.values()) & set(bc.FAMILIAS)


def test_trocar_a_serie_mantem_a_chapa():
    seis = pf.DUPLA_CANTONEIRA[6.3]
    assert bda.familia_de(DUPLA) == pf.DUPLA_CANTONEIRA[8.0] and bda.parecido(DUPLA, seis) == '2L 2.1/2" × 1/4" (6,3 mm)'


# --- a seção ------------------------------------------------------------------------------------------------------------
def test_secao_da_dupla_por_steiner():
    """Cantos vivos: Ix = 2·Ix1; Iy = 2·(Iy1 + A1·(xg + 4 mm)²), com A1, xg e I1 de duas chapas 63,5 × 6,35 e 57,15 × 6,35."""
    b, t = 6.35, 0.635
    a1, a2 = b * t, (b - t) * t
    xg = (a1 * t / 2 + a2 * (t + (b - t) / 2)) / (a1 + a2)
    i1 = b * t ** 3 / 12 + a1 * (xg - t / 2) ** 2 + t * (b - t) ** 3 / 12 + a2 * (t + (b - t) / 2 - xg) ** 2
    s = sc.secao(DUPLA)
    assert s.area * 1e4 == pytest.approx(2 * 7.67)
    assert s.ix * 1e8 == pytest.approx(2 * i1, rel=1e-6) and s.iy * 1e8 == pytest.approx(2 * (i1 + (a1 + a2) * (xg + 0.4) ** 2), rel=1e-6)
    assert (s.b, s.folga, s.forma) == (pytest.approx(0.135), pytest.approx(0.008), "2L")


def test_secao_do_caixao_e_a_da_calculadora():
    for nome in (CAIXA_U, CAIXA_UE):
        assert sc.secao(nome) == bc.secao_da_barra(nome)


# --- a verificação no edifício ------------------------------------------------------------------------------------------
def _travessa(perfil, **cargas):
    p, e = _galpao()
    t = _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0), perfil=perfil, **ROTULADA, **cargas)
    q, = _de(_verificar(p, e), t)
    assert q.verificado, q.motivo
    return q


def test_travessa_de_dupla_cantoneira_e_a_da_calculadora():
    """Carga para baixo: as mesas, em cima, comprimidas. Biapoiada de 6 m, sem travamento."""
    q = _travessa(DUPLA, carga_permanente=0.2, carga_variavel=0.3)
    r = bc.calcular(bc.DadosBarra(perfil=bc.catalogo() and '2L 2.1/2" × 1/4"', aco=A36.nome, vao=6.0, travamentos=0, permanente=bc.Carga(q=0.2),
                                  variavel=bc.Carga(q=0.3), afastamento=0.008))
    deles = next(v for v in r.verificacoes if v.nome == bc.MX)
    pp = 77.0 * sc.secao(DUPLA).area
    assert _v(q, ve.MX).solicitante == pytest.approx((1.25 * pp + 1.5 * 0.5) * 36 / 8, rel=2e-3)
    assert _v(q, ve.MX).resistente == pytest.approx(deles.resistente) and _v(q, ve.MX).modo == deles.modo


def test_de_cabeca_para_baixo_a_aba_e_que_comprime():
    """Virada (banzo inferior de tesoura), a mesma carga comprime a ponta das costas: vale D.2.4 com a alma comprimida."""
    q = _travessa(DUPLA, carga_permanente=0.2, carga_variavel=0.3, angulo=math.pi)
    s = sc.secao(DUPLA)
    assert _v(q, ve.MX).resistente == pytest.approx(ba.flexao_x(s, A36, 6.0, comprime_em_cima=False).rd)
    assert ba.flexao_x(s, A36, 6.0, comprime_em_cima=False).rd < ba.flexao_x(s, A36, 6.0, comprime_em_cima=True).rd


def _axial(perfil, L, n, **k):
    esf = np.zeros((1, 3, 6))
    esf[0, :, 0] = -n
    q = _peca(perfil, L, **k)
    return ve._verificar_peca(q, A36 if perfil.startswith("2L") else aco("NBR 6649/6650 CF-26"), ["C1"], np.linspace(0, L, 3), esf)      # noqa: SLF001


def test_compressao_da_dupla_conta_as_chapas_intermediarias():
    """3 m: 5.3.6.1 pede ℓ/rmín ≤ 3/4 de 300/rx; rmín da cantoneira 1,24 cm e rx 1,96 cm: 3 m / (0,75·153·1,24 cm) = 2,1: duas chapas."""
    s = sc.secao(DUPLA)
    pior, avisos = _axial(DUPLA, 3.0, 30.0)
    limite = 0.75 * max(3.0 / s.rx, 3.0 / s.ry) * s.rmin_componente
    n = max(2, math.ceil(3.0 / limite) - 1)
    assert mono.ligacoes_minimas(s, 3.0, 3.0, 3.0, True) == n == 2
    assert pior["Compressão"].resistente == pytest.approx(mono.compressao_composta(s, A36, 3.0, 3.0, 1.0).rd)
    assert avisos == ["Conta com 2 chapas entre as cantoneiras ao longo da barra, soldadas ou com parafusos protendidos."]


def test_tracao_da_dupla_a_mao():
    """Ag·fy/γa1 = 15,34 cm² × 25/1,10; 8 m com rmín = 1,24 cm: 800/1,24/300 = 2,15 → duas chapas (5.2.8.2)."""
    pior, avisos = _axial(DUPLA, 8.0, -30.0, tipo="Tirante")
    assert pior["Tração"].resistente == pytest.approx(15.34 * 25 / 1.10)
    assert avisos[0].startswith("Conta com 2 chapas")


def test_flexao_da_dupla_no_plano_das_mesas_a_mao():
    """D-3502: 2·Wy1·fy/1,10, com Wy1 = Iy1/(b − xg); b/t = 10 fica abaixo de 0,54·√(E/fy) = 15,3 e, com 0,5 m, a lateral não governa."""
    b, t = 6.35, 0.635
    a1, a2 = b * t, (b - t) * t
    xg = (a1 * t / 2 + a2 * (t + (b - t) / 2)) / (a1 + a2)
    i1 = b * t ** 3 / 12 + a1 * (xg - t / 2) ** 2 + t * (b - t) ** 3 / 12 + a2 * (t + (b - t) / 2 - xg) ** 2
    r = mono.flexao_y_2l(sc.secao(DUPLA), A36, 0.5)
    assert r.rd == pytest.approx(2 * i1 / (b - xg) * 25 / 1.10 / 100, rel=1e-6)
    assert r.rd < 0.75 * sc.secao(DUPLA).wy * 250e3 / 1.10                        # as duas soltas, não o conjunto
    # lateral em 6 m: Mcr = π/L·√(E·Ix·G·J), com J = 2·(2b − t)·t³/3
    my, j = 2 * i1 / (b - xg) * 25, 2 * (2 * b - t) * t ** 3 / 3
    mcr = math.pi / 600 * math.sqrt(20000 * 2 * i1 * 7700 * j)
    esperado = min(1.92 - 1.17 * math.sqrt(my / mcr), 1.5) * my / 1.10 / 100
    assert dict(mono.flexao_y_2l(sc.secao(DUPLA), A36, 6.0).modos)[mono.FLT] == pytest.approx(esperado, rel=1e-3)


def test_travessa_de_caixao_e_a_da_calculadora():
    q = _travessa(CAIXA_UE, carga_permanente=0.6, carga_variavel=1.0)
    r = bc.calcular(bc.DadosBarra(perfil=CAIXA_UE, aco=q.aco, vao=6.0, travamentos=0, permanente=bc.Carga(q=0.6), variavel=bc.Carga(q=1.0)))
    for nosso, deles in ((ve.MX, bc.MX), (ve.VY, bc.VY)):
        v = next(v for v in r.verificacoes if v.nome == deles)
        assert _v(q, nosso).solicitante == pytest.approx(v.solicitante, rel=0.02)
    assert _v(q, ve.VY).resistente == pytest.approx(next(v for v in r.verificacoes if v.nome == bc.VY).resistente)
    assert q.avisos == ("Conta com solda intermitente entre os dois perfis, com até 100 cm entre os cordões.",)          # 6 m / 6


def test_compressao_do_caixao_e_a_da_calculadora():
    r = bc.calcular(bc.DadosBarra(perfil=CAIXA_U, aco="NBR 6649/6650 CF-26", vao=3.0, travamentos=0, permanente=bc.Carga(), variavel=bc.Carga(n=40.0)))
    pior, avisos = _axial(CAIXA_U, 3.0, 60.0)
    assert pior["Compressão"].resistente == pytest.approx(next(v for v in r.verificacoes if v.nome == "Compressão").resistente)
    # 9.7.5: metade da esbeltez do conjunto em cada perfil
    s = sc.secao(CAIXA_U)
    limite = min(0.5, 0.5 * 3.0 / min(s.rx, s.ry) * s.rmin_componente)
    assert avisos == [f"Conta com solda intermitente entre os dois perfis, com até {math.floor(100 * limite)} cm entre os cordões."]


# --- lançar -------------------------------------------------------------------------------------------------------------
def test_dupla_cantoneira_so_se_lanca_como_barra():
    from estructo.aplicacoes import vista_de_trabalho as av
    from estructo.modelo import comandos as cm
    p, e = _galpao()
    a, b = (0.0, 0.0, 4.0), (0.0, 5.0, 4.0)
    assert (av.tipo_do_traco(e, a, b), av.tipo_do_traco(e, a, b, perfil=DUPLA), av.tipo_do_traco(e, a, b, perfil=CAIXA_U)) == ("Viga", "Barra", "Viga")
    cm.Historico(p).executar(av.lancar(e, a, b, DUPLA))
    assert e.barras_metalicas[-1].perfil == DUPLA
    with pytest.raises(cm.ComandoRecusado, match="só se lança como barra"):
        bda.trocar_perfis(e, [{"id": e.pavimentos[1].vigas[0].id, "perfil": DUPLA}])
    bda.trocar_perfis(e, [{"id": e.pavimentos[1].vigas[0].id, "perfil": CAIXA_UE}, {"id": e.barras_metalicas[-1].id, "perfil": '2L 3" × 1/4" (8 mm)'}])


def test_o_3d_da_barra_tem_o_volume_dos_dois_perfis():
    from estructo.geometria.solidos import solidos_do_elemento
    _p, e = _galpao()
    for perfil in (DUPLA, DUPLO_U, CAIXA_U, CAIXA_UE):
        b = _barra(e, (0.0, 0.0, 5.0), (6.0, 0.0, 5.0), perfil=perfil)
        s, = solidos_do_elemento(e, b.id)
        assert s.volume == pytest.approx(6.0 * _area(pf.perfil(perfil)), rel=1e-4)


def test_a_ligacao_recusa_a_dupla_cantoneira_e_trata_o_caixao_como_tubo():
    from estructo.geometria import ligacoes_metalicas as gl
    from estructo.modelo import ligacoes_modelo as lgm
    _p, e = _galpao()
    apoio = _barra(e, (0.0, 0.0, 2.0), (0.0, 5.0, 2.0), perfil="W 610 × 101,0")
    chega = _barra(e, (0.0, 2.5, 2.0), (6.0, 2.5, 2.0), perfil=CAIXA_UE)
    nova, = gl.candidatas(e, lgm.TOPO, [chega.id, apoio.id], {})
    feito = gl.gerar(e, nova)
    assert any("perfil fechado" in a for a in feito.avisos) or feito.chapas
    chega.perfil = DUPLA
    with pytest.raises(gl.LigacaoInvalida, match="dupla cantoneira"):
        gl.gerar(e, nova)


# --- o que sai do programa ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("dupla", (DUPLA, DUPLO_U))
def test_ifc_do_par_e_a_composicao_das_duas_secoes(dupla):
    import ifcopenshell

    from estructo.bim.exportar_ifc import _perfil_do_catalogo
    f = ifcopenshell.file(schema="IFC4")
    for nome in (dupla, CAIXA_UE):
        _perfil_do_catalogo(f, nome, (m := {}), {})
    c, = f.by_type("IfcCompositeProfileDef")
    assert c.ProfileName == dupla and [len(x.OuterCurve.Points) - 1 for x in c.Profiles] == [len(x.contorno) for x in pf.contornos(pf.perfil(dupla))]
    assert m and len(f.by_type("IfcArbitraryProfileDefWithVoids")) == 1


def _conjunto(perfil, L=2000.0):
    from estructo.aco import fabricacao as fb
    return fb.Conjunto(fb.BARRA, "b", "B1", perfil, "ASTM A36", 0.0, L)


@pytest.mark.parametrize("dupla", (DUPLA, DUPLO_U))
def test_prancha_da_barra_composta(dupla):
    from estructo.aco import conjuntos_soldados as cs
    from estructo.aco import fabricacao as fb
    from estructo.aplicacoes import metalica_folha as mf
    c = _conjunto(dupla)
    assert c.peso == pytest.approx(2 * pf.componente(pf.perfil(dupla)).massa * 2)
    # as duas pontas têm os dois corpos: nenhuma linha atravessa a folga de 8 mm
    pontas = [(a, b) for a, b, *_x in mf._arestas(c) if a[0] == b[0]]                              # noqa: SLF001
    assert len(pontas) == 2 * sum(len(q.contorno) for q in pf.contornos(pf.perfil(dupla)))
    assert not any(a[1] * b[1] < 0 for a, b in pontas)
    assert len([a for a, b, *_x in mf._arestas(c) if a[0] != b[0]]) >= 8                           # noqa: SLF001
    assert max(abs(f[:, 1]).max() for f in cs.faces_do_perfil(c)) == pytest.approx(pf.perfil(dupla).b / 2)
    # a pintura cobre as duas cantoneiras inteiras: a face da folga também
    assert fb.perimetro(dupla) == pytest.approx(2 * fb.perimetro(pf.componente(pf.perfil(dupla)).nome))


@pytest.mark.parametrize("nome", (DUPLA, DUPLO_U, CAIXA_U, CAIXA_UE))
def test_cnc_corta_os_dois_perfis_soltos(nome):
    from types import SimpleNamespace

    from estructo.aplicacoes import exportar_cnc as ec
    um = pf.componente(pf.perfil(nome))
    saida = ec._perfis_da(SimpleNamespace(marca="B7", peca=_conjunto(nome)))                       # noqa: SLF001
    assert [(m, p, L) for m, p, _a, L, _c, _raio in saida] == [("B7-P1", um.nome, 2000.0)] * 2
    pecas = [ec.cp.do_perfil(m, p, a, *c)[0] for m, p, a, _L, c, _raio in saida]
    assert all(q.comprimento == pytest.approx(2000.0) and q.massa == um.massa for q in pecas)
    assert ec._igual(*pecas)                                                                       # noqa: SLF001  (uma peça só, em dobro)


def test_o_tekla_nao_recebe_o_composto_e_avisa():
    from estructo.tekla.enviar import edificio_para_tekla
    _p, e = _galpao()
    b = _barra(e, (0.0, 0.0, 5.0), (6.0, 0.0, 5.0), perfil=DUPLA)
    e.pilares[0].lances[0].perfil = CAIXA_UE
    dados = edificio_para_tekla(e)
    assert not any(x["id"].startswith(b.id) for x in dados["pecas"])
    aviso, = (a for a in dados["avisos"] if "perfil composto" in a)
    assert b.nome in aviso and e.pilares[0].nome in aviso


def test_na_tesoura_as_mesas_da_dupla_ficam_por_fora():
    """Banzos de dupla cantoneira: mesas em cima no superior e embaixo no inferior, com as costas para dentro, onde ligam as diagonais."""
    from estructo.modelo import barras_metalicas as bm
    from tests.test_macros_metalicas_met20d import _das, _tesoura
    from tests.test_macros_metalicas_met20d import _galpao as galpao
    _p, e = galpao()
    b = _das(e, _tesoura(e, quantidade=1, banzo_superior=DUPLA, banzo_inferior=DUPLA))
    for k, sinal in (("BS1", 1), ("BI1", -1)):
        assert sinal * bm.eixos_locais(b[k].inicio, b[k].fim, b[k].angulo)[2][2] > 0.99, k


@pytest.mark.parametrize("nome", ("TR 200 × 100 × 6,30", CAIXA_UE))
def test_o_corte_do_perfil_fechado_sai_vazado(nome):
    from estructo.aplicacoes.metalica_cena import corpo_do_perfil
    from estructo.geometria import vista_de_solidos as vs
    c, n = corpo_do_perfil(_conjunto(nome)), np.array([1.0, 0.0, 0.0])
    resto, segs = vs._fatia(c, 500 * n, n, True)                                                   # noqa: SLF001
    (contorno, (vazio,)), = vs.secoes_cortadas(segs, n)
    area = [pg.area([tuple(q[1:]) for q in anel]) for anel in (contorno, vazio)]
    assert area[0] - area[1] == pytest.approx(1e6 * _area(pf.perfil(nome)), rel=2e-3)
    tampa = [f for f in resto.faces if np.ptp(f[:, 0]) < 1e-6 and abs(f[0, 0] - 500) < 1e-6]
    assert sum(pg.area([tuple(q[1:]) for q in f]) for f in tampa) == pytest.approx(area[0] - area[1], rel=2e-3)


def test_tubo_pelos_criterios_sai_no_cnc():
    from types import SimpleNamespace

    from estructo.aplicacoes import exportar_cnc as ec
    (m, p, a, _L, c, _raio), = ec._perfis_da(SimpleNamespace(marca="B7", peca=_conjunto("TR 200 × 100 × 6,30")))          # noqa: SLF001
    q, avisos = ec.cp.do_perfil(m, p, a, *c)
    assert (q.codigo, q.comprimento, avisos) == ("M", pytest.approx(2000.0), []) and {k.face for k in q.contornos} == set("vouh")
