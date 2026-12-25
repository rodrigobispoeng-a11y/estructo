"""PRE.11c (24/12/2026, D-2929): a flecha da viga pré-moldada por fases.

Oráculos à mão. Peça 30 × 50 de fck 40 (28 na montagem), capa de 30 × 10 com n = 0,5, vão de 8 m e carga uniforme: a flecha é
5·q·L⁴/(384·E·I) em cada parcela, com I da seção da fase.
"""
import math

import pytest
from test_viga_etapas_pre11a import DO_MODELO, SECAO
from test_viga_peca_armadura_pre16c import _edificio
from test_viga_peca_unica_pre16c import _dados, _uniforme

from estructo import memoria as me
from estructo.aplicacoes import detalhar, memorias
from estructo.modelo import elementos as el
from estructo.vigas import peca_etapas as pe
from estructo.vigas import peca_flecha as pf
from estructo.vigas import peca_unica as pv
from estructo.vigas.central import avisos_de_vigas

L = 8.0
CAPA = pe.Capa(((0.0, 0.3, 0.5, 0.6),), 25.0)


def _ecs(fck):
    return (0.8 + 0.2 * fck / 80) * 5600 * math.sqrt(fck) * 1000          # kN/m²


def _w(q, ei):
    return 5 * q * L ** 4 / 384 / ei


def _diagrama(q, vao=L, ma=0.0, mb=0.0):
    d = _uniforme(q, vao, ma, mb)
    return d.x, d.m, d.v


def _armada(g, perm, total, capa=CAPA, n=0.5, peso=3.75, q=20.0, **outros):
    dados = pf.DadosFlecha(_diagrama(g), ((_diagrama(perm), _diagrama(total)),), n, **outros)
    s = pv.secao_da_peca(SECAO, "")
    return pv.armar(_dados(s, q=q, vao=L, peso=peso, alca=1.6, fck_saque=20.0, fck_levantamento=28.0, dentes=(None, None), capa=capa,
                           montagem=pv.biapoiados([_uniforme(g, L)], 0.0, 0.0, L), flecha=dados))


def _i2(b, d, area, dc, area_c, ae):
    """Estádio II da seção retangular, em cm: b·x²/2 + ae·As′·(x − d′) = ae·As·(d − x)."""
    s, m = ae * (area + area_c), ae * (area * d + area_c * dc)
    x = (-s + math.sqrt(s * s + 2 * b * m)) / b
    return b * x ** 3 / 3 + ae * area * (d - x) ** 2 + ae * area_c * (x - dc) ** 2


# --- contas soltas ------------------------------------------------------------------------------------
def test_deformada_de_carga_uniforme_e_de_momentos_nas_pontas():
    """5·q·L⁴/384; com −M nas duas pontas, menos M·L²/8."""
    assert pf.flecha_ei(_diagrama(10.0)) == pytest.approx(5 * 10 * L ** 4 / 384)
    assert pf.flecha_ei(_diagrama(10.0, L, -30.0, -30.0)) == pytest.approx(5 * 10 * L ** 4 / 384 - 30 * L ** 2 / 8)


def test_deformada_de_carga_no_meio():
    """P·L³/48, com o salto do cortante no meio."""
    d = ([0.0, 4.0, 4.0, 8.0], [0.0, 40.0, 40.0, 0.0], [10.0, 10.0, -10.0, -10.0])
    assert pf.flecha_ei(d) == pytest.approx(20 * L ** 3 / 48)


def test_secao_composta_transformada():
    """30 × 50 e a capa como 15 × 10: A = 1650, y do topo = (150 × 5 + 1500 × 35)/1650 = 32,27 cm e I = 435.170 cm⁴."""
    i, w = pf.bruta(pf.faixas(SECAO, 0.5, CAPA.faixas, 0.5))
    y = (150 * 5 + 1500 * 35) / 1650
    ic = 15 * 10 ** 3 / 12 + 150 * (y - 5) ** 2 + 30 * 50 ** 3 / 12 + 1500 * (35 - y) ** 2
    assert i * 1e8 == pytest.approx(ic) and w * 1e6 == pytest.approx(ic / (60 - y))


def test_misula_em_fatias():
    """Trapézio de 20 em cima e 40 embaixo, altura 30: I = h³·(a² + 4ab + b²)/(36·(a + b))."""
    i, _w_ = pf.bruta(pf.faixas(((0.0, 0.0), (0.4, 0.0), (0.3, 0.3), (0.1, 0.3)), 0.3))
    assert i == pytest.approx(0.3 ** 3 * (0.04 + 4 * 0.08 + 0.16) / (36 * 0.6), rel=2e-3)


def test_estadio_2_com_a_linha_neutra_abaixo_da_capa():
    """Mesa de 60 × 5 e alma de 20: a equação do segundo grau resolvida à mão com As = 30 cm² a 55 cm e αe = 6."""
    s, m = 6 * 30 + 40 * 5, 6 * 30 * 55 + 40 * 5 * 2.5                    # 10·x² + s·x − m = 0
    x = (-s + math.sqrt(s * s + 40 * m)) / 20
    assert x > 5.0
    i2 = 20 * x ** 3 / 3 + 40 * 5 ** 3 / 12 + 200 * (x - 2.5) ** 2 + 180 * (55 - x) ** 2
    assert pf.estadio2([(0.0, 0.05, 0.6), (0.05, 0.6, 0.2)], [(0.55, 30e-4)], 6.0) * 1e8 == pytest.approx(i2)


@pytest.mark.parametrize("vao,den", [(8.0, 250), (15.0, 250), (15.1, 300), (20.0, 300), (20.1, 350)])
def test_limite_final_pelo_vao(vao, den):
    assert pf.limite_final(vao) == den


# --- a peça -------------------------------------------------------------------------------------------
def test_sem_fissura_cada_parcela_na_secao_da_fase():
    """Montagem 5 kN/m: 40 kN·m, abaixo de Mr = 1,5 × 2,766 × 12,5 = 51,9 kN·m. Depois, 1 de permanente e 1 de variável: 16 kN·m, que com os
    40 × Wc/Wp somam 78,8, abaixo de 1,5 × 3,509 × 15,69 = 82,6 kN·m na seção com a capa."""
    r = _armada(5.0, 1.0, 2.0).flecha
    ip, ic = 0.3 * 0.5 ** 3 / 12, pf.bruta(pf.faixas(SECAO, 0.5, CAPA.faixas, 0.5))[0]
    na_montagem, perm, var = _w(5.0, _ecs(28) * ip), _w(1.0, _ecs(40) * ic), _w(1.0, _ecs(40) * ic)
    assert (r.montagem, r.permanentes, r.variaveis) == pytest.approx((na_montagem, perm, var))
    sozinha, solidarizada, final = r.fases
    assert sozinha.flecha == pytest.approx(_w(3.75, _ecs(28) * ip)) and sozinha.limite == pytest.approx(L / 500)
    assert solidarizada.flecha == pytest.approx(na_montagem + perm) and solidarizada.limite == pytest.approx(L / 350)
    assert final.flecha == pytest.approx(2.5 * na_montagem + 2.3 * perm + var) and final.limite == pytest.approx(L / 250)
    assert r.ok and r.contraflecha == 0.0 and pf.avisos(r) == []


def test_fissurada_na_montagem():
    """Montagem 12 kN/m: 96 kN·m contra Mr = 51,9. (EI)eq com (51,9/96)³ entre a bruta e o estádio II da peça."""
    a = _armada(12.0, 2.0, 4.0)
    ae = 210e6 / _ecs(28)
    i2 = _i2(30, 50 - a.baixo.prof_cg, a.baixo.area, a.cima.prof_cg, a.cima.area, ae) * 1e-8
    r3 = (1.5 * 0.3 * 28 ** (2 / 3) * 1000 * 0.0125 / 96) ** 3
    assert a.flecha.montagem == pytest.approx(_w(12.0, _ecs(28) * (r3 * 0.003125 + (1 - r3) * i2)), rel=1e-6)


def test_a_tracao_da_montagem_conta_na_fissura_da_composta():
    """O que vem depois dá só 32 kN·m, menos que os 82,6 de Mr; com a tração que ficou da montagem, a seção com a capa trabalha fissurada."""
    a = _armada(12.0, 2.0, 4.0)
    fs = pf.faixas(SECAO, 0.5, CAPA.faixas, 0.5)
    ic, w = pf.bruta(fs)
    ma, mr = 96 * w / 0.0125 + 32, 1.5 * 0.3 * 40 ** (2 / 3) * 1000 * w
    i2 = pf.estadio2(fs, [(0.6 - a.baixo.prof_cg / 100, a.baixo.area / 1e4), (0.1 + a.cima.prof_cg / 100, a.cima.area / 1e4)], 210e6 / _ecs(40))
    r3 = (mr / ma) ** 3
    assert a.flecha.ei_final == pytest.approx(_ecs(40) * (r3 * ic + (1 - r3) * i2), rel=1e-6) and a.flecha.ei_final < 0.8 * _ecs(40) * ic


def test_capa_que_nao_resiste():
    """Viga não solidarizada: tudo na peça, e sem a fase solidarizada."""
    r = _armada(5.0, 0.5, 1.0, n=None).flecha
    assert r.permanentes == pytest.approx(_w(0.5, _ecs(40) * 0.003125), rel=1e-6)
    assert [f.nome for f in r.fases] == [pf.SOZINHA, pf.FINAL]


def test_contraflecha_pedida():
    """O excesso sobre o limite, arredondado para cima de 0,5 em 0,5 cm; acima de L/300 = 2,67 cm, o aviso pede mais altura."""
    def r(final):
        return pf.FlechaDaPeca(L, (pf.Fase(pf.FINAL, final, 250, 0.032),), 0, 0, 0, (0, 0, 0), 1.0, 1.0)
    assert r(0.0441).contraflecha == pytest.approx(0.015) and "contraflecha de 1,50 cm" in pf.avisos(r(0.0441))[0]
    assert r(0.0581).contraflecha == pytest.approx(0.0261) and "contraflecha de 2,61 cm" in pf.avisos(r(0.0581))[0]
    assert "nem a maior contraflecha" in pf.avisos(r(0.07))[0]


def test_a_pior_das_quase_permanentes():
    s = pv.secao_da_peca(SECAO, "")
    par = tuple((_diagrama(1.0), _diagrama(q)) for q in (2.0, 6.0, 3.0))
    d = _dados(s, q=20.0, vao=L, alca=1.6, fck_saque=20.0, fck_levantamento=28.0, dentes=(None, None), capa=CAPA,
               montagem=pv.biapoiados([_uniforme(5.0, L)], 0.0, 0.0, L), flecha=pf.DadosFlecha(_diagrama(5.0), par, 0.5))
    assert pv.armar(d).flecha.fases[-1].flecha == pytest.approx(_armada(5.0, 1.0, 6.0).flecha.fases[-1].flecha)


# --- no edifício ----------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def do_modelo():
    p, e = _edificio((0.0, 8.0), 0.30, 0.50, **DO_MODELO)
    grelhas = {}
    docs, avisos = detalhar.gerar(p, e, ("vigas",), grelhas=grelhas)
    return e, grelhas, docs, avisos


def test_flecha_do_modelo(do_modelo):
    """0,30 × 0,50 × 7,56 menos os dois rebaixos de 0,25 × 0,15 × 0,30 = 1,1115 m³: 3,676 kN/m no vão de 8 m, com fck 28 e o fator
    10/9,80665 do módulo (D-2603)."""
    _e, _g, (doc,), _a = do_modelo
    fases = doc.aplicacao["flechas"]
    assert [f["den"] for f in fases] == [500, 350, 250]
    assert fases[0]["cm"] == pytest.approx(100 * _w(1.1115 * 25 / 7.56, _ecs(28) * 0.003125) * 10 / 9.80665, abs=1e-3)
    assert fases[0]["cm"] < fases[1]["cm"] < fases[2]["cm"]


def test_memoria_da_viga_com_as_fases(do_modelo):
    e, grelhas, _d, _a = do_modelo
    (m,) = [x for x in memorias.memorias_de_vigas(e, {"vigas": grelhas}) if "V1" in x.elemento]
    (s,) = [s for s in m.secoes if "flecha" in s.titulo]
    assert [b.nome for b in s.blocos if isinstance(b, me.Verificacao)] == [f"Flecha: {n}" for n in (pf.SOZINHA, pf.SOLIDARIZADA, pf.FINAL)]
    assert len(s.resumo[0]) == len(s.resumo[1]) and s.resumo[1][2] == "0,25 (1,60)"
    assert not any("flechas não calculadas" in p for p in m.pendencias)


def test_a_final_toma_o_lugar_da_flecha_da_grelha():
    """Vão de 8 m com 18 kN/m de permanente e 9 de variável: a peça passa de L/250, e a Central e o relatório usam a mesma flecha."""
    p, e = _edificio((0.0, 8.0), 0.30, 0.50, **DO_MODELO)
    viga = e.pavimentos[1].vigas[0]
    viga.cargas += [el.CargaAplicada("Permanente", 18.0), el.CargaAplicada("Variável", 9.0)]
    grelhas = {}
    _docs, avisos = detalhar.gerar(p, e, ("vigas",), grelhas=grelhas)
    (vp,) = next(iter(grelhas.values())).vigas.values()
    (f,), ((_nome, r),) = vp.flechas, vp.flechas_da_peca
    assert f.at == pytest.approx(r.fases[-1].flecha) and not f.ok and f.lim == pytest.approx(r.vao / 250)
    assert any("contraflecha" in a for a in avisos)
    assert "VIG-05" in {a.codigo for a in avisos_de_vigas(p, e, [vp.resultado_central(e.pavimentos[1].id)])}


@pytest.mark.parametrize("engaste", [None, 1.0])
def test_dois_vaos_cada_um_com_a_sua_peca(engaste):
    """8 e 6 m: a flecha final de cada peça cai no vão dela; com engaste, os momentos da ligação diminuem as duas."""
    def flechas(valor):
        p, e = _edificio((0.0, 8.0, 14.0), 0.30, 0.50, **DO_MODELO)
        if valor is not None:
            next(c for c in p.criterios if c.chave == "pre_moldados_engaste_vigas").valor = valor
        e.pavimentos[1].vigas[0].cargas.append(el.CargaAplicada("Permanente", 12.0))
        grelhas = {}
        detalhar.gerar(p, e, ("vigas",), grelhas=grelhas)
        (vp,) = next(iter(grelhas.values())).vigas.values()
        assert [f.at for f in vp.flechas] == pytest.approx([r.fases[-1].flecha for _n, r in vp.flechas_da_peca])
        assert [r.vao for _n, r in vp.flechas_da_peca] == pytest.approx([8.0, 6.0])
        return [f.at for f in vp.flechas]
    com, livre = flechas(engaste), flechas(None)
    assert com == pytest.approx(livre) if engaste is None else all(a < b for a, b in zip(com, livre))
