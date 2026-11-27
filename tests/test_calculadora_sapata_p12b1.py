"""P.12b1: calculadora de sapata isolada (Ferramentas › Calculadora › Sapata).

Oráculo à mão (o mesmo caso resolvido no P.6i3d3/P.6i3d5a, refeito aqui): sapata reta 2,00 × 2,00, h = 0,50, pilar
40 × 40 centrado, C25, cobrimento 5 cm, Ø 10.
- ELU com N = 1000 kN no pilar e γ = 1,4 no peso próprio (2·2·0,5·25·1,4 = 70 kN): a pressão uniforme vale
  (1000 + 70)/4 e, descontado o peso da própria sapata no balanço, sobra 1000/4 = 250 kPa para a flexão. Balanço até a
  seção S1 (0,15·a do pilar dentro da face, CEB-70): (2,00 − 0,40)/2 + 0,15·0,40 = 0,86 m.
  M em S1 = 250 · 2,00 · 0,86² / 2 = 184,9 kN·m; As,mín = 0,15 % · 200 · 50 = 15 cm² governa → 20 Ø 10.
- Punção no contorno C (face do pilar): FSd = 1000 − 250 · 0,40² = 960 kN; u = 4 · 0,40 = 1,60 m; d = h − c − Ø =
  0,50 − 0,05 − 0,01 = 0,44 m (média das duas camadas); τSd = 960 / (1,60 · 0,44) = 1363,6 kPa.
- Característica com N = 714,3 kN, σadm = 150 kPa, Df = 1,50 m: reaterro (1,50 − 0,50)·(4 − 0,16)·18 = 69,12 kN;
  pressão (714,3 + 50 + 69,12) / 4 = 208,35 kPa > 150: NÃO ATENDE.
"""
import pytest

from estructo.fundacoes.blocos.contrato import Esforcos
from estructo.fundacoes.sapatas import calculo as sk
from estructo.fundacoes.sapatas import cargas as sc
from estructo.fundacoes.sapatas import isolada as si

DADOS = dict(B=2.0, L=2.0, h1=0.5, h0=0.5, bx=0.4, by=0.4, fck=25.0, fyk=500.0, cobrimento=0.05)


def test_modelo_provisorio_e_o_calculo_da_sapata_lancada():
    ed, pav_id, s = si.modelo(si.DadosSapataIsolada(**DADOS))
    assert s.pilares == [si.PILAR] and s.tipo == "Isolada"
    xs = [p[0] for p in s.contorno]
    ys = [p[1] for p in s.contorno]
    assert (max(xs) - min(xs), max(ys) - min(ys)) == pytest.approx((2.0, 2.0))
    elu = sc.CombinacaoSapata("ELU1", "ELU", {si.PILAR: Esforcos(N=1000.0)}, fator_peso_proprio=1.4)
    r = sk.calcular_sapata(ed, pav_id, s, [elu], gama_c=25.0, gama_reaterro=18.0)
    (e,) = r.elu
    sx = e.flexao.secoes[0]
    assert sx.M == pytest.approx(250 * 2 * 0.86 ** 2 / 2)
    assert sx.arranjo.n == 20 and sx.arranjo.phi == pytest.approx(10.0)
    assert e.puncao.c.F == pytest.approx(960.0)
    assert e.puncao.c.tau_sd == pytest.approx(960 / (1.6 * 0.44))


def test_pressao_no_solo_com_sigma_e_df():
    ed, pav_id, s = si.modelo(si.DadosSapataIsolada(**DADOS, tensao_admissivel=150.0, profundidade=1.5))
    car = sc.CombinacaoSapata("CAR1", "característica", {si.PILAR: Esforcos(N=714.3)})
    r = sk.calcular_sapata(ed, pav_id, s, [car], 25.0, 18.0)
    v = r.solo[0].verificacoes[1]
    assert v.valor == pytest.approx((714.3 + 50 + 1.0 * 3.84 * 18) / 4) and v.atende is False


@pytest.mark.parametrize("campo, valor, trecho", [("h0", 0.7, "h0"), ("bx", 2.0, "caber"), ("B", 0.0, "B"),
                                                  ("profundidade", 0.3, "Df")])
def test_dados_invalidos(campo, valor, trecho):
    d = si.DadosSapataIsolada(**DADOS)
    setattr(d, campo, valor)
    with pytest.raises(ValueError, match=trecho):
        si.modelo(d)


# --- tela ---------------------------------------------------------------------------------------------------------
def test_calculadora_calcula_e_mantem_os_esforcos(qtbot):
    """G = 1000/1,4 kN: a ELU das combinações padrão (γg = 1,4) dá N = 1000 kN, o caso do oráculo."""
    from estructo_ui.sapatas.calculadora import CalculadoraSapata
    c = CalculadoraSapata(esforcos={"G": Esforcos(N=1000.0 / 1.4)})
    qtbot.addWidget(c)
    c.h1.setValue(0.5)
    c.h0.setValue(0.5)
    assert c.aplicar()
    assert c.calculo.calcular()
    # revisão de 23/11/2026 (item 1 da fila de otimização; troca do valor esperado autorizada pelo Eng. Rodrigo): a
    # calculadora usa o motor do SapataCalc, o mesmo do detalhe. O momento confere com o mesmo oráculo (CEB-70, S1 a
    # 0,15·bx da face); a armadura sai pela regra de bitola do SapataCalc (As,mín 15 cm² → 13 Ø 12,5), não mais
    # 20 Ø 10 do porte P.6i3d (que segue testado em test_modelo_provisorio_e_o_calculo_da_sapata_lancada)
    arr, _comb = c.resultado.armadura["x"]
    assert (arr.n, arr.phi) == (13, pytest.approx(12.5))
    res = next(x for x in c.resultado.motor["analise"]["results"] if x.get("case") == _comb)   # a que governa
    assert res["design"]["armaduras"]["inferior_x"]["Md"] == pytest.approx(250 * 2 * 0.86 ** 2 / 2, rel=1e-4)
    casos = c.calculo.casos()                      # o esforço digitado continua lá depois do Aplicar
    assert casos[0].esforcos[si.PILAR].N == pytest.approx(1000.0 / 1.4)


def test_calculadora_recusa_geometria_invalida(qtbot):
    from estructo_ui.sapatas.calculadora import CalculadoraSapata
    c = CalculadoraSapata()
    qtbot.addWidget(c)
    antes = c.calculo
    c.bx.setValue(3.0)
    assert not c.aplicar() and "caber" in c.erro.text() and c.calculo is antes


def test_sigma_e_df_so_com_as_caixas(qtbot):
    from estructo_ui.sapatas.calculadora import CalculadoraSapata
    c = CalculadoraSapata()
    qtbot.addWidget(c)
    d = c.dados()
    assert d.tensao_admissivel is None and d.profundidade is None
    c.com_sigma.setChecked(True)
    c.com_df.setChecked(True)
    d = c.dados()
    assert d.tensao_admissivel == pytest.approx(200.0, rel=1e-3) and d.profundidade == pytest.approx(1.5)


def test_editor_recebe_a_malha_do_calculo(qtbot):
    from estructo_ui.sapatas.calculadora import CalculadoraSapata
    c = CalculadoraSapata(esforcos={"G": Esforcos(N=1000.0 / 1.4)})
    qtbot.addWidget(c)
    j = c.abrir_editor()
    assert j is not None and "armaduras do SapataCalc" in j.windowTitle()     # motor único (revisão de 23/11/2026)
    j.close()


def test_botao_da_calculadora_liberado(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    assert j.registro.implementado("calculadora.sapata")
    j.registro.executar("calculadora.sapata")
    assert j._calculadora_sapata.calculo is not None
    j._calculadora_sapata.close()


def test_calculadora_de_alavanca_abre_o_editor_fora_do_modelo(qtbot):
    """P.12b2: sem motor de dimensionamento, o botão abre o editor com a armadura informada e o título avisa."""
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    assert j.registro.implementado("calculadora.alavanca")
    j.registro.executar("calculadora.alavanca")
    janela = j._calculadora_alavanca
    assert "não dimensionada" in janela.windowTitle() and janela._gravar_no_projeto is None
    janela.close()


def test_p12d4_armadura_calculada_em_destaque_e_estado(qtbot):
    """P.12d4 (pedido do Eng. Rodrigo, 15/11: a armadura da calculadora é calculada, não informada): os indicadores
    mostram a malha inferior do cálculo; editar uma entrada marca o resultado como anterior; o editor diz a origem."""
    from estructo.fundacoes.blocos.contrato import Esforcos
    from estructo_ui.ferramenta_isolada import ATUALIZADO, DESATUALIZADO
    from estructo_ui.sapatas.calculadora import CalculadoraSapata
    c = CalculadoraSapata(esforcos={"G": Esforcos(N=600.0), "Q": Esforcos(N=200.0)})
    qtbot.addWidget(c)
    r = c.resultado
    assert r is not None and r.erro is None
    arr, comb = r.armadura["x"]
    assert c.calculo.armadura_x.valor.text().startswith(f"{arr.n} Ø") and comb in c.calculo.armadura_x.detalhe.text()
    assert c.calculo.faixa_estado.estado == ATUALIZADO
    c.B.setValue(c.B.value() + 0.2)
    assert c.calculo.faixa_estado.estado == DESATUALIZADO
    assert c.calcular() and c.calculo.faixa_estado.estado == ATUALIZADO
    ed = c.abrir_editor()
    qtbot.addWidget(ed)
    assert "calculada" in ed.origem_armadura.text()
    ed.close()
