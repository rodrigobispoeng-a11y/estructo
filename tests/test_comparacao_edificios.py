"""Comparação de consumo entre edifícios (pedido do Eng. Rodrigo, 28/11/2026: «comparar consumos entre vários
edifícios escolhidos»).

Oráculo à mão, com o edifício de `test_quantitativos_planta._edificio` (valores conferidos lá):
- concreto 0,270 (pilar) + 0,33950 (viga) + 2,35656 (laje) = 2,96606 m³; área 20,407 m²;
  fôrmas 3,600 + 4,947 + 19,638 = 28,185 m² (viga de borda com a face externa cheia, D-747).
- espessura média = 2,96606 / 20,407 · 100 = 14,5345 cm; taxa de fôrmas = 28,185 / 20,407 = 1,38114 m²/m².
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
    assert a.area == pytest.approx(20.407) and a.concreto == pytest.approx(2.96606) and a.forma == pytest.approx(28.185)
    assert a.espessura == pytest.approx(14.5345, abs=1e-4) and a.taxa_forma == pytest.approx(1.38114, abs=1e-5)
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
    assert "▲</span> <span" in html and "=</span> <span" in html        # setas ao lado dos índices comparados
    assert ce.seta(0.12).count("▲") == 1 and ce.seta(-0.12).count("▼") == 1 and "=" in ce.seta(0.004)
    assert ce.seta(None) == ""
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


def test_perfil_em_radar_e_diferencas(monkeypatch):
    """Radar: cada eixo dividido pelo maior. Vigas: 294,551 / 441,826 = 0,6667 (A) e 1,0 (B); espessura igual → 1,0
    nos dois. Laje sem detalhe em ninguém: sem eixo."""
    a, b = _dois(monkeypatch)
    rotulos, series = ce.perfil([a, b])
    assert rotulos == ["Espessura média", "Fôrmas m²/m²", "Aço kg/m²", "Aço kg/m³", "Vigas kg/m³"]
    assert series[0][0] == pytest.approx(1.0) and series[1][0] == pytest.approx(1.0)
    assert series[0][4] == pytest.approx(2 / 3, abs=1e-4) and series[1][4] == pytest.approx(1.0)
    html = ce.pagina_comparacao([a, b])
    assert "Perfil dos edifícios" in html and "radar:360/" in html
    assert "Diferença para a referência" in html and "desvio:220/0.5000/0.5000" in html   # +50 % na borda de ±50 %
    assert ce.desvio(None, 0.5) == "—"


def test_janela_desenha_radar_e_desvio(qtbot):
    from estructo_ui.janelas.relatorio_global import MARGEM_RADAR, desenhar_desvio, desenhar_radar
    img = desenhar_desvio("220/-0.2500/0.5000")
    assert (img.width(), img.height()) == (220, 12)
    assert img.pixelColor(80, 6).name() == rr.COR["ok"].lower()           # abaixo: verde, à esquerda do centro
    assert img.pixelColor(160, 6).name() != rr.COR["aviso"].lower()       # nada à direita
    src = ce.radar([ce.IndicesEdificio("A", "x", 1, 1, 1, 1, 1), ce.IndicesEdificio("B", "y", 1, 2, 1, 1, 1)])
    spec = src.split('src="radar:')[1].split('"')[0]
    img = desenhar_radar(spec)
    assert (img.width(), img.height()) == (360 + 2 * MARGEM_RADAR, 360)


def test_custo_estimado_e_aco_por_bitola(monkeypatch):
    """Custo à mão (preços 650 R$/m³, 120 R$/m², 11 R$/kg): A = 2,96606·650 + 28,185·120 + 100·11
    = 1.927,939 + 3.382,20 + 1.100 = 6.410,139 R$ → / 20,407 m² = 314,115 R$/m². Bitolas: φ8 30 kg e φ10 70 kg
    (B: × 2 repetições) → 30 % e 70 %."""
    from estructo.consumo import Precos, custo
    monkeypatch.setattr(co, "_bitolas_do_documento", lambda d: {"8": 0.3 * d.peso, "10": 0.7 * d.peso})
    a, b = _dois(monkeypatch)
    p = Precos(650.0, 120.0, 11.0)
    c = custo(a.concreto, a.forma, a.aco, p)
    assert sum(c.values()) == pytest.approx(6410.139, abs=1e-3)
    assert sum(ce.custo_por_m2(a, p).values()) == pytest.approx(314.115, abs=1e-3)
    assert b.aco_por_bitola == {"8": pytest.approx(90.0), "10": pytest.approx(210.0)}
    html = ce.pagina_comparacao([a, b], p)
    assert "Custo estimado por m² de pavimento" in html and "R$ 314" in html and "φ 10" in html and "70 %" in html
    r = rr.custo_html(a.concreto, a.forma, a.aco, a.area, p)
    assert "rosca:132/" in r and "R$ 6.410" in r and "R$ 314/m²" in r
    assert "φ 8" in rr.bitolas_html(a.aco_por_bitola)


def test_precos_vem_dos_criterios():
    from estructo.consumo import precos_do_projeto
    from estructo.modelo import Criterio, Projeto
    e, _t = _edificio()
    pr = Projeto(edificios=[e], criterios=[Criterio("custo_aco", 9.5, escopo="escritório")])
    p = precos_do_projeto(pr, e)
    assert (p.concreto, p.forma, p.aco) == (650.0, 120.0, 9.5)


def test_rosca_desenhada(qtbot):
    from estructo_ui.janelas.relatorio_global import desenhar_rosca
    img = desenhar_rosca("100/0.5000-C08A2E_0.5000-3B6EA8")
    assert img.pixelColor(80, 30).name() == "#c08a2e"       # metade direita: primeira parte (a partir do topo)
    assert img.pixelColor(20, 70).name() == "#3b6ea8"
    assert img.pixelColor(50, 50).name() == "#ffffff"       # furo


def test_base_do_escritorio_e_faixa(tmp_path, monkeypatch):
    """Faixa à mão: espessuras 14,5345 (A) e 20,0 e 10,0 de outros dois da tipologia → sem A: mín 10, média 15,
    máx 20; A (14,53) fica dentro. Guardar de novo o mesmo edifício substitui o registro."""
    from estructo import base_indices as bi
    a, _b = _dois(monkeypatch)
    a.uso = "Residencial"
    caminho = tmp_path / "base" / bi.NOME_ARQUIVO
    outros = [{"nome": n, "origem": "x", "tipologia": "Residencial", "data": "", "area": 1.0,
               "indices": {"espessura": v}} for n, v in (("B", 20.0), ("C", 10.0))]
    bi.guardar(caminho, outros + [bi.registro(a, "28/11/2026")])
    regs = bi.guardar(caminho, [bi.registro(a, "29/11/2026")])
    assert len(regs) == 3 and [r["data"] for r in regs if r["nome"] == "Edifício A"] == ["29/11/2026"]
    f = bi.faixa(regs, "Residencial", "espessura", excluir=(a.nome, a.origem))
    assert (f.minimo, f.media, f.maximo, f.n) == (10.0, 15.0, 20.0, 2)
    assert bi.posicao(a.espessura, f) == "dentro da faixa" and bi.posicao(25.0, f) == "acima da faixa"
    html = bi.faixa_html(a, regs)
    assert "Faixa típica do escritório — Residencial" in html and "regua:260/10.0000/15.0000/20.0000/14.5345" in html
    assert "ainda não tem" in bi.faixa_html(a, [])
    assert bi.ler(tmp_path / "nao-existe.json") == []


def test_por_pavimento_dispersao_e_evolucao(monkeypatch):
    """Por pavimento: o Tipo de A tem a laje, a viga e o pilar (2,96606 m³ / 20,407 m² = 14,53 cm); B repete o Tipo 2
    vezes e a espessura do tipo não muda (= 0 %). Evolução: aço por m² de B = 300/40,814 = 7,3504 contra
    100/20,407 = 4,9003 → 150 % do primeiro."""
    import base64
    import json
    from estructo.consumo import Precos
    a, b = _dois(monkeypatch)
    assert ce.indice_do_tipo(a, "Tipo", "espessura") == pytest.approx(14.5345, abs=1e-4)
    assert ce.indice_do_tipo(b, "Tipo", "espessura") == pytest.approx(14.5345, abs=1e-4)
    assert ce.indice_do_tipo(a, "Térreo", "espessura") is None
    ev = ce.evolucao([a, b], Precos(650.0, 120.0, 11.0))
    dados = json.loads(base64.urlsafe_b64decode(ev.split("linhas:520x260/")[1].split('"')[0]))
    aco = next(s for s in dados["series"] if s["rot"] == "Aço kg/m²")
    assert aco["v"] == [pytest.approx(100.0), pytest.approx(150.0)]
    d = ce.dispersao([a, b], [{"nome": "Z", "origem": "o", "tipologia": "Residencial",
                               "indices": {"espessura": 18.0, "aco_por_area": 4.0}}])
    dados = json.loads(base64.urlsafe_b64decode(d.split("dispersao:520x300/")[1].split('"')[0]))
    assert len(dados["pontos"]) == 2 and dados["fundo"] == [{"x": 18.0, "y": 4.0}]
    html = ce.pagina_comparacao([a, b], Precos(650.0, 120.0, 11.0), [], "")
    assert "Espessura média por tipo de pavimento" in html and "Dispersão" in html and "Evolução" in html


def test_janela_guarda_na_base_e_exporta_pdf(qtbot, tmp_path, monkeypatch):
    from estructo import base_indices as bi
    from estructo_ui.janelas.relatorio_global import JanelaRelatorioGlobal
    a, b = _dois(monkeypatch)
    e, _t = _edificio()
    monkeypatch.setattr(rr.rgp, "grupos", lambda *x, **k: [])
    ctx = rr.Contexto(e, NS(pilares=None, vigas={}))
    ctx.caminho_base = str(tmp_path / bi.NOME_ARQUIVO)
    ctx.comparacao = [a, b]
    j = JanelaRelatorioGlobal([], contexto=ctx, inicio="comparar")
    qtbot.addWidget(j)
    assert j.guardar_na_base() == 2 and len(bi.ler(ctx.caminho_base)) == 2
    pdf = tmp_path / "c.pdf"
    j.exportar_pdf(str(pdf))
    assert pdf.read_bytes()[:5] == b"%PDF-" and pdf.stat().st_size > 5000
