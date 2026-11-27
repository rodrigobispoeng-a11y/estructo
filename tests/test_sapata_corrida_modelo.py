"""Sapata corrida sob parede no modelo (sapatas especiais, fatia 3, 27/11/2026; Eng. Rodrigo: «As duas, nessa ordem»,
primeiro sob parede, depois sob pilar-parede).

A parede de alvenaria não é elemento do pórtico na fundação: a carga linear característica q (kN/m) entra na sapata
(hipótese D-622). O cálculo é o de `fundacoes.sapatas.corrida` (oráculo em `test_sapata_corrida.py`); aqui, à mão:
- parede de (0; 0) a (4; 0), bw = 0,20 m, q = 200 kN/m, h = 0,40, σadm = 200 kPa, Df = 1,00, γc = 25, γsolo = 18:
  B = 1,15 m (o mesmo caso do oráculo); contorno local ±0,575 × ±2,00 m, origem no meio da parede (2; 0); o x local
  é transversal à parede (ângulo da parede − 90°), então a base na planta vai de y = −0,575 a 0,575 e x de 0 a 4;
- detalhe: 32 N1 ø 10 c/12,7 transversais (paralelas à largura B) e 5 N2 de distribuição ao longo da parede.
"""
from __future__ import annotations

import math

import pytest

from estructo.modelo import sapatas as sm


def _edificio():
    from estructo.modelo import Edificio, Pavimento, Projeto
    ed = Edificio("Corrida", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação")])
    ed.fck_fundacoes = 25.0            # o C25 do oráculo (ρmín = 0,150 %); cobrimento do edifício = 3 cm
    return Projeto(edificios=[ed]), ed


def _corrida(**kw):
    base = dict(p0=(0.0, 0.0), p1=(4.0, 0.0), largura_parede=0.20, carga_linear=200.0, altura=0.40,
                tensao_admissivel=200.0, profundidade=1.0, nome="SC1")
    base.update(kw)
    return sm.sapata_corrida(**base)


def test_corrida_sob_parede_tem_a_largura_do_calculo():
    s = _corrida()
    assert s.tipo == "Corrida" and s.pilares == []
    assert s.origem == pytest.approx((2.0, 0.0))
    planta = sm.contorno_na_planta(s)
    xs, ys = [x for x, _ in planta], [y for _, y in planta]
    assert (min(xs), max(xs)) == (pytest.approx(0.0), pytest.approx(4.0))
    assert (min(ys), max(ys)) == (pytest.approx(-0.575), pytest.approx(0.575))
    assert (s.altura, s.altura_borda, s.carga_linear, s.largura_parede) == (0.40, 0.40, 200.0, 0.20)


def test_corrida_valida_sem_pilares_e_pede_a_carga():
    from estructo.modelo import ERRO
    assert not [p for p in sm.validar_sapata(_corrida(), "s") if p.severidade == ERRO]
    sem_carga = _corrida()
    sem_carga.carga_linear = None
    assert any("carga" in p.mensagem for p in sm.validar_sapata(sem_carga, "s") if p.severidade == ERRO)
    larga = _corrida()
    larga.contorno = [(-0.05, -2.0), (0.05, -2.0), (0.05, 2.0), (-0.05, 2.0)]
    assert any("parede" in p.mensagem for p in sm.validar_sapata(larga, "s") if p.severidade == ERRO)


def test_corrida_sem_tensao_pede_a_largura():
    with pytest.raises(ValueError):
        _corrida(tensao_admissivel=None)
    s = _corrida(tensao_admissivel=None, largura=1.30)
    assert max(y for _, y in sm.contorno_na_planta(s)) == pytest.approx(0.65)


def test_processamento_e_detalhe_da_corrida():
    from estructo.aplicacoes import detalhar as dt
    from estructo.fundacoes.sapatas import processamento as ps
    proj, ed = _edificio()
    fund = ed.pavimentos[0]
    fund.sapatas.append(_corrida())
    item = ps.calcular_corrida(proj, ed, fund.id, fund.sapatas[0])
    r = item.resultado
    assert item.ok and r.B == pytest.approx(1.15) and r.s_principal == pytest.approx(0.13)
    assert r.sigma == pytest.approx(192.83, abs=0.01)
    proc = ps.ProcessamentoSapatas({}, [], corridas={item.sapata_id: item})
    feitos, avisos = dt.dados_das_sapatas(ed, fund, proc=proc)
    assert avisos == []
    ((s, d),) = feitos
    assert d.parede and (d.B, d.L) == (pytest.approx(1.15), pytest.approx(4.0))
    assert (d.malhas["inferior_x"].n, d.malhas["inferior_y"].n) == (32, 5)
    assert d.fck == pytest.approx(25.0) and d.cobrimento == pytest.approx(0.03)


def test_linha_da_tabela_da_corrida():
    from estructo.fundacoes.sapatas import processamento as ps
    proj, ed = _edificio()
    fund = ed.pavimentos[0]
    fund.sapatas.append(_corrida())
    item = ps.calcular_corrida(proj, ed, fund.id, fund.sapatas[0])
    linha = ps.linha(ed, item)
    assert linha[0] == "SC1" and linha[1] == "parede 20 cm"
    assert linha[2] == "115 × 400 × 40" and linha[3] == pytest.approx(200.0)
    assert linha[4] == "193 / 200" and linha[-1] == "OK"
    assert math.isclose(len(linha), len(ps.COLUNAS))


def test_sapata_sob_pilares_recusa_a_corrida():
    proj, ed = _edificio()
    with pytest.raises(ValueError, match="parede"):
        sm.sapata_sob_pilares(ed, ed.pavimentos[0].id, ["x"], "Corrida")


from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo)


def test_comando_sapata_corrida_por_cliques(janela_planta):
    """Fundações › Sapata corrida: a janela da parede (B calculada = 1,15 m no caso do oráculo) e os cliques do eixo
    como o muro; dois trechos viram duas corridas; Ctrl+Z desfaz."""
    janela, planta, ed, tipo = janela_planta

    def aceitar(dialogo):
        dialogo.bw.setValue(0.20)
        dialogo.q.setValue(200.0)
        dialogo.sigma.setValue(200.0)
        dialogo.df.setValue(1.0)
        dialogo.h.setValue(0.40)
        assert dialogo.info.text() == "B = 1,15 m"
        return True
    antes = len(tipo.sapatas)
    assert janela.lancar_sapata_corrida(aceitar) and planta.comando == "corrida"
    for p in ((30.0, 40.0), (34.0, 40.0), (34.0, 43.0)):
        planta.ponto_escolhido(p)
    assert planta.concluir_e_selecionar()
    novas = tipo.sapatas[antes:]
    assert [s.tipo for s in novas] == ["Corrida", "Corrida"]
    assert [s.carga_linear for s in novas] == [200.0, 200.0]
    assert max(y for _x, y in sm.contorno_na_planta(novas[0])) == pytest.approx(40.575)
    assert max(x for x, _y in sm.contorno_na_planta(novas[1])) == pytest.approx(34.575)
    janela.pilha_desfazer.undo()
    assert len(tipo.sapatas) == antes + 1
