"""PRE.23w (D-4214): o aço do vento no piso que mistura lajes com e sem capa. Oráculos: contas à mão nas docstrings."""
from __future__ import annotations

import pytest
from shapely.geometry import Polygon
from test_canto_da_cinta_pre23v import piso_de_blocos

from estructo.aplicacoes import diafragma_desenho as dgd
from estructo.lajes import diafragma_armadura as da
from estructo.lajes import diafragma_pre as dg
from estructo.lajes import ponta_pi as pp
from estructo.modelo import alveolares as al
from estructo.modelo import comandos as cm

TRES = [(0, 0, 10, 8), (10, 0, 20, 8), (20, 0, 30, 8)]
EM_L = [*TRES, (0, 8, 10, 14)]


def misto(blocos=TRES, capas=(0.05, 0.0, 0.05), alturas=(0.20, 0.25), angulo=90.0, vento=1.0, pi=False):
    """`alturas`: do painel com capa e do sem ela."""
    projeto, e, pav = piso_de_blocos(blocos, angulo=angulo)
    e.vento.v0 *= vento
    for laje_id, capa in [(x.id, c) for x, c in zip(pav.lajes, capas)]:
        h = alturas[0] if capa else alturas[1]
        secao = next(s for s in al.secoes_pi_genericas() if abs(s.altura - 0.5) < 1e-6) if pi else al.secao_por_medidas(f"LA{h * 100:.0f}", 1.20, h, 6, 0.15, 0.15)
        cm.Historico(projeto).executar(al.distribuir_nas_lajes(e, [laje_id], secao, capa, angulo, al.CriteriosPaineis(ate=al.ENTRADA, apoio=0.12)))
    return projeto, e, pav, dg.verificar(projeto, e)


def _armar(caso):
    (arm,) = da.do_edificio(caso[0], caso[1], caso[3])
    return arm


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


@pytest.fixture(scope="module")
def simples():
    caso = misto()
    return *caso, _armar(caso)


def test_borda_e_pilares_na_cinta_do_piso_todo(simples):
    """Painel de 20 com capa de 5, ou de 25 sem ela: cinta de 25 cm em todo o piso. As barras da borda de baixo ficam a 4 cm dela, de face a face de pilar menos 3 cm: 9,54 m, nos três vãos.
    As bainhas ficam a 25/2 = 12,5 cm do nível do piso (4,00)."""
    _p, _e, _pav, _l, arm = simples
    assert arm.cinta and arm.mista and arm.capa == pytest.approx(0.25)
    baixo = [b for b in arm.bordas if b.a[1] == b.b[1] and b.a[1] < 1.0]
    assert [b.comprimento for b in baixo] == pytest.approx([9.54] * 3) and all(b.recuo == pytest.approx(0.04) for b in baixo)
    assert not any(x.motivo for x in arm.ligacoes) and len(arm.ligacoes) == 8
    assert all(b.cota == pytest.approx(4.0 - 0.125) for x in arm.ligacoes for b in x.bainhas)


def test_barras_na_ponta_so_da_laje_sem_capa(simples):
    """Oito painéis de 1,20 em 10 m, sete juntas e duas pontas: 14 barras, todas na laje do meio."""
    _p, _e, pav, _l, arm = simples
    assert len(arm.pontas) == 14 and {b.laje_id for b in arm.pontas} == {pav.lajes[1].id}


def test_forca_na_laje_sem_capa_e_folga(simples):
    """A força nas juntas da laje sem capa não passa da maior do piso, e a sobra não é menor que a resistência da laje mais fraca menos essa maior força."""
    _p, e, pav, lista, _arm = simples
    trechos = dg.Piso(e, pav, 1).trechos({})
    menor = min(t.limite if t.sem_capa else t.dispensa for t in trechos)
    for d in lista:
        maior = max(d.junta, d.junta_sem_capa)
        assert 0.0 < d.junta_sem_capa <= maior and menor - maior - 1e-9 <= d.folga


def test_na_junta_guarda_a_sobra_e_a_forca_sem_capa():
    """Capa que dispensa tela até 11 kN/m e bielas de 250; graute até 9. Com 8 no graute, sobra 1; com 10 na capa, 1; com 12 na capa, −1, e tela de 12/(µ · fyd)."""
    capa, graute = dg.Trecho(11.0, 250.0), dg.Trecho(9.0, 9.0, dg.GRAUTE)
    x = dg._na_junta(dg.Diafragma("Piso", 1, "0°"), graute, 80.0, 8.0)
    assert (x.folga, x.junta_sem_capa, x.tela) == pytest.approx((1.0, 8.0, 0.0))
    x = dg._na_junta(x, capa, 100.0, 10.0)
    assert (x.folga, x.junta_sem_capa) == pytest.approx((1.0, 8.0))
    x = dg._na_junta(x, capa, 120.0, 12.0)
    assert (x.folga, x.junta_sem_capa, x.tela) == pytest.approx((-1.0, 8.0, 12.0 / (dg.MU * dg.FYD) * 10.0))


def test_tela_a_mais_so_na_laje_com_capa():
    """Com o vento 1,5 vez mais rápido, a junta da ponta do piso passa da dispensa, e a tela a mais fica nas lajes das pontas, que têm capa."""
    caso = misto(vento=1.5)
    arm = _armar(caso)
    com = [Polygon(x.contorno).buffer(0.01) for x in caso[2].lajes if x.nervura.capa > 0.0]
    assert arm.tela and arm.onde and all(any(p.covers(g) for p in com) for g in arm.onde)


def test_paineis_da_mesma_altura():
    """20 com capa de 5 ao lado de 20 sem capa: cintas de 25 e de 20. As barras ficam no meio da mais baixa, a 10 cm do topo, e os cortes das duas saem separados."""
    caso = misto(alturas=(0.20, 0.20))
    arm = _armar(caso)
    assert arm.capa == pytest.approx(0.20)
    (doc,), _a = dgd.documentos(*caso[:2], caso[3])
    textos = _textos(doc)
    assert any("a 10 cm do topo do piso" in t for t in textos) and textos.count("CINTA: N2") == 2


def test_canto_reentrante_no_piso_misto():
    """Piso em L: as duas filas seguem na cinta da viga de dentro, e a planta fica em 1:75, com os detalhes em 1:25."""
    caso = misto(EM_L, (0.0, 0.05, 0.0, 0.05))
    arm = _armar(caso)
    assert sum(b.por_dentro for b in arm.bordas) == 2 and not any("reentrante" in a for a in arm.avisos)
    (doc,), _a = dgd.documentos(*caso[:2], caso[3])
    assert any("1:75, DETALHES 1:25" in t for t in _textos(doc))


def test_painel_pi():
    """A espera na mesa sai só nos painéis da laje sem capa, com a força das juntas dela: As = v · 2,50/(0,6 · 43,478)."""
    caso = misto(capas=(0.05, 0.0, 0.0), pi=True)
    esperas, arm = pp.do_edificio(caso[0], caso[1], caso[3]), _armar(caso)
    v = max(d.junta_sem_capa for d in caso[3])
    assert esperas and {b.laje_id for b in arm.pontas} == {x.id for x in caso[2].lajes[1:]}
    assert max(x.necessaria for x in esperas.values()) == pytest.approx(v * 2.50 / (0.6 * 43.478), rel=1e-3)


def test_pilar_que_termina_no_fundo_da_capa():
    """O P1 só encosta na laje com capa: a peça para 5 cm abaixo do piso. Com a bainha de ø38 a 12,5 cm do topo sobram 12,5 − 5 − 1,9 = 5,6 cm, e ela cabe. Com capa de 9 cm e
    painéis de 20, a cinta mais baixa tem 20: 10 − 9 − 1,9 < 0, e sai aviso."""
    _p, e, _pav, _l = caso = misto()
    desenho = dgd._Desenho(e, caso[2], arm := _armar(caso), 75)
    quina, meio = (next(x for x in arm.ligacoes if x.nome == n) for n in ("P1", "P2"))
    assert desenho._termina(quina) == pytest.approx(0.05) and desenho._termina(meio) == pytest.approx(0.0)
    outro = _armar(misto(capas=(0.09, 0.0, 0.09), alturas=(0.20, 0.20)))
    assert "fundo da capa" in next(x for x in outro.ligacoes if x.nome == "P1").motivo


def test_prancha(simples):
    """A planta diz a capa de cada laje, não há aviso, e a tabela tem todas as barras."""
    projeto, e, _pav, lista, arm = simples
    (doc,), avisos = dgd.documentos(projeto, e, lista)
    textos = _textos(doc)
    assert textos.count("capa 5 cm") == 2 and textos.count("sem capa") == 1
    assert not any("mesmo piso" in a for a in avisos)
    assert sum(o.ferro.quantidade for o in doc.objetos if o.ferro is not None) == len(arm.pontas) + sum(b.n for b in arm.bordas) + sum(x.n for x in arm.ligacoes)


@pytest.mark.parametrize("recuo", (0.0, 0.20))
def test_altura_da_cinta_em_cada_viga_e_na_ligacao(recuo):
    """Painéis de 20, capas de 5, 0 e 5, e 20 cm concretados no local: bastam na laje do meio e faltam 5 cm nas vigas que apoiam as das pontas. No P2, a cinta tem 25 de um lado e 20 do outro.
    Vale com o contorno das lajes no eixo das vigas de 40 ou na face delas, 20 cm antes."""
    projeto, e, pav, _l = misto(alturas=(0.20, 0.20))
    for v in pav.vigas:
        v.capa_h, v.capa_alma_h = 0.05, 0.15
    for x in pav.lajes:
        x.contorno = [tuple(q) for q in Polygon(x.contorno).buffer(-recuo, join_style=2).exterior.coords[:-1]] if recuo else x.contorno
    arm = _armar((projeto, e, pav, dg.verificar(projeto, e)))
    avisos = [a for a in arm.avisos if "mais baixa que a cinta" in a]
    do_meio = next(v.nome for v in pav.vigas if v.pontos[0] == (10, 0) and v.pontos[1] == (20, 0))
    assert len(avisos) == 1 and "cinta de 25 cm" in avisos[0] and do_meio not in avisos[0].split(":")[0].split(", ")
    desenho = dgd._Desenho(e, pav, arm, 75)
    assert sorted(desenho._alturas(next(x for x in arm.ligacoes if x.nome == "P2"))) == pytest.approx([0.20, 0.25])


def test_tela_grossa_pede_conferir_a_cinta():
    """O fio de 5,0 da Q196 ancora na cinta; o de 5,6 da Q246 pede conferência."""
    grossa = {}
    for vento in (3.0, 3.5, 4.0):
        arm = _armar(misto(capas=(0.08, 0.0, 0.08), vento=vento))
        if arm.tela:
            grossa[arm.tela] = any("pode não ancorar a tela" in a for a in arm.avisos)
    assert True in grossa.values() and False in grossa.values()
    assert all(aviso == (da.TELAS_Q[tela][0] > 5.0) for tela, aviso in grossa.items())


def test_cortes_da_cinta_dizem_as_lajes():
    """A mesma barra corre junto a lajes de alturas diferentes: cada corte diz de que lajes é."""
    caso = misto(alturas=(0.20, 0.20))
    (doc,), _a = dgd.documentos(*caso[:2], caso[3])
    junto = [t for t in _textos(doc) if t.startswith("junto a ")]
    assert len(junto) >= 2 and len(set(junto)) >= 2


def test_juntas_quase_sem_folga_no_canto():
    """Com o vento 1,5 vez mais rápido, as juntas do piso em L sem capa ficam quase cheias: o aviso diz isso, e não centenas de metros de laje que faltariam."""
    avisos = [a for a in _armar(misto(EM_L, (0.0,) * 4, (0.20, 0.20), vento=1.5)).avisos if "reentrante" in a]
    assert avisos and any("quase não têm folga" in a for a in avisos) and not any("faltam" in a and int(a.split("faltam ")[1].split()[0]) > 3000 for a in avisos)
