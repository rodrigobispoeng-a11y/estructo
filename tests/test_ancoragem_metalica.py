"""MET.10d: chumbador em J, parabolt e químico. Oráculos: caso rodado no CYPE Connect v2026.a (EN 1992-4:2018) e contas à mão."""
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import ancoragem as an
from estructo.aco import base_pilar as bp
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se
from estructo.aco.ligacoes import ClasseParafuso

B500 = ClasseParafuso("B500S nervurado", 500, 550, 40, nervurada=True)
CYPE = an.Ancoragem(an.GANCHO, 20, B500, 500, fissurado=False)
GRUPO = an.Grupo(np.array([(x, y) for x in (-70, 70) for y in (-180, 180)], float), 500, 650)


def passo(c, simbolo):
    return next(q.valor for q in c.passos if q.simbolo == simbolo)


def test_concreto_igual_ao_cype_connect():
    """Quatro ganchos Ø20 em (±70; ±180), bloco de 500 × 650 × 600, fck 25, sem fissura, tração de 169,02 kN com e = (47,2; 0,9) e cortante de 20 kN em x."""
    c = an.cone(CYPE, GRUPO, 25, (47.2, 0.9), 169.02)
    for simbolo, valor in (("hef", 120), ("k1", 12.7), ("N0Rk", 83.47), ("ccr", 180), ("Ac", 325000), ("A0", 129600), ("ψs", 0.94), ("ψre", 1), ("ψec", 0.79)):
        assert passo(c, simbolo) == pytest.approx(valor, rel=0.005), simbolo
    assert c.rd == pytest.approx(103.62, rel=0.001) and c.aproveitamento == pytest.approx(1.6311, rel=0.001)
    assert an.cone(CYPE, GRUPO, 25, (47.2, 0.9), 169.02, CYPE.ccr_sp(600), 127.23).rd == pytest.approx(103.62, rel=0.001)
    assert an.alavanca(CYPE, GRUPO, 25, 20).rd == pytest.approx(262.82, rel=0.001)
    b = an.borda(CYPE, GRUPO, 25, 600, 20, (1.0, 0.0))
    for simbolo, valor in (("c1", 180), ("lf", 240), ("V0Rk,c", 58.30), ("Ac", 175500), ("A0", 145800), ("ψs", 0.86), ("ψh", 1), ("ψα", 1)):
        assert passo(b, simbolo) == pytest.approx(valor, rel=0.005), simbolo
    assert b.rd == pytest.approx(40.24, rel=0.002)


def test_aco_e_aderencia_do_gancho_como_no_cype_connect():
    """O CYPE usa a área cheia da barra nervurada (282,74 mm²) e aqui vai a da rosca: compara-se por área. fbd do CYPE: 2,70 MPa em 500 mm."""
    k = 282.74 / CYPE.area
    assert CYPE.gama_ms == pytest.approx((1.40, 1.5))
    assert CYPE.nrk_s * k == pytest.approx(155.51, rel=0.001) and CYPE.nrd_s * k == pytest.approx(111.08, rel=0.001)
    assert CYPE.vrk_s * k == pytest.approx(77.75, rel=0.001)
    c = an.arrancamento(CYPE, 25)
    assert passo(c, "fbd") == pytest.approx(2.70, rel=0.005)
    assert c.rd * 500 / CYPE.reto == pytest.approx(84.82, rel=0.005)
    assert CYPE.pino == 160 and CYPE.reto == 400                                                 # 8·φ na dobra do CA-50 de 20 mm: 500 − 20 − 80


def test_barra_lisa_a_mao():
    """A36 de 19,05 com fck 25: fctk,inf = 0,7·0,3·25^(2/3) = 1,7955; fbd = 1,7955/1,5 = 1,197 MPa. γMs = 1,2·400/250 = 1,92; no corte 400/250 = 1,6."""
    a = an.Ancoragem(an.GANCHO, 19.05, an.A36, 480)
    assert an.aderencia(a, 25) == pytest.approx(1.197, rel=0.001) and a.gama_ms == pytest.approx((1.92, 1.6))
    assert an.aderencia(a, 60) == pytest.approx(0.7 * 4.3547 / 1.5, rel=0.001)                   # C60: fct,m = 2,12·ln 7,8 = 4,3547 (NBR 6118:2023)
    reto = 480 - 19.05 - 2 * 19.05                                                               # pino de 4·φ abaixo de 20 mm
    assert an.arrancamento(a, 25).rd == pytest.approx(math.pi * 19.05 * reto * 1.197 / 1000, rel=0.001)


def test_cone_isolado_do_pos_instalado_a_mao():
    """hef 100 em C20/25 fissurado: 7,7·√20·100^1,5 = 34,4 kN, longe das bordas; γ = 1,5·1,2 = 1,8. Sem fissura, 11·√20·1000 = 49,2 kN."""
    a = an.Ancoragem(an.PARABOLT, 20.0, an.ACOS[an.PARABOLT][0], 100, nrk_p=32, gama_inst=1.2)
    g = an.Grupo(np.zeros((1, 2)), 2000, 2000)
    assert an.cone(a, g, 20).rd == pytest.approx(34.4 / 1.8, rel=0.002)
    assert an.cone(replace(a, fissurado=False), g, 20).rd == pytest.approx(49.2 / 1.8, rel=0.002)
    assert an.arrancamento(a, 20).rd == pytest.approx(32 / 1.8) and a.nrd_s == pytest.approx(116.6 / 1.5)
    assert an.alavanca(a, g, 20, 1).rd == pytest.approx(2 * 34.4 / 1.5, rel=0.002)              # γinst não entra no cortante


def test_haste_b7_e_aderencia_da_resina_a_mao():
    """Haste de 1" A193 B7: As = 0,75·506,7 = 380,0 mm², NRk,s = 326,8 kN, γMs = 1,2·860/720 = 1,433; no corte 0,5·As·fuk e 1,5.
    Isolada: N0 = π·25,4·300·8 = 191,5 kN; scr,Np = 7,3·25,4·√12 = 642,3 mm."""
    a = an.Ancoragem(an.QUIMICO, 25.4, an.B7, 300, tau=(12, 8), gama_inst=1.2)
    assert (a.aco.fyb, a.aco.fub) == (720, 860) and a is not None
    assert a.nrk_s == pytest.approx(326.8, rel=0.001) and a.gama_ms == pytest.approx((1.4333, 1.5), rel=0.001) and a.vrk_s == pytest.approx(163.4, rel=0.001)
    c = an.aderencia_e_cone(a, an.Grupo(np.zeros((1, 2)), 3000, 3000), 25)
    assert c.rd == pytest.approx(191.5 / 1.8, rel=0.001) and passo(c, "scr,Np") == pytest.approx(642.3, rel=0.001)
    # dois a 200 mm: Ap/A0 = 1 + 200/642,3 = 1,3114; τRk,c = 7,7/(π·25,4)·√(300·25) = 8,357; ψ0 = 1,4142 − 0,4142·(8/8,357)^1,5 = 1,0263;
    # ψg = 1,0263 − √(200/642,3)·0,0263 = 1,0116
    c = an.aderencia_e_cone(a, an.Grupo(np.array([(-100.0, 0), (100, 0)]), 3000, 3000), 25)
    assert c.rd == pytest.approx(191.5 * 1.3114 * 1.0116 / 1.8, rel=0.001)
    assert [a.ccr_sp(h) for h in (700, 450, 350)] == pytest.approx([300, 4.6 * 300 - 1.8 * 450, 2.26 * 300])


def test_corte_com_braco_a_mao():
    """Haste B7 de 1" com 40 mm de argamassa e placa de 25: braço 12,7 + 40 + 12,5 = 65,2 mm. ds = √(4·380/π) = 21,997 mm; M0 = 1,2·π·ds³/32·860 =
    1,0784 kN·m; com a tração na metade da resistência, V = 0,5·1078,4/65,2 = 8,27 kN; γ = 1,5."""
    a = an.Ancoragem(an.QUIMICO, 25.4, an.B7, 300)
    assert an.aco_corte(a, 1, a.nrd_s / 2, 40, 25).rd == pytest.approx(8.27 / 1.5, rel=0.002)
    assert an.aco_corte(a, 1, a.nrd_s / 2, 10, 25).rd == pytest.approx(0.8 * 163.4 / 1.5, rel=0.001)            # argamassa até d/2: sem braço
    j = an.Ancoragem(an.GANCHO, 25.4, an.A36, 600)
    assert passo(an.aco_corte(j, 1, 0, 40, 25), "Braço") == pytest.approx(12.7 + 40 + 25 + j.arruela[1] / 2)    # até a arruela soldada


def test_gancho_vai_sempre_fletido_ate_a_arruela_a_mao():
    """J de 1" A36 com 10 mm de argamassa e placa de 25: M0 = 1,2·π·21,997³/32·400 = 501,6 kN·mm; V = 501,6/(12,7 + 10 + 25 + ta/2)/1,6."""
    j = an.Ancoragem(an.GANCHO, 25.4, an.A36, 600)
    assert an.aco_corte(j, 1, 0, 10, 25).rd == pytest.approx(501.6 / (47.7 + j.arruela[1] / 2) / 1.6, rel=0.002)


def test_borda_de_que_o_cortante_se_afasta_conta_a_parcela_paralela():
    """Filas em −60 e +190 no bloco de 440 × 2000 × 600: a borda +x está a 30 mm; com V = 10·(−0,6; 0,8), ela leva 8 kN paralelos, com ψα = 2."""
    a = an.Ancoragem(an.QUIMICO, 19.05, an.B7, 230)
    g = an.Grupo(np.array([(x, y) for x in (-60, 190) for y in (-100, 100)], float), 440, 2000)
    c = an.borda(a, g, 25, 600, 10, (-0.6, 0.8))
    assert (c.sd, passo(c, "c1"), passo(c, "ψα")) == pytest.approx((8, 30, 2))


@pytest.mark.parametrize("vz, c1", ((20, 110), (-20, 230)))
def test_cortante_empurra_a_borda_do_lado_para_onde_a_base_anda(vz, c1):
    p = _base(an.QUIMICO, placa_x=460.0, bloco_x=600.0, elemento=60.0, casos={"ELU": (-50.0, 0.0, vz, 0.0, 0.0, 0.0)})
    p.furos.posicoes = [(x, y) for x in (-70, 190) for y in (-180, 180)]
    r = lm.calcular(lt.montar(p))
    assert sum(v[0] for v in r.casos[0].base.cortes.values()) == pytest.approx(vz, abs=0.1)
    assert passo(next(v.conferencia for v in r.verificacoes if v.conferencia.titulo.startswith("Ruptura da borda")), "c1") == pytest.approx(c1)


def test_cortante_inclinado_e_so_torcao_procuram_a_borda_mais_fraca():
    a = replace(CYPE, fissurado=True)
    reto = an.borda(a, GRUPO, 25, 600, 20, (1.0, 0.0))
    assert reto.rd == pytest.approx(40.24 * 1.7 / 2.4, rel=0.002)
    y = an.borda(a, GRUPO, 25, 600, 20, (0.0, 1.0))
    assert passo(y, "c1") == 145
    assert an.borda(a, GRUPO, 25, 600, 20, None).rd == pytest.approx(min(reto.rd, y.rd), rel=1e-9)
    assert an.borda(a, GRUPO, 25, 600, 20, (1.0, 0.0), 50).rd == pytest.approx(reto.rd / (1 + 100 / 540), rel=1e-6)


# ------------------------------------------------------------------------------------------------ na base, pela análise
S275 = lm.Aco("S275", 275.0, 410.0)


def _base(tipo, **mudar):
    p = lt.sugerir(lt.BASE, None, lt.Barra("Pilar", se.secao_i(0.240, 0.120, 0.0062, 0.0098, 0.015), S275))
    lt.ancorar(p, tipo)
    p.placa_x, p.placa_y, p.t_chapa, p.aco_chapa, p.cortante, p.fck = 300.0, 450.0, 20.0, S275, bp.ARRUELAS, 25.0
    p.bloco_x, p.bloco_y, p.bloco_h, p.argamassa = 500.0, 650.0, 600.0, 10.0
    p.furos.posicoes = [(x, y) for x in (-70, 70) for y in (-180, 180)]
    p.casos = {"ELU": (40.0, 0.0, -20.0, 0.0, 15.0, 0.0)}
    for k, v in mudar.items():
        setattr(p, k, v)
    return p


@pytest.fixture(scope="module")
def gancho():
    p = _base(an.GANCHO, embutimento=500.0)
    p.ancoragem = replace(p.ancoragem, aco=an.ACOS[an.GANCHO][2], fissurado=False)
    return lm.calcular(lt.montar(p))


def test_base_do_cype_connect_pela_analise(gancho):
    """Trações do CYPE Connect: 71,7 e 69,8 kN nos dois da frente, 13,2 e 14,3 atrás. Com 8 diâmetros de haste
    alongados e o concreto rígido como o T da EN 1993-1-8, a análise fica a 4 % na frente e a 3 % na soma (D-3058)."""
    b = gancho.casos[0].base
    t = np.array([v[0] for v in b.chumbadores.values()])
    assert gancho.casos[0].fator == 1 and t.sum() - b.compressao == pytest.approx(40, abs=0.1)
    assert t[2:] == pytest.approx([70.7, 70.7], rel=0.04) and t[:2] == pytest.approx([13.75, 13.75], abs=1.0)
    assert t.sum() == pytest.approx(169.02, rel=0.03)
    v = np.array(list(b.cortes.values()))
    assert v.sum(axis=0)[0] == pytest.approx(-20, abs=0.05) and v.sum(axis=0)[1] == pytest.approx(0, abs=0.05)


@pytest.mark.parametrize("d, traciona", ((25.4, 98.0), (31.8, 104.0)))
def test_segunda_base_do_cype_connect(d, traciona):
    """HE 200 B em placa de 400 × 400 × 25, quatro ganchos a ±150 mm, N = -100 kN e M = 60 kN·m. No CYPE Connect, 97,94 e 98,09 kN com Ø25 e
    104,0 com Ø32, os mesmos com 300 e com 500 mm de embutimento; as de trás ficam em zero. A análise dá 4 a 5 % menos (D-3058)."""
    def tracoes(hef):
        p = lt.Parametros(tipo=lt.BASE, pilar=lt.Barra("P1", se.secao_i(0.200, 0.200, 0.009, 0.015, 0.018), S275), aco_chapa=S275, t_chapa=25,
                          placa_x=400, placa_y=400, embutimento=hef, bloco_x=800, bloco_y=800, bloco_h=600, fck=25, argamassa=0.001,
                          solda_mesa=5 / 2 ** 0.5, solda_alma=5 / 2 ** 0.5, fw=427.62, casos={"ELU": (-100, 0, 0, 0, 60, 0)},
                          ancoragem=an.Ancoragem(an.GANCHO, d, an.ACOS[an.GANCHO][2], hef, fissurado=False),
                          furos=lt.Furacao(d, "8.8", 2, [(x, y) for x in (-150, 150) for y in (-150, 150)]))
        return [v[0] for v in lm.calcular(lt.montar(p)).casos[0].base.chumbadores.values()]
    longo = tracoes(500.0)
    assert longo[:2] == pytest.approx([0, 0], abs=0.1) and longo[2:] == pytest.approx([traciona] * 2, rel=0.05)
    assert tracoes(300.0) == pytest.approx(longo)


def test_base_confere_aco_concreto_e_interacoes(gancho):
    c = {(v.elemento, v.conferencia.titulo): v.conferencia for v in gancho.verificacoes}
    x, t = c["Ancoragem", "Cone de concreto"], sum(v[0] for v in gancho.casos[0].base.chumbadores.values())
    assert x.sd == pytest.approx(t) and not x.ok
    bn = max(c["Ancoragem", n].aproveitamento for n in ("Cone de concreto", "Fendilhamento"))
    bv = c["Ancoragem", "Ruptura da borda do concreto"].aproveitamento
    assert c["Ancoragem", "Ruptura da borda do concreto"].sd == pytest.approx(20, abs=0.1)
    assert c["Ancoragem", "Tração com cortante no concreto"].sd == pytest.approx(bn ** 1.5 + bv ** 1.5)
    assert ("B3", "Tração com cortante no aço") not in c and passo(c["B3", "Cortante no chumbador"], "Braço") > 0           # a tração já reduz o momento
    assert not any("NBR 8800" in v.item or v.item.startswith("6.7.2.5") for (e, _), v in c.items() if e.startswith("B"))


@pytest.mark.parametrize("tipo", (an.PARABOLT, an.QUIMICO))
def test_pos_instalados_vao_da_sugestao_ao_resultado(tipo):
    p = _base(tipo, elemento=60.0, argamassa=8.0)                                                # até meio diâmetro: sem braço
    r = lm.calcular(lt.montar(p))
    titulos = {v.conferencia.titulo for v in r.verificacoes}
    assert {"Cone de concreto", "Fendilhamento", "Ruptura da borda do concreto", "Altura do bloco"} <= titulos
    c = {(v.elemento, v.conferencia.titulo): v.conferencia for v in r.verificacoes}
    f = c["B3", "Tração com cortante no aço"]
    assert f.sd == pytest.approx(c["B3", "Tração no chumbador"].aproveitamento ** 2 + c["B3", "Cortante no chumbador"].aproveitamento ** 2)
    assert ("Aderência da resina com o cone" in titulos) == (tipo == an.QUIMICO) and ("Arrancamento" in titulos) == (tipo == an.PARABOLT)
    p.ancoragem, p.cortante = replace(p.ancoragem, fendilhamento=False), bp.ATRITO
    b = lt.montar(p).base
    e = replace(r.casos[0].base, cortes={})
    assert {t for _, el, t in ((g, el, v.titulo) for g, el, v in an.verificar(b, e)) if el == an.ELEMENTO} == {
        "Cone de concreto", *(("Aderência da resina com o cone",) if tipo == an.QUIMICO else ())}


def test_disposicoes_e_recusas():
    b = lt.montar(_base(an.PARABOLT)).base                                                       # M16: smin 65, cmin 70, hmin 170
    assert all(c.ok for _, c in an.disposicoes(b))
    b.altura = 160
    assert [n for n, c in an.disposicoes(b) if not c.ok] == ["Bloco"]
    for pos in ([(0, 0)], [(x, y) for x in (-70, 70) for y in (-180, -60, 60, 180)]):
        with pytest.raises(lm.LigacaoInvalida, match="três filas"):
            lt.montar(_base(an.GANCHO, embutimento=500.0, furos=lt.Furacao(19.05, "", posicoes=pos)))
    with pytest.raises(lm.LigacaoInvalida, match="trecho reto"):
        lt.montar(_base(an.GANCHO, embutimento=50.0))
    p = _base(an.PARABOLT)
    p.ancoragem = replace(p.ancoragem, nrk_p=0)
    with pytest.raises(lm.LigacaoInvalida, match="catálogo"):
        lt.montar(p)
    p = _base(an.QUIMICO)
    p.ancoragem = replace(p.ancoragem, tau=(5, 8))
    with pytest.raises(lm.LigacaoInvalida, match="fissurado"):
        lt.montar(p)
    assert p.ancoragem.aco is an.B7                                                              # o padrão pedido pelo Eng. Rodrigo
