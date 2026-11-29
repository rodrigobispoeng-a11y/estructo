"""R.6 (29/11/2026): resumo de materiais com as cordoalhas de protensão por tipo e diâmetro e o custo estimado.

Oráculo à mão, com o edifício de `test_quantitativos_planta._edificio` (concreto conferido lá, todo na planta do
Tipo: pilar 0,270 m³, viga 0,33950 e laje 2,35656), o Tipo repetido 2 vezes e os pilares em C40:
- concreto por classe: C40 = 0,270 × 2 = 0,540 m³; C30 = (0,33950 + 2,35656) × 2 = 5,39212 m³.
- Viga protendida A no Tipo (2 repetições), detalhe valendo 2 vigas iguais, uma linha de tabela Ø12,7 com 120,0 m de
  cordoalha, 2 ativas e 2 passivas, massa 0,890 kgf/m (D-533): vezes 2 × 2 = 4 → 480,0 m; peso 480 × 0,890 = 427,2 kg;
  + 4 % (resumo de protensão do TQS) = 444,288 kg; 8 ativas e 8 passivas.
- Viga protendida B na Cobertura, Ø15,2 com 50,0 m, 1 ativa e 1 passiva, massa 1,102 kg/m (NBR 7483:2021, tabela 2,
  CP190 RB 15,2): peso 55,1 kg; + 4 % = 57,304 kg.
- Total de cordoalhas = 444,288 + 57,304 = 501,592 kg; custo a 35 R$/kg = 17.555,72 R$.
"""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from estructo import consumo as co
from estructo import relatorios_resultados as rr
from tests.test_quantitativos_planta import _edificio


def _linha(total, diametro, massa, ativas, passivas):
    return {"cabo": "C1", "cordoalhas": 4, "diametro": diametro, "quantidade": 1, "unitario": total / 4,
            "total": total, "ativas": ativas, "passivas": passivas, "intermediarias": 0, "along_ini": 50,
            "along_fim": 0, "massa_linear": massa}


def _protendido(monkeypatch):
    e, tipo = _edificio()
    tipo.repeticoes = 2
    e.fck_pilares = 40.0
    cob = next(p for p in e.pavimentos if p.nome == "Cobertura")
    e.documentos = [
        NS(tipo="armadura_viga", pavimento_id=tipo.id, multiplicador=2,
           aplicacao={"protensao": {"tabela": [_linha(120.0, 12.7, 0.890, 2, 2)]}}),
        NS(tipo="armadura_viga", pavimento_id=cob.id, multiplicador=1,
           aplicacao={"protensao": {"tabela": [_linha(50.0, 15.2, 1.102, 1, 1)]}}),
        NS(tipo="armadura_viga", pavimento_id=tipo.id, aplicacao={}),          # viga comum: sem cordoalha
    ]
    monkeypatch.setattr(co, "_peso_do_documento", lambda d: 0.0)
    return e, tipo, cob


def test_cordoalhas_por_tipo_e_diametro_contra_a_conta_a_mao(monkeypatch):
    e, tipo, cob = _protendido(monkeypatch)
    c = co.consumo_do_edificio(e)
    assert [(k.diametro, k.massa_linear) for k in c.cordoalhas] == [(12.7, 0.890), (15.2, 1.102)]
    a, b = c.cordoalhas
    assert a.comprimento == pytest.approx(480.0) and a.peso == pytest.approx(427.2)
    assert a.peso_acrescido == pytest.approx(444.288) and (a.ativas, a.passivas) == (8, 8)
    assert b.peso == pytest.approx(55.1) and b.peso_acrescido == pytest.approx(57.304)
    assert c.cordoalha == pytest.approx(501.592)
    por_pav = {p.nome: p.cordoalha for p in c.pavimentos}
    assert por_pav["Tipo"] == pytest.approx(444.288) and por_pav["Cobertura"] == pytest.approx(57.304)
    assert por_pav["Térreo"] == 0.0


def test_concreto_por_classe(monkeypatch):
    e, _tipo, _cob = _protendido(monkeypatch)
    c = co.consumo_do_edificio(e)
    assert c.concreto_por_fck() == {30.0: pytest.approx(5.39212, abs=1e-6), 40.0: pytest.approx(0.540, abs=1e-6)}


def test_custo_das_cordoalhas():
    p = co.Precos(650.0, 120.0, 11.0, 35.0)
    c = co.custo(0.0, 0.0, 0.0, p, 501.592)
    assert c["Cordoalhas"] == pytest.approx(17555.72)
    assert "Cordoalhas" not in co.custo(1.0, 1.0, 1.0, p)        # sem protensão: só os três materiais


def test_preco_da_cordoalha_vem_dos_criterios():
    from estructo.modelo import Criterio, Projeto
    e, _t = _edificio()
    assert co.precos_do_projeto(Projeto(edificios=[e]), e).cordoalha == 35.0          # hipótese de partida
    pr = Projeto(edificios=[e], criterios=[Criterio("custo_cordoalha", 28.0, escopo="escritório")])
    assert co.precos_do_projeto(pr, e).cordoalha == 28.0


def test_pagina_do_resumo_de_materiais(monkeypatch):
    from estructo.modelo import Projeto
    e, _tipo, _cob = _protendido(monkeypatch)
    ctx = rr.Contexto(e, None, projeto=Projeto(edificios=[e]))
    html = rr.pagina("materiais", ctx)                        # sem processamento: o consumo não depende dele
    assert "Resumo de materiais" in html and "Cordoalhas de protensão" in html
    assert "CP190 RB" in html and "12,7" in html and "15,2" in html
    assert "444,3" in html and "57,3" in html and "501,6" in html           # peso + 4 % por diâmetro e total
    assert "C40" in html and "C30" in html and "Concreto por classe" in html
    assert "Cordoalhas" in html and "R$ 35/kg" in html and "R$ 17.556" in html   # custo estimado
    assert rr.trilha("materiais", ctx)[-1] == ("Resumo de materiais", None)


def test_resumo_estrutural_mostra_as_cordoalhas(monkeypatch):
    e, _tipo, _cob = _protendido(monkeypatch)
    html = rr._consumo_html(e, co.Precos(650.0, 120.0, 11.0, 35.0))
    assert "Cordoalhas de protensão (kg)" in html and "502" in html and "Taxa de cordoalhas (kg/m²)" in html


def test_sem_protensao_a_pagina_avisa(monkeypatch):
    e, _t = _edificio()
    monkeypatch.setattr(co, "_peso_do_documento", lambda d: 0.0)
    html = rr.pagina("materiais", rr.Contexto(e, None))
    assert "Nenhuma viga protendida detalhada" in html and "Sem detalhes de armadura" in html
