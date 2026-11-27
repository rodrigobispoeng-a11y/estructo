"""P.6i3d5b: janela "Calcular sapata" (Fundações › Calcular sapata) e o que ela usa do domínio.

Caso do P.6i3d5a (S1 2,00 × 2,00 sob o P1 40 × 40, reta h = 0,50, C25, cobrimento 5 cm). Casos característicos no
P1: G = 500 kN e Q = 214,3 kN. Combinações à mão (γg = γq = 1,4, NBR 8681; ψ0 do Q = 0,5):
- ELU com G e Q desfavoráveis: N = 1,4·500 + 1,4·214,3 = 1000,02 kN, peso próprio com 1,4;
- ELU só das permanentes favoráveis: N = 1,0·500 = 500 kN, peso próprio com 1,0;
- característica: N = 500 + 214,3 = 714,3 kN, peso próprio com 1,0, sem vento principal.
Com vento 0° (Vx = 10) a característica com o vento de fator 1 tem o vento como ação principal (6.3.2 da NBR 6122).
Armadura: M em S1 = (1000,02/4)·2·0,86²/2 = 184,9 kN·m pede ~10,7 cm²; As,mín = 0,15 %·2·0,5 = 15 cm² governa:
20 Ø 10 por direção (P.6i3d5a).
"""
import pytest

from estructo.fundacoes.blocos import cargas as cg
from estructo.fundacoes.blocos.contrato import Esforcos
from estructo.fundacoes.sapatas import calculo as sk
from estructo.fundacoes.sapatas import cargas as sc
from tests.test_sapata_p6i3d5a import _sapata

G = cg.CasoCarga("G", cg.PERMANENTE, {"P1": Esforcos(N=500.0)})
Q = cg.CasoCarga("Q", cg.VARIAVEL, {"P1": Esforcos(N=214.3)})


def _combinacoes(casos):
    combs, _ = cg.gerar(casos, finalidades=(cg.ELU, cg.CARACTERISTICA))
    return sc.combinacoes_dos_casos(combs, casos)


def test_combinacoes_dos_casos():
    cs = _combinacoes([G, Q])
    elu = [c for c in cs if c.finalidade == "ELU"]
    car = [c for c in cs if c.finalidade == "característica"]
    cheia = max(elu, key=lambda c: c.esforcos["P1"].N)
    assert cheia.esforcos["P1"].N == pytest.approx(1000.02) and cheia.fator_peso_proprio == pytest.approx(1.4)
    fav = min(elu, key=lambda c: c.esforcos["P1"].N)
    assert fav.esforcos["P1"].N == pytest.approx(500.0) and fav.fator_peso_proprio == pytest.approx(1.0)
    cheia_car = max(car, key=lambda c: c.esforcos["P1"].N)
    assert cheia_car.esforcos["P1"].N == pytest.approx(714.3) and cheia_car.fator_peso_proprio == pytest.approx(1.0)
    assert not any(c.vento_principal for c in cs)


def test_vento_principal_na_caracteristica():
    v = cg.CasoCarga("Vento 0°", cg.VENTO, {"P1": Esforcos(Vx=10.0)}, direcao=0.0)
    cs = _combinacoes([G, Q, v])
    principais = [c for c in cs if c.vento_principal]
    assert principais and all(c.finalidade == "característica" and c.esforcos["P1"].Vx == pytest.approx(10.0)
                              for c in principais)
    assert all(not c.vento_principal for c in cs if c.finalidade == "ELU")


def test_linhas_do_resultado():
    ed, fund, s = _sapata()
    r = sk.calcular_sapata(ed, fund.id, s, _combinacoes([G, Q]), 25.0, 18.0)
    linhas = sk.linhas_do_resultado(r)
    m = [ln for ln in linhas if ln.grupo == "Flexão" and ln.item.startswith("M em S1")]
    assert max(ln.valor for ln in m) == pytest.approx(1000.02 / 4 * 2 * 0.86 ** 2 / 2)
    adotada = [ln.limite for ln in linhas if ln.item.startswith("As (x)")]
    assert max(adotada) == pytest.approx(20 * 3.14159265 * 0.010 ** 2 / 4, rel=1e-6)
    assert {ln.grupo for ln in linhas} >= {"Solo", "Flexão", "Punção"}
    area = [ln for ln in linhas if ln.grupo == "Solo" and ln.grandeza == "adimensional"]
    assert area and all(ln.valor == pytest.approx(1.0) and ln.atende is True for ln in area)   # N centrado


# --- tela ----------------------------------------------------------------------------------------------------------
@pytest.fixture
def janela(qtbot):
    from estructo.modelo import Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    ed, fund, s = _sapata()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(Projeto(edificios=[ed]))
    j._edificio_de_trabalho = lambda: ed
    return j, ed, fund, s


def test_calcular_sapata_selecionada(janela):
    """Sem sapata selecionada, avisa. Com ela: uma linha por pilar e caso, os esforços viram kN na borda (100 tf =
    980,665 kN) e Calcular mostra a armadura (13 Ø 12,5 nos dois sentidos, pelo motor do SapataCalc desde a revisão de
    23/11/2026, troca autorizada pelo Eng. Rodrigo; antes 20 Ø 10 do porte P.6i3d), o resumo e os avisos (SAP-03)."""
    j, ed, fund, s = janela
    j._selecionar_do_3d(frozenset())
    assert j.calcular_sapata_selecionada() is None
    assert "selecione uma sapata" in j.statusBar().currentMessage().lower()
    j._selecionar_do_3d(frozenset({s.id}))
    w = j.calcular_sapata_selecionada({("P1", "G"): Esforcos(N=500.0), ("P1", "Q"): Esforcos(N=214.3)})
    assert w is not None and w.tabela.rowCount() == 4 and w.resultado is not None
    assert w.resultado.armadura["x"][0].n == 13 and w.resultado.armadura["y"][0].n == 13
    assert "13 Ø 12,5" in w.armadura.text() and w.resumo.rowCount() == len(sk.linhas_do_resultado(w.resultado))
    assert any(w.avisos.item(i).text().startswith("SAP-03") for i in range(w.avisos.count()))
    assert w.gama_c == pytest.approx(25.0) and w.gama_reaterro == pytest.approx(18.0)       # critérios padrão
    i = next(k for k, (pid, _n, caso) in enumerate(w.linhas) if pid == "P1" and caso[0] == "Q")
    w.tabela.item(i, 0).setText("100")
    (q,) = [c for c in w.casos() if c.nome == "Q"]
    assert q.esforcos["P1"].N == pytest.approx(980.665)
    w.close()


def test_sigma_e_df_no_painel(janela):
    """σadm e Df no painel da sapata, pelo comando `alterar`; com σadm a janela verifica a pressão (sem SAP-03)."""
    from estructo_ui.janelas import elementos as jel
    j, ed, fund, s = janela
    chaves = {p.chave for p in jel.DESCRICAO_SAPATA.propriedades}
    assert {"tensao_admissivel", "profundidade"} <= chaves
    a = jel.AtributosSapata(s, fund, ed)
    j._aplicar_pelo_dominio([a], {"tensao_admissivel": 400.0, "profundidade": 1.5})
    assert fund.sapatas[0].tensao_admissivel == pytest.approx(400.0) and fund.sapatas[0].profundidade == 1.5
    j._selecionar_do_3d(frozenset({s.id}))
    w = j.calcular_sapata_selecionada({("P1", "G"): Esforcos(N=500.0), ("P1", "Q"): Esforcos(N=214.3)})
    textos = [w.avisos.item(i).text() for i in range(w.avisos.count())]
    assert not any(t.startswith("SAP-03") for t in textos)
    assert w.resultado.solo_atende is True          # 208,35 kPa < 400 (P.6i3d5a, mesma carga)
    w.close()


def test_solo_atende_ignora_a_pressao_das_combinacoes_de_calculo():
    """Com σadm = 400 kPa e Df = 1,50, as ELU têm pressão sem veredito (a σadm só vale na característica) e a CAR mais
    carregada dá 208,35 kPa < 400 (P.6i3d5a): o solo atende."""
    ed, fund, s = _sapata()
    s.tensao_admissivel, s.profundidade = 400.0, 1.5
    r = sk.calcular_sapata(ed, fund.id, s, _combinacoes([G, Q]), 25.0, 18.0)
    assert any(v.atende is None for x in r.solo if x.natureza == "cálculo" for v in x.verificacoes)
    assert r.solo_atende is True
