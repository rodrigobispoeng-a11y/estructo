"""P.6h6: cortina com as camadas da sondagem do modelo (D-600 hipótese 3; decisões do Eng. Rodrigo em D-683).

Oráculos:
- correlações, à mão (furo SP-01: 0–4 m areia N 6/8/10/5 → média ponderada dos metros [1,2), [2,3), [3,4) e [0,1)
  sem leitura: (6 + 8 + 10)/3 = 8; 4–7 m argila; 7–21 m areia N 20):
  areia N 8 = «pouco compacta» (Godoy, 1972: N ≤ 8) → γ 18, γsat 19; φ' = √(20·8) + 15 = 27,649 → 27,6°;
  E = α·K·N = 3 · 0,90 · 8 = 21,6 MPa (Teixeira & Godoy, 1996);
  areia N 20 = «compacta» (N ≤ 40) → γ 20, γsat 21; φ' = √400 + 15 = 35,0°; E = 3 · 0,90 · 20 = 54 MPa;
  argila: sem φ' drenado → o empuxo da cortina (γ 18, γsat 20 do critério, φ' 30°, c' 0), decisão D-683 (1);
- NA: profundidade 3,00 m no furo com a boca na cota 0 → cota −3,00 (D-683, 3);
- ficha, esforços, deslocamento e armadura: a mesma cortina no MuroCalc (commit c02aea7) com o laudo aplicado pela
  importação do próprio app (`sondagem_projeto.propor`/`aplicar`, item 8.57), argila com os valores do empuxo
  digitados, pelo `tools/comparar_cortina_murocalc.py` (caso C9, 27/11/2026); números do app, sem ajuste; o
  deslocamento com a tolerância da D-663.
"""
import math

import pytest

from estructo.fundacoes.cortinas import dimensionamento as dc
from estructo.fundacoes.cortinas import sondagem as cs
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import cortinas as ct
from estructo.modelo.sondagens import CamadaSolo, Sondagem

NSPT = [(1, 6), (2, 8), (3, 10), (4, 5), (5, 5), (6, 5)] + [(z, 20) for z in range(7, 21)]
CAMADAS = [CamadaSolo(0.0, 4.0, "AREIA FINA", "Areia"), CamadaSolo(4.0, 7.0, "ARGILA MOLE", "Argila"),
           CamadaSolo(7.0, 21.0, "AREIA COMPACTA", "Areia")]


def _furo(nome="SP-01", x=3.0, y=2.0, **k):
    d = dict(nome=nome, id=nome, x=x, y=y, nspt=list(NSPT), camadas=[CamadaSolo(c.topo, c.base, c.descricao, c.tipo)
                                                                      for c in CAMADAS], nivel_agua=3.0)
    d.update(k)
    return Sondagem(**d)


def _caso(furos=(), **k):
    ed = Edificio("Cortina", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação")])
    proj = Projeto(edificios=[ed])
    d = dict(nome="CE1", id="CE1", pontos=[(0.0, 0.0), (6.0, 0.0)], tipologia="Justaposta", diametro=0.60,
             espacamento=0.60, altura_escavacao=4.0, gama=18.0, phi=math.radians(30.0), coesao=0.0, sobrecarga=10.0,
             metodo="Rankine", integrado=False, gama_sat=20.0,
             largura_viga=ct.largura_viga_inicial(0.60, None))
    d.update(k)
    c = ct.CortinaEstacas(**d)
    ed.pavimentos[0].cortinas.append(c)
    ed.pavimentos[0].sondagens.extend(furos)
    return proj, ed, c


def test_camadas_pelas_correlacoes_e_argila_pelo_empuxo():
    proj, ed, c = _caso([_furo()])
    s = dc.solo_da_cortina(ed, c, proj)
    assert s.furo == "SP-01"
    por_nome = {x["name"]: x for x in s.solos}
    areia8, argila, areia20 = (por_nome[n] for n in ("Areia (N 8)", "Argila (N 5)", "Areia (N 20)"))
    assert (areia8["gamma"], areia8["gamma_sat"], areia8["c"]) == (18.0, 19.0, 0.0)
    assert areia8["phi"] == pytest.approx(round(math.sqrt(160.0) + 15.0, 1)) == pytest.approx(27.6)
    assert areia8["E"] == pytest.approx(3 * 0.90 * 8)
    assert (areia20["gamma"], areia20["gamma_sat"], areia20["phi"], areia20["E"]) == (20.0, 21.0, 35.0, 54.0)
    assert argila["gamma"] == 18.0 and argila["gamma_sat"] == 20.0 and argila["c"] == 0.0
    assert argila["phi"] == pytest.approx(30.0) and "E" not in argila
    assert s.perfil == [dict(ate=4.0, solo="Areia (N 8)"), dict(ate=7.0, solo="Argila (N 5)"),
                        dict(ate=None, solo="Areia (N 20)")]
    assert s.na_contido == pytest.approx(-3.0)
    assert any("Argila" in a and "D-683" in a for a in s.avisos)


def test_pelo_modelo_igual_ao_murocalc_com_o_laudo():
    proj, ed, c = _caso([_furo()])
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.erro is None, r.erro
    t = r.trechos[0]
    res = t.analise["resumo"]
    assert t.n_estacas == 11
    assert t.ficha == pytest.approx(6.665645468467847, rel=1e-9)
    assert t.Md == pytest.approx(251.47813406735003, rel=1e-9)
    assert t.Vd == pytest.approx(201.42888945929582, rel=1e-9)
    assert res["deslocamento"]["delta"] == pytest.approx(0.06519293470111115, rel=1e-4)   # D-663
    a = t.armadura
    assert (a["n"], a["diameter"], a["espiral"]["diameter"], a["espiral"]["passo"]) == (23, 12.5, 8.0, 0.10)
    assert any("SP-01" in h and "Godoy" in h for h in r.hipoteses)
    camadas = r.projeto_app["segments"][0]["soil"]["layers"]
    assert [k["name"] for k in camadas] == ["Areia (N 8)", "Argila (N 5)", "Areia (N 20)"]


def test_sem_sondagem_fica_o_solo_homogeneo():
    proj, ed, c = _caso()
    assert dc.solo_da_cortina(ed, c, proj) is None
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.erro is None and r.hipoteses == dc.HIPOTESES
    assert r.projeto_app["segments"][0]["soil"]["layers"] == []


def test_furo_mais_proximo_da_linha_e_escolha_no_painel():
    perto, longe = _furo("SP-02", x=10.0, y=1.0), _furo("SP-01", x=3.0, y=5.0)
    # SP-02 fica a √((10−6)² + 1²) = 4,12 m da ponta da linha; SP-01 a 5,00 m do meio dela
    assert cs.distancia_ao_eixo(perto, [(0, 0), (6, 0)]) == pytest.approx(math.hypot(4.0, 1.0))
    proj, ed, c = _caso([longe, perto])
    assert dc.solo_da_cortina(ed, c, proj).furo == "SP-02"
    c.sondagem = "SP-01"
    assert dc.solo_da_cortina(ed, c, proj).furo == "SP-01"
    c.sondagem = "SP-99"
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.erro is not None and "não existe" in r.erro


def test_nivel_dagua_cortina_furo_seco_e_sem_na():
    proj, ed, c = _caso([_furo()], nivel_agua=-2.0)
    assert dc.solo_da_cortina(ed, c, proj).na_contido == pytest.approx(-2.0)       # o da cortina manda
    proj, ed, c = _caso([_furo(nivel_agua=None, seco=True)])
    assert dc.solo_da_cortina(ed, c, proj).na_contido is None
    proj, ed, c = _caso([_furo(nivel_agua=None, seco=False)])
    s = dc.solo_da_cortina(ed, c, proj)
    assert s.na_contido == pytest.approx(0.0)                                      # na superfície (D-11 do app)
    assert any("não tem NA" in a for a in s.avisos)


def test_topo_abaixo_da_boca_corta_o_furo():
    """Topo da viga 1,50 m abaixo da planta (dfs): o perfil começa a 1,50 m no furo; a areia 0–4 m vira 0–2,5 m."""
    proj, ed, c = _caso([_furo()], dfs=1.5)
    s = dc.solo_da_cortina(ed, c, proj)
    assert s.perfil[0]["ate"] == pytest.approx(2.5) and s.perfil[1]["ate"] == pytest.approx(5.5)
    # N médio de 1,5 a 4,0: [1,5–2) N 6 × 0,5; [2,3) N 8; [3,4) N 10 → (3 + 8 + 10)/2,5 = 8,4 → γ 18 (N ≤ 8 pelo
    # arredondado 8)
    assert s.perfil[0]["solo"] == "Areia (N 8,4)"
    assert s.na_contido == pytest.approx(-3.0)


def test_validacao_do_campo_sondagem():
    c = ct.CortinaEstacas(nome="CE1", pontos=[(0, 0), (6, 0)], sondagem="")
    assert any(p.caminho.endswith(".sondagem") for p in ct.validar_cortina(c, "c"))


# --- tela -----------------------------------------------------------------------------------------------------------
from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo)


def test_painel_mostra_e_troca_a_sondagem(janela_planta):
    """O painel mostra o furo («a mais próxima»); «Escolher a sondagem…» grava o id pelo domínio (uma ação no Ctrl+Z)."""
    from estructo.modelo import comandos as cmd
    janela, planta, ed, tipo = janela_planta
    c1 = ct.CortinaEstacas(nome="CE1", pontos=[(30.0, 40.0), (40.0, 40.0)])
    assert janela._executar_dominio(cmd.criar(ed, c1, tipo.id))
    janela._ao_clicar_no_3d(c1.id, False)
    assert janela.inspector.objetos[0].get("sondagem_furo") == "Nenhuma (solo homogêneo do empuxo)"
    for s in (_furo("SP-01", x=35.0, y=42.0), _furo("SP-02", x=35.0, y=45.0)):
        assert janela._executar_dominio(cmd.criar(ed, s, tipo.id))
    janela._ao_clicar_no_3d(c1.id, False)
    o = janela.inspector.objetos[0]
    assert o.get("sondagem_furo") == "SP-01 (a mais próxima)"
    janela.escolher_sondagem_cortina(o, "SP-02 (5,00 m da linha)")
    assert tipo.cortinas[0].sondagem == "SP-02"
    assert janela.inspector.objetos[0].get("sondagem_furo") == "SP-02 (escolhida)"
    janela.pilha_desfazer.undo()
    assert tipo.cortinas[0].sondagem is None
