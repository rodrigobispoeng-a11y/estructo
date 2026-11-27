"""P.6h2 (pedido do Eng. Rodrigo de 27/11/2026: «levar o fluxo de dimensionamento de cortinas, detalhamento e emissão, da
mesma forma que foi feito para os muros de arrimo»): a cortina lançada no modelo dimensionada pelo motor do MuroCalc.

ORÁCULO INDEPENDENTE (livro): Murthy, V. N. S., *Geotechnical Engineering* (Marcel Dekker, 2003), cap. 20, Example 20.1,
p. 892–894 — cortina em balanço em areia seca, H = 6 m, γ = 17 kN/m³, φ' = 30°, sem água nem sobrecarga.
  Publicado: Ka = 1/3, Kp = 3; y0 = 0,75 m; Pa = 114,75 kN/m; ȳ = 2,50 m; D0 ≈ 5,3 m; D = D0 + y0 = 6,05 m;
  «increasing D by 40 %»: D de projeto = 1,4·D; Mmax = 115·(2,50 + 2,25) − (1/6)·2,25³·17·2,67 ≈ 460 kN·m/m.
  Conferência à mão com os coeficientes exatos (a do teste do app, `test_cortina_motor_oraculos_cortina`): D = 6,0250 m
  (o livro arredonda D0 a 5,3 por tentativas), D de projeto = 1,4·6,0250 = 8,435 m; Mmax com Pa = 114,75:
  114,75·4,75 − 45,333·2,25³/6 = 545,06 − 86,06 = 459,0 kN·m/m.
  Por estaca, justaposta com D = s = 0,60 m: Mk = 459,0·0,60 = 275,4 kN·m; Md = 1,4·275,4 = 385,6 kN·m.
  Hipóteses do livro fixadas no teste (como o app faz, D-137 dele): Rankine nos dois lados, sem sobreescavação, sem
  MEFP, c' fora do ativo, Mk pela opção A; o γ na ficha 1,4 vem pela Central de critérios do Estructo (o que o teste
  confere é o caminho modelo → critérios → motor → resultado).

Cálculo à mão do adaptador (convenções do app, `motor/project.py`, D-83 dele):
- cortina com topo da viga na cota da planta (dfs = 0), planta na cota 0,00: topo do terreno contido = 0,00; fundo da
  escavação (`base_level`) = 0,00 − 6,00 = −6,00; arrasamento automático = 0,00 − 0,75 = −0,75;
- comprimento da estaca = do arrasamento ao pé = (6,00 − 0,75) + 8,435 = 13,685 m; cota do pé = 0,00 − 14,435;
- linha (0; 0) → (6; 0): um trecho de 6 m, s = 0,60 → 10 vãos, 11 estacas.
"""
import math

import pytest

from estructo.fundacoes.cortinas import dimensionamento as dc
from estructo.fundacoes.cortinas.motor import project as mp
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import cortinas as ct

LIVRO = 1e-2
LIVRO_HIPOTESES = dict(method="Rankine", delta_passivo="rankine", sobreescavacao=False, mefp=False, coesao_ativo=False,
                       origem_Mk_Vk="A")


def _caso(**k):
    ed = Edificio("Cortina", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação")])
    proj = Projeto(edificios=[ed])
    d = dict(nome="CE1", id="CE1", pontos=[(0.0, 0.0), (6.0, 0.0)], tipologia="Justaposta", diametro=0.60,
             espacamento=0.60, altura_escavacao=6.0, gama=17.0, phi=math.radians(30.0), coesao=0.0, sobrecarga=0.0,
             metodo="Rankine", integrado=False)
    d.update(k)
    c = ct.CortinaEstacas(**d)
    ed.pavimentos[0].cortinas.append(c)
    return proj, ed, c


@pytest.fixture
def hipoteses_murthy(monkeypatch):
    """As hipóteses do livro nos critérios da cortina do app (oráculo intacto, hipótese explícita)."""
    novo = mp.new_criteria_cortina
    extra = {k: v for k, v in LIVRO_HIPOTESES.items() if k != "method"}
    monkeypatch.setattr(mp, "new_criteria_cortina", lambda: dict(novo(), **extra))


def _gama_na_ficha(proj, ed):
    proj.criterios.append(Criterio("cortinas_seguranca", "γ na ficha", "edifício", ed.id))
    proj.criterios.append(Criterio("cortinas_gama_ficha", 1.4, "edifício", ed.id))


def test_murthy_20_1_pelo_modelo(hipoteses_murthy):
    proj, ed, c = _caso()
    _gama_na_ficha(proj, ed)
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.erro is None, r.erro
    assert len(r.trechos) == 1
    t = r.trechos[0]
    assert t.n_estacas == 11 and t.s_real == pytest.approx(0.60)
    assert t.ficha == pytest.approx(1.4 * 6.05, rel=LIVRO)                 # [MUR] 8,47 m
    assert t.ficha == pytest.approx(8.435, abs=5e-3)                        # conferência com a quártica exata
    assert t.Md == pytest.approx(1.4 * 459.0 * 0.60, rel=1e-3)
    assert t.comprimento_estaca == pytest.approx(6.0 - 0.75 + t.ficha, rel=1e-9)
    assert t.cota_pe == pytest.approx(-(6.0 + t.ficha), rel=1e-9)
    assert t.armadura["n"] >= 6 and t.armadura["espiral"]["diameter"] > 0
    assert t.detalhe["posicoes"], "o detalhamento do app tem de sair com as posições"


def test_sem_gama_na_ficha_vale_o_padrao_fs_no_passivo(hipoteses_murthy):
    """Sem sobrescrita: o padrão do app (FS 1,5 no passivo, D-138) chega ao motor e dá outra ficha que a do γ 1,4."""
    proj, ed, c = _caso()
    p = dc.projeto_da_cortina(ed, c, proj)
    cc = p["segments"][0]["criteria"]["cortina"]
    assert cc["seguranca"] == "Fp" and cc["Fp"] == pytest.approx(1.5)
    _gama_na_ficha(proj, ed)
    cc = dc.projeto_da_cortina(ed, c, proj)["segments"][0]["criteria"]["cortina"]
    assert cc["seguranca"] == "gamma_ficha" and cc["gamma_ficha"] == pytest.approx(1.4)


def test_projeto_do_app_com_as_cotas_do_modelo():
    """Planta na cota 3,00, topo 0,50 abaixo (dfs), H 4,00: topo = 2,50, fundo = −1,50; NA contido 1,00 e escavado
    −2,00 em cota absoluta; dois trechos (5 m e 3 m) com o mesmo bloco; solo contido à direita."""
    ed = Edificio("C", "Residencial", pavimentos=[Pavimento("Térreo", 3.0, 3.0, "Térreo")])
    proj = Projeto(edificios=[ed])
    c = ct.CortinaEstacas(nome="CE2", id="CE2", pontos=[(0.0, 0.0), (5.0, 0.0), (5.0, 3.0)], dfs=0.5,
                          altura_escavacao=4.0, nivel_agua=1.0, nivel_agua_escavado=-2.0, lado_contido="Direito",
                          gama_sat=20.0)
    ed.pavimentos[0].cortinas.append(c)
    p = dc.projeto_da_cortina(ed, c, proj)
    assert [v["x"] for v in p["alignment"]["vertices"]] == [0.0, 5.0, 5.0]
    assert len(p["segments"]) == 2
    for s in p["segments"]:
        assert s["typology"] == "CORTINA" and s["fill_side"] == "right"
        assert s["base_level"] == pytest.approx(-1.5)
        assert mp.cota_topo_cortina(s) == pytest.approx(2.5)
        assert mp.cota_arrasamento(s) == pytest.approx(2.5 - 0.75)
        assert s["cortina"]["na_contido"] == pytest.approx(1.0)
        assert s["cortina"]["na_escavado"] == pytest.approx(-2.0)
        assert s["cortina"]["tipo"] == "ESPACADA" and s["cortina"]["processo"] == "helice_continua"
        assert s["materials"]["fck"] == pytest.approx(ed.fck_fundacoes)
        assert s["cortina"]["armadura"]["cobrimento"] >= 0.045 - 1e-12


def test_secante_fica_para_a_proxima_fatia():
    proj, ed, c = _caso(tipologia="Secante", espacamento=0.45, largura_viga=0.80)
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.estado == dc.NAO_VERIFICADO and "secante" in r.erro


def test_integrada_e_escavada_com_aviso_da_hipotese():
    proj, ed, c = _caso(integrado=True, tipo_estaca="Escavada")
    p = dc.projeto_da_cortina(ed, c, proj)
    assert p["segments"][0]["cortina"]["processo"] == "escavada_sem_fluido"
    r = dc.dimensionar_cortina(ed, c, proj)
    assert dc.INTEGRADA in r.avisos and dc.ESCAVADA in r.avisos
