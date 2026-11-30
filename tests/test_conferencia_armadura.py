"""Conferência da armadura adotada × calculada no editor (Eng. Rodrigo, 22/11/2026), fatia 1: sapatas.

Oráculos à mão (sem o código):
- área da barra pela bitola nominal (NBR 7480:2022, Tabela B.1): ø10 → π·1,0²/4 = 0,7854 cm²; ø12,5 → 1,2272 cm²;
  ø8 → 0,5027 cm²;
- caso da fatia de sapatas (`test_fatia_sapata`): o momento é pequeno e governa o mínimo da NBR 6118:2023,
  17.3.5.2.1 (C30, CA-50: ρmín = 0,150 %) sobre b·h na largura toda: As,req = 0,0015·120·60 = 10,80 cm² por direção;
  adotada 9 ø12,5 = 9·1,2272 = 11,04 cm² ≥ 10,80 (atende); editada para 8 ø12,5 = 9,82 cm² < 10,80 (não atende);
- exigência de dois membros iguais num detalhe só: vale a maior.
"""
from __future__ import annotations

import math

import pytest

from estructo.aplicacoes import conferencia_armadura as ca
from estructo.aplicacoes import sapata as sp

A10 = math.pi * 1.0 ** 2 / 4
A125 = math.pi * 1.25 ** 2 / 4
A8 = math.pi * 0.8 ** 2 / 4
AS_MIN_FATIA = 0.0015 * 120 * 60          # cm²


def test_area_da_barra_pela_bitola_nominal():
    assert ca.area_barra_cm2(10.0) == pytest.approx(0.7854, abs=1e-4)
    assert ca.area_barra_cm2(12.5) == pytest.approx(1.2272, abs=1e-4)
    assert ca.area_barra_cm2(8.0) == pytest.approx(0.5027, abs=1e-4)


def _dados(malhas, faixas=None):
    return sp.SapataDados(nome="S1", malhas=malhas, pilares=[("P1", [(-0.1, -0.1), (0.1, -0.1), (0.1, 0.1),
                                                                     (-0.1, 0.1)])], faixas=faixas or {})


def test_conferencia_da_malha_editada():
    exigido = {"inferior_x": {"req": 9.0, "combinacao": "ELU1", "descricao": ""},
               "inferior_y": {"req": 5.0, "combinacao": "ELU2", "descricao": ""}}
    d = _dados({"inferior_x": sp.Malha(10.0, 12, 0.15), "inferior_y": sp.Malha(8.0, 10, 0.20)})
    lx, ly = ca.conferir_sapata(d, exigido)
    assert lx.adotada == pytest.approx(12 * A10) and lx.requerida == 9.0 and lx.atende is True
    assert lx.arranjo == "12 ø10 c/15,0"
    assert ly.adotada == pytest.approx(10 * A8) and ly.atende is True          # 5,03 ≥ 5,00
    # o engenheiro troca a malha em x por 8 ø10: 6,28 cm² < 9,00
    d.malhas["inferior_x"] = sp.Malha(10.0, 8, 0.25)
    lx, _ = ca.conferir_sapata(d, exigido)
    assert lx.atende is False and lx.razao == pytest.approx(8 * A10 / 9.0)
    assert ca.avisos([lx]) == ["Malha inferior, barras paralelas a x: adotada 6,28 cm² < calculada 9,00 cm² (ELU1)"]


def test_malha_desligada_com_exigencia_nao_atende_e_sem_exigencia_nao_confere():
    exigido = {"inferior_y": {"req": 5.0, "combinacao": "ELU1", "descricao": ""}}
    d = _dados({"inferior_x": sp.Malha(10.0, 12, 0.15)})
    lx, ly = ca.conferir_sapata(d, exigido)
    assert lx.requerida is None and lx.atende is None and lx.aviso() is None
    assert ly.adotada == 0.0 and ly.atende is False and "desligada" in ly.arranjo


def test_faixa_sob_pilar():
    exigido = {"faixa_P1": {"req": 4.0, "combinacao": "ELU1", "descricao": ""}}
    d = _dados({}, {"P1": sp.FaixaPilar("y", 10.0, 5, 0.10)})
    (lf,) = ca.conferir_sapata(d, exigido)
    assert lf.descricao == "Faixa transversal sob P1" and lf.adotada == pytest.approx(5 * A10)
    assert lf.atende is False                       # 3,93 < 4,00


def test_exigencias_da_analise_pegam_a_maior_requerida_com_a_combinacao():
    analise = {"results": [
        {"case": "ELU1", "design": {"armaduras": {"inferior_x": {"req": 7.1, "As": 7.9}},
                                    "faixas": [{"pilar": "P1", "largura": 0.5, "req_m": 8e-4, "arranjo": {"n": 4}},
                                               {"pilar": "P2", "arranjo": {"na_malha": True}}]}},
        {"case": "ELU2", "design": {"armaduras": {"inferior_x": {"req": 8.3, "As": 7.9}}}},
        {"case": "CAR1", "design": None}]}
    ex = ca.exigencias_sapata(analise)
    assert ex["inferior_x"]["req"] == pytest.approx(8.3) and ex["inferior_x"]["combinacao"] == "ELU2"
    assert ex["faixa_P1"]["req"] == pytest.approx(8e-4 * 0.5 * 1e4)       # 4,00 cm²
    assert "faixa_P2" not in ex                                            # parcela da malha única
    junto = ca.juntar(ex, {"inferior_x": {"req": 9.0, "combinacao": "ELU3", "descricao": ""}})
    assert junto["inferior_x"]["req"] == 9.0 and junto["faixa_P1"]["req"] == pytest.approx(4.0)


@pytest.fixture(scope="module")
def processado():
    from test_fatia_sapata import _caso

    from estructo.fundacoes.sapatas import processamento as ps
    proj, ed = _caso()
    return proj, ed, ps.processar(proj, ed)


def test_detalhe_do_processamento_leva_a_exigencia_e_confere(processado):
    from estructo.aplicacoes import detalhar as dt
    from estructo.aplicacoes import sapata_desenho as sd
    proj, ed, proc = processado
    docs, avisos = dt.gerar(proj, ed, ("sapatas",), sapatas=proc)
    assert not avisos
    doc = next(d for d in docs if d.nome == "S1")
    for k in ("inferior_x", "inferior_y"):
        assert doc.aplicacao["exigido"][k]["req"] == pytest.approx(AS_MIN_FATIA, abs=1e-6)
    linhas = ca.conferir_documento(doc)
    assert [ln.chave for ln in linhas] == ["inferior_x", "inferior_y"]
    assert all(ln.adotada == pytest.approx(9 * A125) and ln.atende for ln in linhas)
    # edição na janela da aplicação: 8 ø12,5 em x; a exigência fica com o detalhe refeito
    d = sp.de_dict(doc.aplicacao["dados"])
    d.malhas["inferior_x"] = sp.Malha(12.5, 8, 0.16)
    dif = sd.refazer(doc, d)
    novo = dict(dif.propriedades)["aplicacao"] if isinstance(dif.propriedades, dict) else \
        next(p[2] for p in dif.propriedades if p[0] == "aplicacao")
    assert novo["exigido"] == doc.aplicacao["exigido"]
    doc.aplicacao = novo
    lx, ly = ca.conferir_documento(doc)
    assert lx.atende is False and lx.adotada == pytest.approx(8 * A125) and ly.atende is True
    assert lx.adotada < AS_MIN_FATIA < 9 * A125


def test_detalhe_sem_processamento_nao_tem_conferencia():
    from test_fatia_sapata import _caso

    from estructo.aplicacoes import detalhar as dt
    proj, ed = _caso()
    docs, _ = dt.gerar(proj, ed, ("sapatas",))
    assert all("exigido" not in d.aplicacao and ca.conferir_documento(d) == [] for d in docs)


def test_central_de_avisos_com_o_detalhe_editado_abaixo_do_calculo(processado):
    from estructo import avisos as av
    from estructo.aplicacoes import detalhar as dt
    proj, ed, proc = processado
    docs, _ = dt.gerar(proj, ed, ("sapatas",), sapatas=proc)
    doc = next(d for d in docs if d.nome == "S1")
    antes, ed.documentos = ed.documentos, [doc]
    try:
        assert ca.avisos_de_detalhes(proj, ed) == []
        dados = dict(doc.aplicacao["dados"])
        dados["malhas"] = dict(dados["malhas"], inferior_y=[12.5, 8, 0.16])
        doc.aplicacao = dict(doc.aplicacao, dados=dados)
        (a,) = ca.avisos_de_detalhes(proj, ed)
        s1 = next(s for s in ed.pavimentos[0].sapatas if s.nome == "S1")
        assert (a.codigo, a.gravidade, a.origem, a.elemento_id) == ("ARM-01", av.ERRO, av.DETALHES, s1.id)
        assert "barras paralelas a y: adotada 9,82 cm² < calculada 10,80 cm²" in a.mensagem
        central = av.montar_central(proj, ed)
        assert [x.codigo for x in central.avisos(origem=av.DETALHES)] == ["ARM-01"]
    finally:
        ed.documentos = antes


def test_janela_da_sapata_mostra_a_conferencia_e_pede_confirmacao_ao_gravar(processado, qtbot):
    from estructo.aplicacoes import detalhar as dt
    from estructo_ui.janelas.sapata import JanelaSapata
    proj, ed, proc = processado
    docs, _ = dt.gerar(proj, ed, ("sapatas",), sapatas=proc)
    doc = next(d for d in docs if d.nome == "S1")
    gravados = []
    j = JanelaSapata(doc, gravar_no_projeto=lambda d: gravados.append(d) or "S1 atualizado no projeto")
    qtbot.addWidget(j)
    t = j.tabela_conferencia
    assert not j.secao_conferencia.isHidden() and t.rowCount() == 2
    assert t.item(0, 2).text() == "11,04" and t.item(0, 3).text() == "10,80" and t.item(0, 4).text() == "✓ 1,02"
    assert "todas atendem" in j.origem_armadura.text()
    _usar, _bit, n, _s = j.malhas["inferior_x"]
    n.setValue(8)                                                       # 8 ø12,5 = 9,82 cm² < 10,80
    assert "refeita" in j.mensagem.text(), j.mensagem.text()             # s do processamento sem arredondar
    assert t.item(0, 2).text() == "9,82" and t.item(0, 4).text() == "✗ 0,91"
    assert "ABAIXO" in j.origem_armadura.text() and not j.faixa_conferencia.isHidden()
    perguntas = []
    j.confirmar = lambda texto: perguntas.append(texto) or False
    assert not j.gravar_no_projeto() and not gravados
    assert "adotada 9,82 cm² < calculada 10,80 cm²" in perguntas[0]
    j.confirmar = lambda texto: True
    assert j.gravar_no_projeto() and gravados[0].aplicacao["exigido"]["inferior_x"]["req"] == pytest.approx(10.8)


def test_janela_da_sapata_sem_processamento_nao_mostra_a_conferencia(qtbot):
    from estructo_ui.janelas.sapata import JanelaSapata
    j = JanelaSapata()
    qtbot.addWidget(j)
    assert j.secao_conferencia.isHidden() and j.conferencia() == []
