"""P.6h9: janela de análise da cortina de estacas (pedido do Eng. Rodrigo, 28/11/2026: «uma janela de análise exclusiva
para a cortina de estacas, mostrando diagramas de empuxo, diagrama de esforços, etc. No estilo do pórtico espacial, mas
que mostre somente a cortina»).

A janela não calcula: mostra os diagramas que o motor do MuroCalc devolve por fase. Oráculos:
- os números do caso C12 (atirantada e travada pelas lajes), iguais aos do MuroCalc com a aba Fases editada
  (`tools/comparar_cortina_murocalc.py`, P.6h8b): Mk = 73,940 kN·m e Vk = 74,539 kN por estaca na fase final, e o
  deslocamento do topo 15,80 mm (envoltória das fases, D-663); a cena tem de reproduzi-los como extremos dos diagramas;
- geometria, à mão: trecho de (0; 0) a (6; 0), solo contido à direita do sentido (y < 0 é o escavado, n = (0; −1));
  11 estacas a s = 0,60 m, do x = 0 ao x = 6; o diagrama do meio fica em x = 3; a base de cada estação na cota topo − z;
- unidades da tela (perfil TQS): 1 tf = 9,80665 kN; a reação da laje do Subsolo 01 (z = 3,00) é a do motor, 68,194 kN/m
  = 6,95 tf/m.
"""
import math

import pytest

from estructo.fundacoes.cortinas import dimensionamento as dc
from estructo.fundacoes.cortinas import visualizador as vc

from tests.test_cortina_p6h8 import _caso_com_lajes
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture: Tipo do exemplo)

FINAL = "Travada pelas lajes"


@pytest.fixture(scope="module")
def caso():
    proj, ed, c = _caso_com_lajes()
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.erro is None, r.erro
    return proj, ed, c, r


def test_esforcos_da_fase_final_sao_os_do_motor(caso):
    _p, _e, c, r = caso
    m = vc.cena(c, r, 0.0, "M", FINAL)
    assert m.minimo == pytest.approx(-73.94022415359444, rel=1e-9)
    v = vc.cena(c, r, 0.0, "V", FINAL)
    assert v.minimo == pytest.approx(-74.53884660416469, rel=1e-9)
    assert list(m.diagramas) == ["T1:1:M"]


def test_envoltoria_das_fases(caso):
    """Máximo e mínimo, cota a cota, entre as seis fases: o mínimo do M é o da final e o máximo é o maior positivo
    de todas as fases (lido de cada fase do motor); o deslocamento máximo é o δ do topo do resumo (15,80 mm)."""
    _p, _e, c, r = caso
    t = r.trechos[0]
    env = vc.cena(c, r, 0.0, "M", vc.ENVOLTORIA)
    assert set(env.diagramas) == {"T1:1:M máx.", "T1:1:M mín."}
    por_fase = [vc.curvas(t, f, "M")["M"] for f in vc.nomes_das_fases(t)]
    assert env.maximo == pytest.approx(max(v for p in por_fase for _z, v in p), rel=1e-12)
    assert env.minimo == pytest.approx(min(v for p in por_fase for _z, v in p), rel=1e-12)
    d = vc.cena(c, r, 0.0, "D", vc.ENVOLTORIA)
    assert d.maximo == pytest.approx(0.01580210442614359, rel=1e-9)


def test_geometria_dos_diagramas(caso):
    """Meio do trecho em x = 3; base na cota topo − z; M cresce para n = (0; −1) (escavado) e o empuxo para −n:
    o ativo (positivo) do lado contido, o passivo (negativo no motor) do lado escavado."""
    _p, _e, c, r = caso
    m = vc.cena(c, r, 0.0, "M", FINAL)
    d = m.diagramas["T1:1:M"]
    assert all(p.base[0] == pytest.approx(3.0) and p.base[1] == pytest.approx(0.0) for p in d.pontos)
    assert all(p.base[2] == pytest.approx(-p.t) for p in d.pontos)
    assert d.pontos[0].direcao == pytest.approx((0.0, -1.0, 0.0))
    e = vc.cena(c, r, 0.0, "E", FINAL)
    ativo, passivo = e.diagramas["T1:1:ativo"], e.diagramas["T1:1:passivo"]
    assert ativo.pontos[0].direcao == pytest.approx((0.0, 1.0, 0.0))
    topo_ativo = ativo.desenho(1.0)[-1]
    assert topo_ativo[1] > 0.0                                   # lado contido (y > 0)
    pico = min(passivo.pontos, key=lambda p: p.valor)
    assert pico.valor < 0.0 and pico.base[1] + pico.valor * pico.direcao[1] < 0.0       # lado escavado


def test_todas_as_estacas(caso):
    _p, _e, c, r = caso
    m = vc.cena(c, r, 0.0, "M", FINAL, em_todas_as_estacas=True)
    xs = sorted(d.pontos[0].base[0] for d in m.diagramas.values())
    assert len(xs) == 11 and xs[0] == pytest.approx(0.0) and xs[-1] == pytest.approx(6.0)
    assert xs[1] - xs[0] == pytest.approx(0.6)


def test_apoios_da_fase_final(caso):
    _p, _e, c, r = caso
    aps = vc.apoios(c, r, 0.0, FINAL)
    assert [(a.tipo, a.z, a.linha) for a in aps] == [("laje", 0.0, None), ("laje", 3.0, None), ("laje", 6.0, None),
                                                    ("tirante", 5.0, 2)]
    final = [f for f in r.trechos[0].analise["fases"] if f["fase"]["nome"] == FINAL][0]
    assert [a.Rk_m for a in aps] == [x["Rk_m"] for x in final["analise"]["resumo"]["reacoes"]]
    assert vc.apoios(c, r, 0.0, "1: escavação até 2,50 m") == []


def test_janela_de_analise(qtbot, caso):
    from estructo_ui.janelas.analise_cortina import JanelaAnaliseCortina
    proj, ed, c, r = caso
    j = JanelaAnaliseCortina(proj, ed, c, 0.0, r)
    qtbot.addWidget(j)
    fases = [j.fase.itemText(i) for i in range(j.fase.count())]
    assert fases == vc.nomes_das_fases(r.trechos[0]) + [vc.ENVOLTORIA]
    assert j.fase_atual() == FINAL
    assert j.grandeza == "M" and j.cena.minimo == pytest.approx(-73.94022415359444)
    # a legenda e a tabela na unidade da tela (tf·m)
    assert j.atores_diagramas["legenda"][0].GetTitle() == "Mk/estaca (tf·m)"
    assert j.tabela_apoios.rowCount() == 4
    assert j.tabela_apoios.item(1, 0).text() == "laje" and j.tabela_apoios.item(1, 2).text() == "6,95"
    assert j.tabela_apoios.item(3, 0).text() == "tirante T2"
    j.botoes["res_E"].defaultAction().setChecked(True)
    assert j.grandeza == "E" and set(j.cena.diagramas) == {"T1:1:ativo", "T1:1:passivo"}
    j.fase.setCurrentIndex(0)
    assert j.tabela_apoios.rowCount() == 0 and "nenhum" in j.titulo_apoios.text()
    j.botoes["estacas"].defaultAction().setChecked(True)
    assert len(j.cena.diagramas) == 22


def test_janela_calcula_fora_da_linha_da_interface(qtbot, caso):
    from estructo_ui.janelas.analise_cortina import JanelaAnaliseCortina
    proj, ed, c, _r = caso
    j = JanelaAnaliseCortina(proj, ed, c, 0.0)
    qtbot.addWidget(j)
    assert j._calculo is not None
    qtbot.waitUntil(lambda: j.resultado is not None, timeout=60000)
    assert j.cena is not None and j.cena.minimo == pytest.approx(-73.94022415359444)


def test_painel_da_cortina_abre_a_analise(janela_planta, monkeypatch):
    from estructo.modelo import comandos as cmd
    from estructo.modelo import cortinas as ct
    from estructo_ui.janelas import analise_cortina as jac
    from estructo_ui.janelas import elementos as jel
    janela, _planta, ed, tipo = janela_planta
    c1 = ct.CortinaEstacas(nome="CE1", pontos=[(30.0, 40.0), (40.0, 40.0)], altura_escavacao=4.0)
    assert janela._executar_dominio(cmd.criar(ed, c1, tipo.id))
    janela._ao_clicar_no_3d(c1.id, False)
    botao = janela.inspector.findChild(object, f"acao_resumo_analise_{jel.ACAO_ANALISE_CORTINA}")
    assert botao is not None and botao.text() == "Análise…"
    abertas = []
    monkeypatch.setattr(jac.JanelaAnaliseCortina, "show", lambda self: abertas.append(self))
    botao.click()
    assert len(abertas) == 1 and abertas[0].cortina is tipo.cortinas[0]
    abertas[0].close()
