"""Thread «Interface e funções» (15/11/2026), lote 3: Pilares e fundações (comandos que estavam em construção, P.10).
Oráculos à mão no edifício de teste (`tools.exemplo_3d.edificio_exemplo`): P1 20 × 40 centrado em (0; 0), P9 20 × 40
centrado em (0; 10,5); a planta Fundação está na cota −1,00."""
from __future__ import annotations

import pytest

from estructo.fundacoes.blocos.contrato import Estaca
from estructo.modelo import Eixo
from estructo.modelo import comandos as cm
from estructo.modelo import comandos_modelador as cmd
from estructo.modelo import consultas_planta as cq
from estructo.modelo.elementos import BlocoEstacas
from tests.apoios_de_teste import pilares_em
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)
from tests.test_vista_planta import _pav

LOTE_3 = ("pilares.inserir_em_eixos", "colocar.pilar.janela", "pilares.secoes_por_planta", "pilares.vinculos",
          "pilares.interferencias", "fundacoes.estacas", "fundacoes.estaca_broca", "fundacoes.cota",
          "fundacoes.importar")


def _eixos(ed):
    ed.eixos[:] = [Eixo("A", pontos=[(0.0, -1.0), (0.0, 12.0)]), Eixo("B", pontos=[(20.0, -1.0), (20.0, 12.0)]),
                   Eixo("1", pontos=[(-1.0, 0.0), (25.0, 0.0)]), Eixo("2", pontos=[(-1.0, 11.0), (25.0, 11.0)])]


def _bloco(ed):
    """B1 em (30; 30), contorno local 3,0 × 1,6 centrado, h = 60 cm, estacas Ø30 em (−0,9; 0) e (0,9; 0)."""
    fund = _pav(ed, "Fundação")
    b = BlocoEstacas("B1", origem=(30.0, 30.0), contorno=[(-1.5, -0.8), (1.5, -0.8), (1.5, 0.8), (-1.5, 0.8)],
                     altura=0.60, estacas=[Estaca("E1", -0.9, 0.0, 0.30), Estaca("E2", 0.9, 0.0, 0.30)])
    fund.blocos.append(b)
    return fund, b


def test_lote_3_deixa_de_estar_em_construcao(janela_planta):  # noqa: F811
    janela, *_ = janela_planta
    assert all(janela.registro.implementado(i) for i in LOTE_3)


def test_cruzamentos_de_eixos_a_mao():
    """Eixos x = 0, x = 20, y = 0 e y = 11: cruzamentos (0; 0), (20; 0), (0; 11) e (20; 11), em ordem de y e x; na
    janela (15; −1)–(25; 12), só os de x = 20."""
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    _eixos(ed)
    assert cmd.cruzamentos_de_eixos(ed) == [(0.0, 0.0), (20.0, 0.0), (0.0, 11.0), (20.0, 11.0)]
    assert cmd.cruzamentos_de_eixos(ed, (25.0, 12.0, 15.0, -1.0)) == [(20.0, 0.0), (20.0, 11.0)]


def test_pilares_nos_cruzamentos_pulam_o_que_ja_tem_pilar(janela_planta):  # noqa: F811
    """(0; 0) cai no P1: fica. (0; 11) está fora do P9 (y de 10,3 a 10,7). Saem 3 pilares; um Ctrl+Z tira os três."""
    janela, planta, ed, _tipo = janela_planta
    _eixos(ed)
    n = len(ed.pilares)
    assert janela.registro.executar("pilares.inserir_em_eixos") is not False
    novos = ed.pilares[n:]
    assert [(p.x, p.y) for p in novos] == [(20.0, 0.0), (0.0, 11.0), (20.0, 11.0)]
    janela.pilha_desfazer.undo()
    assert len(ed.pilares) == n
    janela.registro.executar("colocar.pilar.janela")
    assert planta.comando == "pilares_janela"
    planta.ponto_escolhido((15.0, -1.0))
    planta.ponto_escolhido((25.0, 12.0))
    assert [(p.x, p.y) for p in ed.pilares[n:]] == [(20.0, 0.0), (20.0, 11.0)]
    assert planta.comando is None


def test_secoes_por_planta(janela_planta):  # noqa: F811
    janela, _planta, ed, _tipo = janela_planta
    p1 = ed.pilares[0]
    terreo = _pav(ed, "Térreo")
    vistos = []

    def responder(nome, linhas):
        vistos.extend(linhas)
        return {terreo.id: (0.25, 0.50)}
    janela.comandos_modelador.pedir_secoes = responder
    janela._selecionar_do_3d(frozenset({p1.id}))
    janela.registro.executar("pilares.secoes_por_planta")
    assert [l[1] for l in vistos] == ["Térreo", "Tipo", "Cobertura"]      # D-590: planta a que cada lance chega
    lance = next(l for l in p1.lances if l.pavimento_id == terreo.id)
    assert (lance.b, lance.h) == (0.25, 0.50)
    assert [(l.b, l.h) for l in p1.lances if l.pavimento_id != terreo.id] == [(0.2, 0.4), (0.2, 0.4)]
    janela.pilha_desfazer.undo()
    lance = next(l for l in p1.lances if l.pavimento_id == terreo.id)
    assert (lance.b, lance.h) == (0.2, 0.4)


def test_vinculos_abre_o_grupo_da_grelha(janela_planta):  # noqa: F811
    janela, *_ = janela_planta
    janela._selecionar_do_3d(frozenset({janela.projeto.edificios[0].pilares[0].id}))
    assert janela.registro.executar("pilares.vinculos") is not False
    grupos = janela.inspector.grupos
    assert grupos["Grelha"].botao.isChecked() and grupos["Pórtico"].botao.isChecked()
    assert not grupos["Seção"].botao.isChecked()


def test_interferencia_de_pilares():
    """Pilar 20 × 40 centrado em (0,1; 0): x de 0 a 0,2 sobre o P1 (x de −0,1 a 0,1, y de −0,2 a 0,2). Área comum
    0,1 × 0,4 = 0,04 m² = 400 cm² em cada planta em que os dois aparecem."""
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    assert cq.interferencias_de_pilares(ed) == []
    pilares_em(ed, (0.1, 0.0))
    achadas = cq.interferencias_de_pilares(ed)
    assert {"Térreo", "Tipo"} <= {i.pavimento for i in achadas}
    assert all({i.a_nome, i.b_nome} == {"P1", ed.pilares[-1].nome} for i in achadas)
    assert all(i.area == pytest.approx(0.04) for i in achadas)


def test_inserir_estaca_e_fixar_cota_do_bloco(janela_planta):  # noqa: F811
    """Critérios padrão: espaçamento mínimo 3 × D = 0,90 m entre eixos e eixo a D/2 + 15 cm = 0,30 m da borda.
    - (30; 30,6) → local (0; 0,6): a 0,2 m da borda de cima (v = 0,8) < 0,30: a cabeça sai do bloco, recusa.
    - (30; 30) → local (0; 0): a 0,9 m de E1 e de E2 (= 0,90) e a 0,8 m das bordas: entra E3.
    - (30,45; 30) → local (0,45; 0): a 0,45 m de E3 < 0,90: recusa.
    Cota: base em −2,00 → topo −2,00 + 0,60 = −1,40 → desnível = −1,00 − (−1,40) = 0,40 m."""
    janela, planta, ed, _tipo = janela_planta
    fund, b = _bloco(ed)
    with pytest.raises(cm.ComandoRecusado, match="sai do bloco"):
        cmd.inserir_estaca(ed, b.id, (30.0, 30.6))
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(fund.id))
    janela.registro.executar("fundacoes.estacas")
    assert planta.comando == "estaca"
    planta.ponto_escolhido((30.0, 30.0))
    assert [(x.id, x.x, x.y, x.diametro) for x in b.estacas][-1] == ("E3", pytest.approx(0.0), pytest.approx(0.0), 0.30)
    assert b.arranjo == ""
    with pytest.raises(cm.ComandoRecusado, match="espaçamento"):
        cmd.inserir_estaca(ed, b.id, (30.45, 30.0))
    with pytest.raises(cm.ComandoRecusado, match="fora"):
        cmd.inserir_estaca(ed, b.id, (35.0, 35.0))
    janela.comandos_modelador.pedir_cota_fundacao = lambda: ("base", -2.0)
    janela._selecionar_do_3d(frozenset({b.id}))
    janela.registro.executar("fundacoes.cota")
    assert b.desnivel_topo == pytest.approx(0.40)
    dif = cmd.fixar_cota_fundacao(ed, [b.id], -1.2, "topo")
    assert dif.alterados[0].depois.desnivel_topo == pytest.approx(0.20)


def test_importar_sapata_do_sapatacalc(janela_planta, tmp_path):  # noqa: F811
    """Projeto «Centrada» do SapataCalc (examples/Centrada.json, resumido): B = 2,0, L = 3,0, h = 0,9, h0 vazio, sob o
    P1 (20 × 40 centrado em (0; 0), nasce na Fundação). Base 2 × 3 centrada no pilar: contorno local (−1; −1,5),
    (1; −1,5), (1; 1,5), (−1; 1,5); «Retangular» no SapataCalc é a sapata reta, h0 = h = 0,9; σadm 200 kPa; Df 1,5 m;
    cobrimento 4 cm; fck 30. A mesma como «Trapezoidal» (chanfrada) com h0 = 0,40 e folga 5 cm: altura da borda 0,40 e
    folga 0,05. O pilar em x = 0,30 do centro da sapata (excêntrica): recusa."""
    import json
    janela, _planta, ed, _tipo = janela_planta
    dados = {"schema_version": 4, "name": "Exemplo — Centrada",
             "footing": {"B": 2.0, "L": 3.0, "h": 0.9, "cover": 0.04, "depth": 1.5, "shape": "Retangular", "h0": None},
             "columns": [{"id": "P1", "shape": "Retangular", "x": 0.0, "y": 0.0, "width": 0.4, "depth": 0.4}],
             "soil": {"limit": 200.0, "mode": "Admissível"}, "materials": {"fck": 30.0}}
    arquivo = tmp_path / "Centrada.json"
    arquivo.write_text(json.dumps(dados), encoding="utf-8")
    janela.comandos_modelador.pedir_arquivo_importacao = lambda: str(arquivo)
    assert janela.registro.executar("fundacoes.importar") is not False
    fund = _pav(ed, "Fundação")
    s = fund.sapatas[-1]
    assert s.pilares == [ed.pilares[0].id]
    assert [tuple(map(lambda v: round(v, 9), q)) for q in s.contorno] == [(-1.0, -1.5), (1.0, -1.5), (1.0, 1.5),
                                                                         (-1.0, 1.5)]
    assert (s.altura, s.altura_borda, s.tensao_admissivel, s.profundidade, s.cobrimento, s.fck) == (
        0.9, 0.9, 200.0, 1.5, 0.04, 30.0)
    dados["footing"].update(shape="Trapezoidal", h0=0.40, folga=0.05)
    dif = cmd.sapatas_do_sapatacalc(ed, fund.id, dados)
    chanfrada = dif.criados[0].objeto
    assert (chanfrada.altura, chanfrada.altura_borda, chanfrada.folga) == (0.9, 0.40, 0.05)
    assert [tuple(round(v, 9) for v in q) for q in chanfrada.contorno] == [(-1.0, -1.5), (1.0, -1.5), (1.0, 1.5),
                                                                           (-1.0, 1.5)]
    dados["columns"][0]["x"] = 0.30
    with pytest.raises(cm.ComandoRecusado, match="fora do centro"):
        cmd.sapatas_do_sapatacalc(ed, fund.id, dados)
    dados["columns"][0]["x"] = 0.0
    dados["columns"][0]["id"] = "P99"
    with pytest.raises(cm.ComandoRecusado, match="P99"):
        cmd.sapatas_do_sapatacalc(ed, fund.id, dados)


def test_estaca_broca_pelo_clique_sobre_a_viga(janela_planta):  # noqa: F811
    """BR.2: Fundações › Estaca broca, clique a 3 cm do eixo de uma baldrame 14/30 do Térreo (cota 0,00), em y = 50.
    A janela pede ø25 e 2,00 m: fundo da viga −0,30 → ponta −2,30 → rebaixo = 1,30 m abaixo da Fundação (−1,00)."""
    from estructo.fundacoes.estacas import broca
    from estructo.modelo.elementos import Viga
    janela, planta, ed, _tipo = janela_planta
    terreo, fund = _pav(ed, "Térreo"), _pav(ed, "Fundação")
    terreo.vigas.append(Viga("VB1", b=0.14, h=0.30, pontos=[(40.0, 50.0), (46.0, 50.0)]))
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(terreo.id))
    janela.comandos_modelador.pedir_broca = lambda: (0.25, 2.0)
    n = len(ed.pilares)
    janela.registro.executar("fundacoes.estaca_broca")
    assert planta.comando == "broca"
    planta.ponto_escolhido((43.0, 50.03))
    assert len(ed.pilares) == n + 1
    p = ed.pilares[-1]
    assert p.estaca_broca and (p.x, p.y) == (pytest.approx(43.0), pytest.approx(50.0))
    assert (p.nasce_pavimento_id, p.morre_pavimento_id) == (fund.id, terreo.id)
    assert p.rebaixo_base == pytest.approx(1.30)
    assert broca.comprimento(ed, p)[0] == pytest.approx(2.0)
    janela.pilha_desfazer.undo()
    assert len(ed.pilares) == n
