"""Q.9g4: a associada do modelo calculada pelo motor do SapataCalc (`fundacoes.sapatas.motor`).

O motor é o núcleo do SapataCalc 1.2.1 sem mudança de cálculo; os oráculos dele vieram junto (tests/sapatacalc:
Bastos 2019, CEB-70 e punção conjunta, GEO5, Westergaard…). Aqui se confere a tradução do modelo:
1. equivalência: a associada lançada no modelo dá a mesma análise que o projeto escrito à mão no formato do
   SapataCalc (o `example('Associada')` dele, sem perfil de recalques nem capacidade de carga);
2. oráculo à mão (viga de fundação, Bastos, «Sapatas de fundação», 2019, cap. 3): base 6,00 (x) × 1,50 (y),
   h = 0,80 reta, pilares 40 × 40 em x = ±2,00 com N = 900 kN (ELU, γ do peso 1,0, P = 180 kN centrado):
   q − g = 200 kPa, w = 300 kN/m; no meio, pela esquerda, 300·3·1,5 − 900·2 = −450 kN·m (tração em cima);
   As,mín da Tabela 17.3 (C25: 0,150 %) = 0,0015·1,50·0,80 = 18,0 cm², maior que o As de flexão (14,1 cm²), governa
   a malha superior em x.
"""
import pytest

from estructo.fundacoes.blocos.contrato import Esforcos
from estructo.fundacoes.sapatas import calculo as sk
from estructo.fundacoes.sapatas import cargas as sc
from estructo.fundacoes.sapatas import central as cs
from estructo.fundacoes.sapatas import motor as mt
from estructo.fundacoes.sapatas.sapatacalc.analysis import analyze
from estructo.fundacoes.sapatas.sapatacalc.project import example
from estructo.modelo import Edificio, Pavimento
from estructo.modelo import elementos as el
from estructo.modelo import sapatas as sp


def _associada(xs, dims, h, fck=25.0, cob=0.05):
    ed = Edificio("S", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    fund, tipo = ed.pavimentos
    for k, x in enumerate(xs, 1):
        p = el.Pilar(f"P{k}", id=f"P{k}", x=x, y=2.0, nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.40, 0.40
        ed.pilares.append(p)
    s = sp.sapata_sob_pilares(ed, fund.id, [f"P{k}" for k in range(1, len(xs) + 1)], "Associada", dimensoes=dims,
                              altura=h, altura_borda=h, nome="S1")
    s.cobrimento, s.fck = cob, fck
    fund.sapatas.append(s)
    return ed, fund, s


def test_equivale_ao_projeto_do_sapatacalc():
    ed, fund, s = _associada((5.0, 8.0), (6.0, 2.0), 0.6, fck=30.0, cob=0.04)
    s.profundidade = 1.5
    combs = [sc.CombinacaoSapata("C1", "característica", {"P1": Esforcos(N=300.0), "P2": Esforcos(N=300.0)}, 0.0),
             sc.CombinacaoSapata("C2", "ELU", {"P1": Esforcos(N=420.0), "P2": Esforcos(N=420.0)}, 0.0)]
    p, analise, nomes = mt.calcular(ed, fund.id, s, combs, 25.0, 18.0, 12.5)
    ref = example("Associada")
    ref.update(settlement=None, bearing=None, soil=dict(ref["soil"], limit=0.0, source=""))
    ref["footing"]["backfill_gamma"] = 18.0
    ref["materials"]["column_bar_diameter"] = None
    for a in ref["actions"]:
        a["z"] = 0.6
    esperado = analyze(ref)
    assert len(analise["results"]) == len(esperado["results"]) == 2
    for r, e in zip(analise["results"], esperado["results"]):
        assert r["case"] == e["case"]
        assert [(c["verificacao"], c["estado"]) for c in r["checks"]] == \
            [(c["verificacao"], c["estado"]) for c in e["checks"]]
        if e.get("design"):
            assert r["design"]["armaduras"] == e["design"]["armaduras"]
    assert nomes == {"P1": "P1", "P2": "P2"}


def test_associada_a_mao_pelo_motor():
    ed, fund, s = _associada((5.0, 9.0), (6.0, 1.5), 0.8)
    elu = sc.CombinacaoSapata("ELU1", "ELU", {"P1": Esforcos(N=900.0), "P2": Esforcos(N=900.0)})
    r = sk.calcular_sapata(ed, fund.id, s, [elu], gama_c=25.0, gama_reaterro=18.0)
    assert r.erro is None and r.motor is not None
    det = r.motor["analise"]["results"][0]["design"]
    sup = [x for x in det["secoes"] if x["ref"] == "corte em toda a largura (superior)" and x["eixo"] == "x"]
    assert sup and sup[0]["M"] == pytest.approx(-450.0, rel=2e-3)
    assert det["armaduras"]["superior_x"]["req"] == pytest.approx(18.0, rel=1e-9)        # cm²
    env = r.motor["envoltoria"]
    m = env["malhas"]["superior_x"]          # a bitola sobe se o espaçamento ficaria < 10 cm (SapataCalc 0.7.27)
    assert m.n * 3.141592653589793 * m.phi ** 2 / 400 >= 18.0 and env["combinacoes"]["superior_x"] == "ELU1"
    assert r.flexao_atende is True
    codigos = {a.codigo for a in cs.avisos_de_sapatas(None, ed, {s.id: r})}
    assert "SAP-10" not in codigos and "SAP-04" not in codigos
    linhas = sk.linhas_do_resultado(r)
    assert any(li.item == "Armadura superior (tração no topo)" and li.atende is True for li in linhas)


def test_envoltoria_vai_ao_detalhe():
    from estructo.aplicacoes import do_modelo as dm
    from estructo_ui.janelas.sapata import dados_iniciais
    ed, fund, s = _associada((5.0, 9.0), (6.0, 1.5), 0.8)
    elu = sc.CombinacaoSapata("ELU1", "ELU", {"P1": Esforcos(N=900.0), "P2": Esforcos(N=900.0)})
    r = sk.calcular_sapata(ed, fund.id, s, [elu], 25.0, 18.0)
    d = dm.dados_da_sapata(ed, fund.id, s, dados_iniciais(), armadura=r.motor["envoltoria"])
    assert set(d.malhas) == set(r.motor["envoltoria"]["malhas"])
    assert "superior_x" in d.malhas and d.malhas["superior_x"].n == r.motor["envoltoria"]["malhas"]["superior_x"].n
    assert d.faixas == r.motor["envoltoria"]["faixas"]


def test_pilar_poligonal_no_centroide():
    """Pilar em L (0,8 × 0,6 com abas de 0,20): A = 0,16 + 0,08 = 0,24 m²; xc = (0,16·0,4 + 0,08·0,1)/0,24 = 0,30,
    yc = (0,16·0,1 + 0,08·0,4)/0,24 = 0,20 (a caixa daria 0,40 e 0,30). O SapataCalc aplica os esforços em (x, y)."""
    secao = [(0, 0), (0.8, 0), (0.8, 0.2), (0.2, 0.2), (0.2, 0.6), (0, 0.6)]
    c = mt._coluna("P1", secao, 0.0, 0.0)
    assert c["shape"] == "Poligonal" and (c["x"], c["y"]) == pytest.approx((0.30, 0.20))
    assert [c["x"] + u for u, _v in c["vertices"]] == pytest.approx([x for x, _y in secao])
    assert [c["y"] + v for _u, v in c["vertices"]] == pytest.approx([y for _x, y in secao])


def test_sinais_dos_esforcos_iguais_aos_do_solo():
    """A resultante que o SapataCalc monta (`analysis.resultant`) é a mesma do solo do Estructo
    (`cargas.verificar_sapata`) com Hx, Hy, Mx, My e T nos dois pilares: as convenções de sinal e o z = h1 batem."""
    from estructo.fundacoes.sapatas.sapatacalc.analysis import resultant
    ed, fund, s = _associada((5.0, 9.0), (6.0, 1.5), 0.8)
    comb = sc.CombinacaoSapata("ELU1", "ELU", {"P1": Esforcos(N=900.0, Vx=30.0, Vy=-20.0, Mx=40.0, My=-60.0, T=5.0),
                                               "P2": Esforcos(N=700.0, Vx=-10.0, Vy=15.0, Mx=-25.0, My=80.0)}, 1.4)
    p, _nomes = mt.projeto(ed, fund.id, s, [comb], 25.0, 18.0, 10.0)
    f, peso = resultant(p, "ELU1")
    (solo,) = sc.verificar_sapata(ed, fund.id, s, [comb], 25.0, 18.0)
    r = solo.resultante
    assert peso == pytest.approx(r.peso_proprio)
    assert (f["N"], f["Hx"], f["Hy"], f["Mx"], f["My"]) == pytest.approx((r.N, r.Hx, r.Hy, r.Mx, r.My), abs=1e-9)


def test_envoltoria_com_falha_recusa_o_detalhe():
    from estructo.aplicacoes import do_modelo as dm
    from estructo_ui.janelas.sapata import dados_iniciais
    ed, fund, s = _associada((5.0, 9.0), (6.0, 1.5), 0.8)
    env = {"malhas": {}, "faixas": {}, "estribos": None, "falhas": ["inferior_x sem arranjo na combinação ELU1"]}
    with pytest.raises(ValueError, match="sem arranjo"):
        dm.dados_da_sapata(ed, fund.id, s, dados_iniciais(), armadura=env)


def test_janela_abre_a_associada_calculada(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    ed, fund, s = _associada((5.0, 9.0), (6.0, 1.5), 0.8)
    elu = sc.CombinacaoSapata("ELU1", "ELU", {"P1": Esforcos(N=900.0), "P2": Esforcos(N=900.0)})
    r = sk.calcular_sapata(ed, fund.id, s, [elu], 25.0, 18.0)
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j._assinatura_sapata = lambda _s: "x"
    j._fundacao_selecionada = lambda _lista: (ed, fund, s)
    j._calculos_sapata = {s.id: ("x", r)}
    assert j.armadura_calculada_da_sapata(s) is r.motor["envoltoria"]
    assert j.abrir_sapata() is not False
    assert "SapataCalc" in j._janela_sapata.windowTitle()
    j._janela_sapata.close()
