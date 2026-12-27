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
    sem_carga.carga_linear = None              # Eng. Rodrigo (27/11/2026): sem carga, a das paredes de cima
    assert not [p for p in sm.validar_sapata(sem_carga, "s") if p.severidade == ERRO]
    sem_carga.carga_linear = -10.0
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
    """Fundações › Sapata corrida: a janela da parede (B calculada = 1,15 m no caso do oráculo, com a carga
    informada) e os cliques do eixo como o muro. Três pontos em esquadro fazem uma corrida contínua em L (Eng.
    Rodrigo, 27/11/2026: «em L»); dois pontos, a reta. Ctrl+Z desfaz."""
    janela, planta, ed, tipo = janela_planta

    def aceitar(dialogo):
        dialogo.das_paredes.setChecked(False)
        dialogo.bw.setValue(0.20)
        dialogo.q.definir_interna(200.0)                 # kN/m e kPa, na unidade da tela
        dialogo.sigma.definir_interna(200.0)
        dialogo.df.setValue(1.0)
        dialogo.h.setValue(0.40)
        assert dialogo.info.text() == "B = 1,15 m"
        return True
    antes = len(tipo.sapatas)
    assert janela.lancar_sapata_corrida(aceitar) and planta.comando == "corrida"
    for p in ((30.0, 40.0), (34.0, 40.0), (34.0, 43.0)):
        planta.ponto_escolhido(p)
    assert planta.concluir_e_selecionar()
    (l,) = tipo.sapatas[antes:]
    assert l.tipo == "Corrida" and l.carga_linear == pytest.approx(200.0, abs=0.05)
    assert [tuple(sm.para_planta(l, q)) for q in l.eixo_parede] == [(30.0, 40.0), (34.0, 40.0), (34.0, 43.0)]
    planta_l = sm.contorno_na_planta(l)
    assert (max(x for x, _y in planta_l), max(y for _x, y in planta_l)) == (pytest.approx(34.575), pytest.approx(43.0))
    assert janela.lancar_sapata_corrida(aceitar)
    for p in ((30.0, 50.0), (34.0, 50.0)):
        planta.ponto_escolhido(p)
    assert planta.concluir_e_selecionar()
    assert len(tipo.sapatas) == antes + 2 and not tipo.sapatas[-1].eixo_parede
    janela.pilha_desfazer.undo()
    assert len(tipo.sapatas) == antes + 1


# --- corrida sob pilar-parede (a segunda pedida, 27/11/2026) ------------------------------------------------------------
def _pilar_parede():
    """Pilar-parede 200 × 20 (comprido em x) com centro em (5; 0), nascendo na Fundação."""
    from estructo.modelo import Pavimento
    from tests.test_grelha_pavimento import _pilar
    proj, ed = _edificio()
    ed.pavimentos.append(Pavimento("Térreo", 3.0, 3.0, "Tipo"))
    fund, ter = ed.pavimentos
    p = _pilar(ed, "P1", 5.0, 0.0, fund, ter, b=2.00, h=0.20)
    return proj, ed, fund, p


def test_corrida_sob_pilar_parede_segue_o_pilar():
    """B = 1,20 dada; o comprimento é o do pilar mais a mesma aba (B − bw)/2 = 0,50 nas pontas: 3,00 m."""
    proj, ed, fund, p = _pilar_parede()
    s = sm.sapata_corrida_sob_pilar(ed, fund.id, p.id, largura=1.20, altura=0.40, nome="SC1",
                                    tensao_admissivel=300.0, profundidade=1.0)
    assert (s.tipo, s.pilares, s.largura_parede, s.carga_linear) == ("Corrida", [p.id], pytest.approx(0.20), None)
    planta = sm.contorno_na_planta(s)
    xs, ys = [x for x, _ in planta], [y for _, y in planta]
    assert (min(xs), max(xs), min(ys), max(ys)) == tuple(pytest.approx(v) for v in (3.5, 6.5, -0.6, 0.6))
    from estructo.modelo import ERRO
    fund.sapatas.append(s)
    assert not [x for x in sm.validar_sapata(s, "s", ed, fund) if x.severidade == ERRO]


def test_calculo_da_corrida_sob_pilar_parede():
    """Oráculo à mão, por metro de base (ℓ = 3,00 m), sem excentricidade ao longo do pilar:
    - característica N = 600 kN, Mx = 60 kN·m (global; o x local da corrida é −y, então comprime o lado +x local):
      q = 200 kN/m, m = 20 kN·m/m. V = 200 + 25·0,40·1,20 + 18·0,60·1,00 = 222,80 kN/m; σ = 222,80/1,20 ± 6·20/1,44
      = 185,667 ± 83,333 → σmáx = 269,00, σmín = 102,33 kPa (≤ 300); e = 9,0 cm ≤ 20 cm;
    - ELU N = 840, Mx = 84 → qd = 280, md = 28, ed = 0,10: p1 = 280/1,20·(1 + 0,6/1,20) = 350,0, p2 = 116,667;
      rígida (0,40 ≥ 1,00/3); x = 0,50 + 0,03 = 0,53, p(x) = 350 − 233,333·0,53/1,20 = 246,944;
      M = 0,53²·(700 + 246,944)/6 = 44,333 kN·m/m; VSd na face: p(0,50) = 252,778, VSd = 0,50·(350 + 252,778)/2
      = 150,694 kN/m;
    - detalhe: As,mín 6,00 cm²/m (C25) → ø 10 c/13; (300 − 6 − 1) = 293/13 → 23 vãos → 24 barras; distribuição
      5 barras (o oráculo do arquivo de cálculo com B = 1,20: 3,00·1,20/0,7854 = 4,6 → 5; 113/33 → 4 vãos → 5)."""
    from estructo.aplicacoes import detalhar as dt
    from estructo.fundacoes.blocos.contrato import Esforcos
    from estructo.fundacoes.sapatas import processamento as ps
    from estructo.fundacoes.sapatas.cargas import CombinacaoSapata
    proj, ed, fund, p = _pilar_parede()
    s = sm.sapata_corrida_sob_pilar(ed, fund.id, p.id, largura=1.20, altura=0.40, nome="SC1",
                                    tensao_admissivel=300.0, profundidade=1.0)
    fund.sapatas.append(s)
    combs = [CombinacaoSapata("K1", "característica", {p.id: Esforcos(N=600.0, Mx=60.0)}),
             CombinacaoSapata("D1", "ELU", {p.id: Esforcos(N=840.0, Mx=84.0)}, fator_peso_proprio=1.4)]
    item = ps.calcular_corrida(proj, ed, fund.id, s, combinacoes=combs)
    r = item.resultado
    assert item.ok and r.B == pytest.approx(1.20) and r.rigida
    assert (r.sigma, r.sigma_min) == (pytest.approx(269.0, abs=0.01), pytest.approx(102.33, abs=0.01))
    assert r.Md == pytest.approx(44.333, abs=1e-3) and r.VSd == pytest.approx(150.694, abs=1e-3)
    proc = ps.ProcessamentoSapatas({}, [], corridas={s.id: item})
    ((_s, d),), avisos = dt.dados_das_sapatas(ed, fund, proc=proc)
    assert avisos == [] and not d.parede and [n for n, _c in d.pilares] == ["P1"]
    assert (d.B, d.L) == (pytest.approx(1.20), pytest.approx(3.00))
    assert (d.malhas["inferior_x"].n, d.malhas["inferior_y"].n) == (24, 5)


def _por_metro(finalidade="característica", **esforcos):
    """(q, m) por metro da corrida de 3,00 m sob o pilar-parede, com uma combinação da `finalidade`."""
    from estructo.fundacoes.blocos.contrato import Esforcos
    from estructo.fundacoes.sapatas import processamento as ps
    from estructo.fundacoes.sapatas.cargas import CombinacaoSapata
    _proj, ed, fund, p = _pilar_parede()
    s = sm.sapata_corrida_sob_pilar(ed, fund.id, p.id, largura=1.20, altura=0.40, tensao_admissivel=300.0,
                                    profundidade=1.0)
    k, d = ps.cargas_por_metro(ed, fund.id, s, [CombinacaoSapata("C1", finalidade, {p.id: Esforcos(**esforcos)})])
    return (k or d)[0]


@pytest.mark.parametrize("momento, q", [(150.0, 300.0), (300.0, 400.0), (600.0, 800.0), (-600.0, 800.0)])
def test_metro_mais_carregado_com_a_ponta_da_corrida_levantando(momento, q):
    """N = 600 kN, ℓ = 3,00 m, momento ao longo do pilar. Oráculo à mão: até e = ℓ/6 = 0,50 m o diagrama é o trapézio,
    q = 200·(1 + 6e/3): e = 0,25 → 300; e = 0,50 → 400 kN/m (triângulo inteiro, 2·600/3). Com e = 1,00 m a ponta levanta:
    o triângulo tem o centro de gravidade sob a resultante, a 0,50 m da borda, logo 1,50 m de comprimento, e
    q = 2·600/1,50 = 800 kN/m (a expressão do trapézio daria 600)."""
    assert _por_metro(N=600.0, My=momento)[0] == pytest.approx(q)


@pytest.mark.parametrize("finalidade", ["característica", "ELU"])
@pytest.mark.parametrize("esforcos, motivo", [(dict(N=600.0, My=900.0), "fora da base"), (dict(N=-50.0), "tração")])
def test_corrida_que_nao_equilibra_nao_passa_calada(finalidade, esforcos, motivo):
    """e = 1,50 m = ℓ/2 e o arranque do pilar não têm apoio no solo: a combinação não pode sumir da envoltória."""
    with pytest.raises(ValueError, match=f"C1.*{motivo}"):
        _por_metro(finalidade, **esforcos)


def test_janela_e_montagem_da_corrida_sob_pilar_parede(qtbot):
    from estructo_ui.sapatas.lancamento import DialogoCorrida, montar_sapata
    d = DialogoCorrida()
    qtbot.addWidget(d)
    d.sob.setCurrentIndex(d.sob.findData("Pilar-parede"))
    d.b.setValue(1.20)
    d.h.setValue(0.40)
    d.sigma.definir_interna(300.0)
    assert not d.q.isEnabled() and d.b.isEnabled() and "pilar-parede" in d.nota.text()
    proj, ed, fund, p = _pilar_parede()
    s = montar_sapata({**d.valores(), "tipo": "Corrida"}, ed, fund.id, [p.id], "SC1")
    assert s.tipo == "Corrida" and s.pilares == [p.id]
    assert max(x for x, _y in sm.contorno_na_planta(s)) == pytest.approx(6.5)
    with pytest.raises(ValueError):
        montar_sapata({**d.valores(), "tipo": "Corrida"}, ed, fund.id, [p.id, p.id], "SC2")
