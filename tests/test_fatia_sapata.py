"""Fatia de sapatas (19/11/2026): sapata isolada sob o pilar, do pórtico ao detalhe e à emissão.

Caso: o da fatia 2 de pilares (`test_fatia_pilar_2.caso`): P1 e P2 50 × 20, dois lances de 3,00 m, cada um sobre uma
sapata 1,20 × 1,20 reta, h = 0,60 m; V1 no Térreo e na Cobertura com 30 kN/m permanentes, sem peso próprio. Aqui as
sapatas ganham Df = 0,60 m (apoio no nível da base: sem reaterro) e σadm = 200 kPa. C30, CA-50, CAA II.

Oráculos à mão (sem o código):
- carga característica no pé do pilar (CAR1 = G): cada nível entrega qL/2 = 30·5/2 = 75 kN; duas vigas: 150 kN; peso
  próprio dos dois lances 25·0,50·0,20·3,00·2 = 15 kN → Nk = 165 kN; na ELU1 (1,4·G) Nd = 231 kN;
- peso próprio da sapata: 25·1,20·1,20·0,60 = 21,6 kN; reaterro: Df·A − V = 0,60·1,44 − 0,864 = 0;
- momento no fundo da sapata: a ação do pilar (My, Vx) no topo da sapata, a h = 0,60 m do fundo: My,fundo = My + h·Vx
  (r × F com r = (0; 0; h) e F = (Vx; 0; 0));
- pressão de borda (contato rígido, e = M/N ≤ B/6, NBR 6122:2022, 7.6.2): σmáx = N/A·(1 + 6·e/B);
- armadura de flexão: o momento é pequeno e governa o mínimo da NBR 6118:2023, 17.3.5.2.1 (Tabela 17.3, C30 e CA-50:
  ρmín = 0,150 %) sobre b·h na largura toda (Bastos, 2019, a leitura do SapataCalc): As,mín = 0,0015·120·60 =
  10,80 cm² por direção; com ø12,5 (1,227 cm²): 10,80/1,227 = 8,8 → 9 barras (11,04 cm²); espaçamento
  (B − 2·c − ø)/(n − 1) = (1,20 − 2·0,03 − 0,0125)/8 = 0,1409 m.
"""
from __future__ import annotations

import math

import pytest

from test_fatia_pilar_2 import caso

# D-2238: oráculos com a carga da viga inteira no trecho deformável (padrão anterior)
pytestmark = pytest.mark.usefixtures("carga_viga_no_rigido_antes_d2238")

B_SAP, H_SAP, DF, SIGMA_ADM = 1.20, 0.60, 0.60, 200.0
GAMA_C = 25.0
NK = 2 * 30.0 * 5.0 / 2 + 25.0 * 0.50 * 0.20 * 3.0 * 2      # 165 kN
PP_SAPATA = GAMA_C * B_SAP * B_SAP * H_SAP                   # 21,6 kN
C_SOLO = 0.03
AS_MIN = 0.0015 * 120 * 60                                   # cm²
A_125 = math.pi * 1.25 ** 2 / 4


def _caso():
    proj, ed = caso()
    for s in ed.pavimentos[0].sapatas:
        s.profundidade = DF
        s.tensao_admissivel = SIGMA_ADM
    return proj, ed


@pytest.fixture(scope="module")
def processado():
    from estructo.fundacoes.sapatas import processamento as ps
    proj, ed = _caso()
    return proj, ed, ps.processar(proj, ed)


def test_cargas_do_portico_na_sapata(processado):
    _proj, ed, proc = processado
    assert sorted(s.nome for s in proc.ordenadas()) == ["S1", "S2"]
    s1 = proc.ordenadas()[0]
    car = next(c for c in s1.combinacoes if c.nome == "CAR1")
    elu = next(c for c in s1.combinacoes if c.nome == "ELU1")
    (e,) = car.esforcos.values()
    assert e.N == pytest.approx(NK, abs=1e-6)
    assert next(iter(elu.esforcos.values())).N == pytest.approx(1.4 * NK, abs=1e-6)
    assert elu.fator_peso_proprio == pytest.approx(1.4)


def test_pressao_no_solo_contra_a_conta_a_mao(processado):
    _proj, ed, proc = processado
    s1 = proc.ordenadas()[0]
    car = next(r for r in s1.resultado.solo if r.combinacao.nome == "CAR1")
    (e,) = car.combinacao.esforcos.values()
    n = NK + PP_SAPATA
    m = e.My + H_SAP * e.Vx                    # no fundo da sapata
    assert car.resultante.N == pytest.approx(n, abs=1e-6)
    assert car.resultante.My == pytest.approx(m, abs=1e-6)
    ecc = abs(m) / n
    assert ecc <= B_SAP / 6
    sigma = n / B_SAP ** 2 * (1 + 6 * ecc / B_SAP)
    area, pressao = car.verificacoes
    assert pressao.valor == pytest.approx(sigma, rel=1e-6)
    assert pressao.limite == SIGMA_ADM and pressao.atende is True
    assert s1.resultado.solo_atende is True


def test_armadura_minima_e_arranjo_contra_a_conta_a_mao(processado):
    _proj, _ed, proc = processado
    s1 = proc.ordenadas()[0]
    env = s1.armadura
    assert env is not None and not env["falhas"]
    n = math.ceil(AS_MIN / A_125)
    assert n == 9 and n * A_125 >= AS_MIN > (n - 1) * A_125
    for k in ("inferior_x", "inferior_y"):
        m = env["malhas"][k]
        assert (m.phi, m.n) == (12.5, n)
        assert m.s == pytest.approx((B_SAP - 2 * C_SOLO - 0.0125) / (n - 1), abs=1e-9)
    assert s1.resultado.flexao_atende is True and s1.resultado.puncao_atende is True
    assert s1.ok


def test_tabela_de_resultados(processado):
    from estructo.fundacoes.sapatas import processamento as ps
    _proj, ed, proc = processado
    (l1, l2) = ps.linhas(ed, proc)
    assert l1[:3] == ("S1", "P1", "120 × 120 × 60")
    assert l1[5] == l1[6] == "9 ø12,5 c/14,1"
    assert l1[4].endswith("/ 200") and l1[-1] == "OK"


def test_janela_de_resultados(processado, qtbot):
    from estructo_ui.janelas.resultados_sapatas import JanelaResultadosSapatas
    _proj, ed, proc = processado
    j = JanelaResultadosSapatas(proc, ed)
    qtbot.addWidget(j)
    assert j.tabela.rowCount() == 2
    assert j.lista.count() > 0 and any("Punção" in j.lista.item(i).text() for i in range(j.lista.count()))


def test_fluxo_detalhar_verificar_emitir(processado, tmp_path):
    import ezdxf

    from estructo.aplicacoes import detalhar as dt
    from estructo.desenho import arvore_detalhes as ad
    from estructo.desenho import emitir as emt
    from estructo.desenho import verificacao as vf
    from estructo.modelo import comandos as cmd
    from estructo.modelo import emissao as em
    proj, ed, proc = processado
    hist = cmd.Historico(proj)
    res = dt.detalhar(proj, ed, ("sapatas",), sapatas=proc)
    assert sorted(res.novos) == ["S1", "S2"], res.resumo()
    assert not res.avisos, res.avisos
    hist.executar(res.diferenca)
    docs = [d for d in ed.documentos if d.tipo == "armadura_fundacao"]
    assert len(docs) == 2
    for d in docs:
        hist.executar(vf.verificar(ed, d.id))
    folha = em.Folha("Det. arm. sapatas", "Armação de sapatas", "A1", "")
    ed.folhas.append(folha)
    r = ad.puxar_com_continuacao(ed, folha.id, [d.id for d in docs], max_folhas=2)
    assert not r.nao_couberam
    hist.executar(r.diferenca)
    em.salvar_folha(folha)
    saida = emt.emitir(proj, ed, [folha.id], tmp_path, "19/11/2026")
    assert saida.folhas[0].status == em.EMITIDA
    dxf = next(p for p in saida.arquivos if p.lower().endswith(".dxf"))
    textos = [e.dxf.text for b in ezdxf.readfile(dxf).blocks for e in b.query("TEXT")]
    assert any("12.5" in t or "12,5" in t for t in textos)


def test_sem_processamento_sai_a_armadura_de_partida():
    from estructo.aplicacoes import detalhar as dt
    proj, ed = _caso()
    docs, avisos = dt.gerar(proj, ed, ("sapatas",))
    assert sorted(d.nome for d in docs) == ["S1", "S2"] and not avisos


def test_sapatas_em_paralelo_dao_o_mesmo_resultado(processado):
    """PG.4 (28/11/2026): as isoladas em processos de trabalho dão o mesmo resultado do serial (mesma chamada), comparado
    pela igualdade e pelo repr de cada resultado (o repr de float é exato: volta ao mesmo float)."""
    from estructo.fundacoes.sapatas import processamento as ps
    proj, ed, serial = processado
    paralelo = ps.processar(proj, ed, processos=2)
    assert len(serial.sapatas) == 2 and serial.sapatas.keys() == paralelo.sapatas.keys()
    for sid, item in serial.sapatas.items():
        outro = paralelo.sapatas[sid]
        assert item.resultado is not None
        assert outro.resultado == item.resultado and repr(outro.resultado) == repr(item.resultado)
    assert paralelo.avisos == serial.avisos
