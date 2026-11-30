"""Corrida contínua em L e carga das paredes do pavimento de cima (Eng. Rodrigo, 27/11/2026, resposta à D-622: «sim,
em L»).

Oráculos à mão:
- paredes no Térreo (planta de cima da Fundação): A de (0; 0) a (4; 0) com 12 kN/m (permanente) e A' de (0; 0) a
  (2; 0) com 3 kN/m (variável) no mesmo alinhamento; B de (4; 0) a (4; 3) com 20 kN/m; C de (2; −1) a (2; 1),
  atravessando o eixo (não conta). No trecho (0; 0)–(4; 0): 12 + 3 = 15 kN/m de 0 a 2 m e 12 de 2 a 4 → 15 kN/m;
  em (4; 0)–(4; 3): 20 kN/m; numa linha afastada 1 m: nenhuma.
- L de (0; 0)–(4; 0)–(4; 3) com B = 0,80 (b = 0,40): d1 = (1; 0), n1 = (0; 1), d2 = (0; 1), n2 = (−1; 0):
  contorno (0; 0,4), (3,6; 0,4), (3,6; 3), (4,4; 3), (4,4; −0,4), (0; −0,4) (seis vértices, quina em esquadro).
- Cálculo do L sem carga informada: q = máx(15; 20) = 20 kN/m (a envoltória dos trechos); B = 0,80, h = 0,40,
  Df = 1,00: σ = (20 + 25·0,40·0,80 + 18·0,60·0,60)/0,80 = (20 + 8 + 6,48)/0,80 = 43,10 kPa.
"""
from __future__ import annotations

import pytest

from estructo.modelo import sapatas as sm


def _edificio():
    from estructo.modelo import Edificio, Pavimento, Projeto
    from estructo.modelo import elementos as el
    ed = Edificio("Corrida L", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                         Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    ed.fck_fundacoes = 25.0
    ter = ed.pavimentos[1]
    paredes = [el.CargaLinearLaje(pontos=[(0.0, 0.0), (4.0, 0.0)], valor=12.0),
               el.CargaLinearLaje(pontos=[(0.0, 0.0), (2.0, 0.0)], natureza="Variável", valor=3.0),
               el.CargaLinearLaje(pontos=[(4.0, 0.0), (4.0, 3.0)], valor=20.0),
               el.CargaLinearLaje(pontos=[(2.0, -1.0), (2.0, 1.0)], valor=50.0)]
    ter.lajes.append(el.Laje("L1", contorno=[(-1.0, -1.0), (5.0, -1.0), (5.0, 4.0), (-1.0, 4.0)],
                             cargas_lineares=paredes))
    return Projeto(edificios=[ed]), ed


def test_carga_das_paredes_do_pavimento_de_cima():
    _proj, ed = _edificio()
    fund = ed.pavimentos[0].id
    assert sm.carga_das_paredes_acima(ed, fund, (0.0, 0.0), (4.0, 0.0), 0.20) == pytest.approx(15.0)
    assert sm.carga_das_paredes_acima(ed, fund, (4.0, 0.0), (4.0, 3.0), 0.20) == pytest.approx(20.0)
    assert sm.carga_das_paredes_acima(ed, fund, (0.0, 1.0), (4.0, 1.0), 0.20) is None
    assert sm.carga_das_paredes_acima(ed, ed.pavimentos[1].id, (0.0, 0.0), (4.0, 0.0), 0.20) is None   # sem planta acima


def test_contorno_da_corrida_em_l():
    s = sm.sapata_corrida_em_l((0.0, 0.0), (4.0, 0.0), (4.0, 3.0), 0.20, None, largura=0.80, nome="SC1")
    planta = {tuple(round(c, 9) for c in sm.para_planta(s, q)) for q in s.contorno}
    assert planta == {(0.0, 0.4), (3.6, 0.4), (3.6, 3.0), (4.4, 3.0), (4.4, -0.4), (0.0, -0.4)}
    assert [tuple(sm.para_planta(s, q)) for q in s.eixo_parede] == [(0.0, 0.0), (4.0, 0.0), (4.0, 3.0)]
    from estructo.modelo import ERRO
    assert not [p for p in sm.validar_sapata(s, "s") if p.severidade == ERRO]
    with pytest.raises(ValueError, match="ângulo reto"):
        sm.sapata_corrida_em_l((0.0, 0.0), (4.0, 0.0), (6.0, 3.0), 0.20, 20.0, largura=0.80)


def test_calculo_do_l_pelas_paredes_de_cima():
    from estructo.fundacoes.sapatas import processamento as ps
    proj, ed = _edificio()
    fund = ed.pavimentos[0]
    s = sm.sapata_corrida_em_l((0.0, 0.0), (4.0, 0.0), (4.0, 3.0), 0.20, None, largura=0.80, altura=0.40,
                               tensao_admissivel=200.0, profundidade=1.0, nome="SC1")
    fund.sapatas.append(s)
    item = ps.calcular_corrida(proj, ed, fund.id, s)
    assert item.ok and item.carga_paredes == pytest.approx(20.0)
    assert item.resultado.B == pytest.approx(0.80) and item.resultado.sigma == pytest.approx(43.10, abs=0.01)
    linha = ps.linha(ed, item)
    assert linha[2] == "80 × 700 × 40 (L)" and linha[3] == pytest.approx(20.0)


def test_sem_parede_em_cima_pede_a_carga():
    from estructo.fundacoes.sapatas import processamento as ps
    proj, ed = _edificio()
    fund = ed.pavimentos[0]
    s = sm.sapata_corrida((0.0, 2.0), (4.0, 2.0), 0.20, 100.0, 0.40, "SC1", largura=1.0, tensao_admissivel=200.0)
    s.carga_linear = None
    item = ps.calcular_corrida(proj, ed, fund.id, s)
    assert not item.ok and "informe a carga" in item.erro


def test_detalhe_da_corrida_em_l():
    """O caso do oráculo da corrida (q = 200, B = 1,15, ø 10 c/13, 5 de distribuição) num L (0; 0)–(4; 0)–(4; 3):
    - N1, trecho 1 com a quina: 4,00 + 0,575 = 4,575 m → (457,5 − 6 − 1) = 450,5/13 = 34,7 → 35 vãos → 36 barras;
    - N2, trecho 2 depois da quina: 3,00 − 0,575 = 2,425 m → 235,5/13 = 18,1 → 19 vãos → 20 barras;
    - N3 e N4: as 5 da distribuição; a N4 atravessa a quina: reta da corrida de 3,575 m, maior que a da N3 menos
      1,00 m (a diferença dos comprimentos dos trechos com a quina: 4,575 − 3,575).
    Um contorno só na planta (sem junta na quina), corte A-A e sem «PREVER ARRANQUES»."""
    from estructo.aplicacoes import corrida_l_desenho as cl
    from estructo.aplicacoes import sapata_desenho as sd
    from estructo.desenho import relacao_ferros as rf
    from estructo.fundacoes.sapatas import corrida as cr
    r = cr.calcular(cr.DadosCorrida(q=200.0, bw=0.20, h=0.40, sigma_adm=200.0, profundidade=1.0))
    eixo = [(0.0, 0.0), (4.0, 0.0), (4.0, 3.0)]
    g = cl.armacao("SC1", r, eixo, 0.20, 0.40, 0.03, 25.0, 10.0)
    pos = [p for p, *_ in g["trechos"]]
    assert [(p.nome, p.quantidade) for p in pos] == [("N1", 36), ("N2", 20), ("N3", 5), ("N4", 5)]
    assert pos[2].reta - pos[3].reta == 100
    doc = cl.documento("SC1", r, eixo, 0.20, 0.40, 0.03, 25.0, 10.0)
    formas = [o for o in doc.objetos if o.nivel == sd.N_FORMA and o.primitiva is not None]
    assert len(formas) == 1 and len(formas[0].primitiva.pontos) == 6
    textos = [o.anotacao.texto for o in doc.objetos if getattr(o, "anotacao", None) is not None]
    assert "CORTE A-A" in textos and "PREVER ARRANQUES" not in textos
    assert sorted(p.marca for p in rf.posicoes(doc, "SC1")) == [1, 2, 3, 4]


def test_global_detalha_a_corrida_em_l():
    from estructo.aplicacoes import detalhar as dt
    proj, ed = _edificio()
    fund = ed.pavimentos[0]
    fund.sapatas.append(sm.sapata_corrida_em_l((0.0, 0.0), (4.0, 0.0), (4.0, 3.0), 0.20, None, largura=0.80,
                                               altura=0.40, tensao_admissivel=200.0, profundidade=1.0, nome="SC1"))
    docs, avisos = dt.documentos_corridas_l(ed, fund)
    assert avisos == [] and [d.nome for d in docs] == ["SC1"] and docs[0].pavimento_id == fund.id
    feitos, _ = dt.dados_das_sapatas(ed, fund)
    assert feitos == []


def test_montar_pelas_paredes_de_cima():
    """Janela com «Carga das paredes do pavimento de cima»: o L do oráculo pega 20 kN/m (a maior dos trechos) para a
    largura e fica sem carga gravada (o processamento relê as paredes); sem parede sob um trecho, recusa."""
    from estructo_ui.sapatas.lancamento import montar_corridas
    _proj, ed = _edificio()
    fund = ed.pavimentos[0].id
    valores = {"das_paredes": True, "largura_parede": 0.20, "carga_linear": 0.0, "altura": 0.40,
               "tensao_admissivel": 50.0, "profundidade": 1.0, "largura_calculada": True, "largura": 1.0}
    (s,) = montar_corridas(valores, [(0.0, 0.0), (4.0, 0.0), (4.0, 3.0)], ["SC1", "SC2"], ed, fund)
    # B: 50·B ≥ 20 + 10·B + 10,8·(B − 0,2) → 29,2·B ≥ 17,84 → B ≥ 0,611 → 0,65
    assert s.carga_linear is None and s.eixo_parede
    from estructo.fundacoes.sapatas import processamento as ps
    assert ps.largura_da_corrida(s) == pytest.approx(0.65)
    with pytest.raises(ValueError, match="sem parede"):
        montar_corridas(valores, [(0.0, 2.0), (4.0, 2.0)], ["SC1"], ed, fund)
