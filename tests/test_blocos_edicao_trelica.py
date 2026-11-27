"""Q.5e: edição da treliça do B3 (ligar, desligar e acrescentar barras) e os comandos de domínio.

Oráculo à mão (método dos nós): bloco de 4 estacas nos cantos de um quadrado de lado 2e = 1,50 m (a = 0,75 m), pilar
40 × 40 no centro, Nd = 2000 kN, β = 1, d' = 0,10 m, h = 1,10 m (d = 1,00 m) e tg θ mínima 1, como o
`test_b3_quatro_estacas_igual_a_blevot`: cada quarto do pilar (nó em (±0,10; ±0,10), z = 1,10) leva Nd/4 = 500 kN
à estaca do seu canto (z = 0,10). Projeção horizontal da biela: 0,65 m em x e 0,65 m em y; vertical d = 1,00 m.
- Treliça automática (tirantes no contorno): cada tirante de lado = 500·0,65/1,00 = 325 kN (Blévot,
  Nd·(2e − ap)/(16·d) = 2000·2,6/16 = 325).
- Editada (desligar os 4 tirantes de lado e acrescentar os 2 tirantes diagonais E1–E3 e E2–E4): o empuxo horizontal
  da biela no nó da estaca fica todo na diagonal, 500·(0,65·√2)/1,00 = 459,62 kN em cada diagonal.
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos import edicao_trelica as et
from estructo.fundacoes.blocos.contrato import bloco_de_dict, bloco_para_dict
from estructo.fundacoes.blocos.reacoes import ForaDoDominio
from tests.test_blocos_bielas import bloco_quatro, so_n, tirantes

DIAGONAIS = (et.EdicaoBarra("desligar", "E1", "E2", "tirante"), et.EdicaoBarra("desligar", "E2", "E3", "tirante"),
             et.EdicaoBarra("desligar", "E3", "E4", "tirante"), et.EdicaoBarra("desligar", "E4", "E1", "tirante"),
             et.EdicaoBarra("acrescentar", "E1", "E3", "tirante"), et.EdicaoBarra("acrescentar", "E2", "E4", "tirante"))


def _calc(b, solucao="elástica"):
    return bt.calcular(b, so_n(2000), solucao=solucao, beta=1.0, d_linha=0.1, tg_min=1.0)


def _pares(res, tipo):
    return {frozenset((res.modelo.nos[r.barra.i].id, res.modelo.nos[r.barra.j].id)): r.forca
            for r in res.barras if r.barra.tipo == tipo}


def test_automatica_da_325_nos_lados():
    res = _calc(bloco_quatro())
    assert sorted(r.forca for r in tirantes(res)) == pytest.approx([325.0] * 4, rel=1e-6)


@pytest.mark.parametrize("solucao", ["elástica", "mínimo aço"])
def test_tirantes_diagonais_a_mao(solucao):
    b = replace(bloco_quatro(), edicao_trelica=DIAGONAIS)
    res = _calc(b, solucao)
    assert res.residuo == pytest.approx(0, abs=1e-6)
    pares = _pares(res, "tirante")
    assert set(pares) == {frozenset(("E1", "E3")), frozenset(("E2", "E4"))}     # os de lado saíram do equilíbrio
    esperado = 500.0 * 0.65 * math.sqrt(2) / 1.00
    for f in pares.values():
        assert f == pytest.approx(esperado, rel=1e-6)
    assert any("treliça editada" in a and "6 de 6" in a for a in res.avisos)
    assert sum(1 for b_ in res.modelo.barras if not b_.ativa) == 4


def test_pilar_pelo_id_vale_para_todos_os_nos_e_mecanismo_recusado():
    """Desligar «P1–E1» tira a biela do quarto do pilar até E1: o nó da estaca fica só com os tirantes horizontais e a
    reação vertical dele não fecha; a treliça vira mecanismo e é recusada (o resolver aponta o Q.5e)."""
    b = replace(bloco_quatro(), edicao_trelica=(et.EdicaoBarra("desligar", "P1", "E1", "biela"),))
    m = bt.montar(b, so_n(2000), bt.rigido_6gl(b, so_n(2000)), beta=1.0, d_linha=0.1, tg_min=1.0)
    fora = [x for x in m.barras if not x.ativa]
    assert len(fora) == 1 and fora[0].tipo == "biela"
    assert {m.nos[fora[0].i].dono, m.nos[fora[0].j].dono} == {"P1", "E1"}
    with pytest.raises(ForaDoDominio, match="mecanismo|sem solução"):
        _calc(b)


def test_ligar_volta_ao_automatico():
    ed = DIAGONAIS[:4] + tuple(et.EdicaoBarra("ligar", x.de, x.para, "tirante") for x in DIAGONAIS[:4])
    res = _calc(replace(bloco_quatro(), edicao_trelica=ed))
    assert sorted(r.forca for r in tirantes(res)) == pytest.approx([325.0] * 4, rel=1e-6)


def test_no_inexistente_vira_aviso_e_nao_muda_nada():
    b = replace(bloco_quatro(), edicao_trelica=(et.EdicaoBarra("desligar", "S.E1", "E2"),))
    res = _calc(b)
    assert sorted(r.forca for r in tirantes(res)) == pytest.approx([325.0] * 4, rel=1e-6)
    assert any("sem efeito" in a and "S.E1" in a for a in res.avisos)
    assert not any("treliça editada" in a for a in res.avisos)


@pytest.mark.parametrize("args, msg", [(("apagar", "E1", "E2"), "ação"), (("acrescentar", "E1", "E3"), "tipo"),
                                       (("desligar", "E1", "E1"), "mesmo"), (("ligar", "E1", "E2", "viga"), "tipo")])
def test_edicao_invalida(args, msg):
    with pytest.raises(ValueError, match=msg):
        et.EdicaoBarra(*args)


def test_contrato_ida_e_volta_com_a_edicao():
    b = replace(bloco_quatro(), edicao_trelica=DIAGONAIS)
    volta = bloco_de_dict(bloco_para_dict(b))
    assert volta.edicao_trelica == DIAGONAIS


# ------------------------------------------------------------------------------------------- comandos de domínio
def _caso_dominio():
    from estructo.fundacoes.blocos import arranjos as ar
    from estructo.modelo import blocos as mb
    from test_fatia_pilar_2 import caso
    proj, ed = caso()
    fund = ed.pavimentos[0]
    fund.sapatas.clear()
    p = ed.pilares[0]
    b = mb.bloco_sob_pilares(ed, fund.id, [p.id], ar.CATALOGO[4][0], 0.40, nome="B1", altura=1.10)
    fund.blocos.append(b)
    return proj, ed, fund, b, p


def test_comando_editar_desfazer_e_contrato():
    from estructo.modelo import blocos as mb
    from estructo.modelo import comandos as cm
    from estructo.modelo import comandos_modelador as cmd
    proj, ed, fund, b, p = _caso_dominio()
    hist = cm.Historico(proj)
    ids = [e.id for e in b.estacas]
    hist.executar(cmd.editar_trelica_bloco(ed, b.id, "desligar", ids[0], ids[1], "tirante"))
    hist.executar(cmd.editar_trelica_bloco(ed, b.id, "acrescentar", ids[0], ids[2], "tirante"))
    assert b.edicao_trelica == [{"acao": "desligar", "de": ids[0], "para": ids[1], "tipo": "tirante"},
                                {"acao": "acrescentar", "de": ids[0], "para": ids[2], "tipo": "tirante"}]
    c = mb.para_contrato(ed, fund.id, b)
    assert [e.acao for e in c.edicao_trelica] == ["desligar", "acrescentar"]
    hist.desfazer()
    assert len(b.edicao_trelica) == 1
    hist.executar(cmd.limpar_edicao_trelica(ed, b.id))
    assert b.edicao_trelica == [] and mb.para_contrato(ed, fund.id, b).edicao_trelica == ()
    with pytest.raises(cm.ComandoRecusado, match="automática"):
        cmd.limpar_edicao_trelica(ed, b.id)
    # o pilar do bloco e um nó dele valem; estaca de outro bloco não
    cmd.editar_trelica_bloco(ed, b.id, "desligar", p.id, ids[0])
    cmd.editar_trelica_bloco(ed, b.id, "desligar", f"{p.id}.1", ids[0])
    with pytest.raises(cm.ComandoRecusado, match="não é estaca"):
        cmd.editar_trelica_bloco(ed, b.id, "desligar", "E99", ids[0])
    with pytest.raises(cm.ComandoRecusado, match="tipo"):
        cmd.editar_trelica_bloco(ed, b.id, "acrescentar", ids[0], ids[2])


def test_edicao_nao_passa_na_copia_de_propriedades():
    from estructo.modelo import comandos as cm
    assert "edicao_trelica" not in cm.campos_copiaveis("BlocoEstacas", _caso_dominio()[3])
