"""Comparação de consumo entre edifícios (pedido do Eng. Rodrigo, 28/11/2026: «comparar consumos entre vários
edifícios escolhidos»).

Oráculo à mão, com o edifício de `test_quantitativos_planta._edificio` (valores conferidos lá):
- concreto 0,270 (pilar) + 0,33950 (viga) + 2,35656 (laje) = 2,96606 m³; área 20,407 m²;
  fôrmas 3,600 + 4,365 + 19,638 = 27,603 m².
- espessura média = 2,96606 / 20,407 · 100 = 14,5345 cm; taxa de fôrmas = 27,603 / 20,407 = 1,35262 m²/m².
- Edifício B = o mesmo com o Tipo repetido 2 vezes: área 40,814 m² (+100 %), espessura igual (0 %).
- Aço: A tem um detalhe de viga de 100 kg (100 / 0,3395 = 294,551 kg/m³); B tem 150 kg × 2 repetições = 300 kg sobre
  0,679 m³ = 441,826 kg/m³ (+50 %).
"""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from estructo import comparacao_edificios as ce
from estructo import consumo as co
from estructo import relatorios_resultados as rr
from tests.test_quantitativos_planta import _edificio


def _dois(monkeypatch):
    a, tipo_a = _edificio()
    a.nome = "Edifício A"
    a.documentos = [NS(tipo="armadura_viga", pavimento_id=tipo_a.id, peso=100.0)]
    b, tipo_b = _edificio()
    b.nome = "Edifício B"
    tipo_b.repeticoes = 2
    b.documentos = [NS(tipo="armadura_viga", pavimento_id=tipo_b.id, peso=150.0)]
    monkeypatch.setattr(co, "_peso_do_documento", lambda d: d.peso)
    return ce.indices_do_edificio(a), ce.indices_do_edificio(b, "outro.estr")


def test_indices_contra_a_conta_a_mao(monkeypatch):
    a, b = _dois(monkeypatch)
    assert a.area == pytest.approx(20.407) and a.concreto == pytest.approx(2.96606) and a.forma == pytest.approx(27.603)
    assert a.espessura == pytest.approx(14.5345, abs=1e-4) and a.taxa_forma == pytest.approx(1.35262, abs=1e-5)
    assert a.taxa_do_grupo("Vigas") == pytest.approx(294.551, abs=1e-3)
    assert a.espessura_do_grupo("Lajes") == pytest.approx(2.35656 / 20.407 * 100)
    assert b.area == pytest.approx(40.814) and b.espessura == pytest.approx(a.espessura)
    assert b.taxa_do_grupo("Vigas") == pytest.approx(441.826, abs=1e-3)
    assert ce.diferenca(b.area, a.area) == pytest.approx(1.0)
    assert ce.diferenca(b.taxa_do_grupo("Vigas"), a.taxa_do_grupo("Vigas")) == pytest.approx(0.5)
    assert a.taxa_do_grupo("Lajes") is None              # sem detalhe de laje: «—», não zero
    assert ce.diferenca(None, 1.0) is None and ce.diferenca(1.0, 0.0) is None


def test_pagina_mostra_os_edificios_lado_a_lado(monkeypatch):
    a, b = _dois(monkeypatch)
    html = ce.pagina_comparacao([a, b])
    assert "Comparar edifícios" in html and "Edifício A" in html and "Edifício B" in html and "outro.estr" in html
    assert "referência" in html and "(+100 %)" in html and "(+50 %)" in html and "(0 %)" in html
    assert "pilha:300/" in html and "barra:" in html and "Taxa de armadura por grupo (kg/m³)" in html
    assert "Escolher os edifícios" in ce.pagina_comparacao([])


def test_relatorios_levam_a_comparacao(monkeypatch):
    a, b = _dois(monkeypatch)
    e, _t = _edificio()
    ctx = rr.Contexto(e, None)
    ctx.comparacao = [a, b]
    assert "Edifício B" in rr.pagina("comparar", ctx)    # o consumo não depende do processamento
    assert [r for r, _ in rr.trilha("comparar", ctx)] == ["Relatórios", "Resumo estrutural", "Comparar edifícios"]


def test_janela_escolhe_edificios_de_outro_projeto(qtbot, tmp_path, monkeypatch):
    from estructo.modelo import Projeto, arquivo
    from estructo_ui.janelas.relatorio_global import DialogoComparar, JanelaRelatorioGlobal
    e, _t = _edificio()
    e.nome = "Atual"
    outro, _t2 = _edificio()
    outro.nome = "Vizinho"
    caminho = arquivo.salvar(Projeto(edificios=[outro]), tmp_path / "vizinho.estr")
    monkeypatch.setattr(rr.rgp, "grupos", lambda *a, **k: [])
    ctx = rr.Contexto(e, NS(pilares=None, vigas={}), projeto=Projeto(edificios=[e]))
    j = JanelaRelatorioGlobal([], contexto=ctx)
    qtbot.addWidget(j)
    d = DialogoComparar(j, j.candidatos_da_comparacao(), set())
    qtbot.addWidget(d)
    assert d.adicionar_projeto(str(caminho)) == 1
    escolhidos = d.escolhidos()
    assert [(x.nome, o) for x, o in escolhidos] == [("Atual", "este projeto"), ("Vizinho", "vizinho.estr")]
    j.comparar(escolhidos)
    texto = j.texto_da_pagina()
    assert j.endereco == "comparar" and "Atual" in texto and "Vizinho" in texto and "(0 %)" in texto
