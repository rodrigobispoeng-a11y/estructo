"""P.6c8c2: camadas do aterro no muro do modelo, levadas ao motor do MuroCalc (`soil.layers`).

Oráculo [C] à mão (Rankine por camada, Das cap. 7; o mesmo arranjo do `test_duas_camadas` do app,
`test_muro_motor_estabilidade_forcas`), com o T1 do `test_muro_p6c8a` (H = 3; h = 0,3; B = 2; a = 0,3; t = 0,2; q = 10;
drenagem eficaz; φ' da base 30°): camadas do muro 1,0 m (γ = 16, φ' = 30°) sobre 1,7 m (γ = 19, φ' = 30°), que somam o
aterro de 2,7 m; a última desce até o fundo da base (2,0 m no plano de cálculo).
- solo sobre o talão: 1,5·1,0·16 = 24,0 + 1,5·1,7·19 = 48,45 → 72,45 kN/m em x = 1,25;
  ΣV = 15 + 13,5 + 72,45 = 100,95; M_estab = 15·1,0 + 13,5·0,4 + 72,45·1,25 = 110,9625.
- σ'v no plano x = B: 10 (topo), 26 (y = 2,0), 64 (y = 0); σh = σ'v/3 (Ka = 1/3):
  E1 = (10 + 26)/6·1,0 = 6,0 com centroide a 1·(26 + 2·10)/(3·36) = 0,425926 acima de y = 2 → M1 = 6·2,425926;
  E2 = (26 + 64)/6·2,0 = 30,0 com centroide a 2·(64 + 2·26)/(3·90) = 0,859259 acima do fundo → M2 = 30·0,859259;
  ΣEh = 36; M_tomb = 14,555556 + 25,777778 = 40,333333.
- FS_tomb = 110,9625/40,333333 = 2,751136; FS_desl = 100,95·tg 20°/36 = 1,020616.
"""
import json
import math

import pytest

from estructo.fundacoes.muros import estabilidade as es
from estructo.modelo import arquivo_provisorio as provisorio
from estructo.modelo import muros as mu

from test_muro_p6c1 import _com_muro, _erros
from tests.test_muro_p6c8a import _caso

R30 = math.radians(30.0)


def _camadas():
    return [mu.CamadaAterro(1.0, 16.0, R30, nome="argila"), mu.CamadaAterro(1.7, 19.0, R30)]


def test_t1_em_duas_camadas():
    ed, m = _caso(camadas=_camadas(), drenagem_eficaz=True)
    r = es.verificar_muro(ed, m)
    assert r.erro is None
    tomb, desl, _e, _t = r.etapas[0].checks
    m1 = 6.0 * (2.0 + 1.0 * (26 + 2 * 10) / (3 * 36))
    m2 = 30.0 * (2.0 * (64 + 2 * 26) / (3 * 90))
    assert m1 + m2 == pytest.approx(40.333333, abs=1e-6)
    assert tomb["valor"] == pytest.approx(110.9625 / (m1 + m2), rel=1e-6)
    assert tomb["valor"] == pytest.approx(2.751136, rel=1e-6)
    assert desl["valor"] == pytest.approx(100.95 * math.tan(math.radians(20.0)) / 36.0, rel=1e-6)
    assert any("2 camadas" in h for h in r.hipoteses)
    cam = r.etapas[0].trecho["soil"]["layers"]
    assert [(c["thickness"], c["gamma"], c["name"]) for c in cam] == [
        (1.0, 16.0, "argila"), (pytest.approx(2.0), 19.0, None)]


def test_etapa_parcial_tira_o_topo():
    """Etapa com 1,2 m de aterro: sai 1,5 m do topo (a camada de 1,0 m e 0,5 m da de baixo); fica 1,2 + 0,3 = 1,5."""
    ed, m = _caso(camadas=_camadas(), drenagem_eficaz=True,
                  etapas=[mu.EtapaMuro("Parcial", travado_pela_laje=False, altura_aterro=1.2),
                          mu.EtapaMuro("Obra pronta", altura_aterro=2.7)])
    r = es.verificar_muro(ed, m)
    assert r.erro is None
    (c0,) = r.etapas[0].trecho["soil"]["layers"]
    assert (c0["thickness"], c0["gamma"]) == (pytest.approx(1.5), 19.0)
    assert [c["thickness"] for c in r.etapas[1].trecho["soil"]["layers"]] == [1.0, pytest.approx(2.0)]


def test_gama_sat_vazio_e_o_criterio():
    ed, m = _caso(camadas=_camadas())
    cam = es.verificar_muro(ed, m).etapas[0].trecho["soil"]["layers"]
    assert [c["gamma_sat"] for c in cam] == [20.0, 20.0]                 # D-271: o padrão do critério


def test_gama_sat_do_criterio_abaixo_do_gama_da_camada():
    """γ = 22 com γsat vazio e o critério em 20: erro (a mesma regra γsat ≥ γ do aterro homogêneo); informado, passa."""
    ed, m = _caso(camadas=[mu.CamadaAterro(1.0, 22.0, R30), mu.CamadaAterro(1.7, 19.0, R30)])
    r = es.verificar_muro(ed, m)
    assert r.erro and "γsat do critério" in r.erro
    m.camadas[0].gama_sat = 22.0
    assert es.verificar_muro(ed, m).erro is None


def test_etapa_sem_aterro_mantem_a_ultima_camada_ao_lado_da_base():
    ed, m = _caso(camadas=_camadas(), drenagem_eficaz=True,
                  etapas=[mu.EtapaMuro("Sem aterro", travado_pela_laje=False, altura_aterro=0.0),
                          mu.EtapaMuro("Obra pronta", altura_aterro=2.7)])
    (c0,) = es.trecho_do_muro(ed, m, mu.etapas_efetivas(ed, m)[0])["soil"]["layers"]
    assert (c0["thickness"], c0["gamma"]) == (pytest.approx(0.3), 19.0)


def test_soma_diferente_do_aterro_e_erro_do_calculo():
    ed, m = _caso(camadas=[mu.CamadaAterro(1.0, 16.0, R30), mu.CamadaAterro(1.0, 19.0, R30)])
    r = es.verificar_muro(ed, m)
    assert r.erro and "soma das camadas" in r.erro


def test_beta_acima_do_phi_da_camada():
    ed, m = _caso(camadas=[mu.CamadaAterro(1.0, 16.0, math.radians(20.0)), mu.CamadaAterro(1.7, 19.0, R30)],
                  inclinacao_aterro=math.radians(25.0))
    assert "camada 1" in es.verificar_muro(ed, m).erro


@pytest.mark.parametrize("camada, caminho", [
    (mu.CamadaAterro(0.0, 18.0, R30), "espessura"),
    (mu.CamadaAterro(1.0, 0.0, R30), "gama"),
    (mu.CamadaAterro(1.0, 18.0, math.radians(50.0)), "phi"),
    (mu.CamadaAterro(1.0, 18.0, 0.0, 0.0), "coesao"),
    (mu.CamadaAterro(1.0, 18.0, R30, -1.0), "coesao"),
    (mu.CamadaAterro(1.0, 18.0, R30, gama_sat=10.0), "gama_sat"),
    (mu.CamadaAterro(1.0, 18.0, R30, gama_sat=17.0), "gama_sat"),
])
def test_validacao_da_camada(camada, caminho):
    proj, _ed, _tipo, _m = _com_muro(camadas=[camada])
    assert [p.caminho.rsplit(".", 1)[1] for p in _erros(proj)] == [caminho]


def test_soma_acima_da_altura_util():
    proj, _ed, _tipo, m = _com_muro()
    m.camadas = [mu.CamadaAterro(mu.altura_util_fuste(m) + 0.01, 18.0, R30)]
    assert [p.caminho.rsplit(".", 1)[1] for p in _erros(proj)] == ["camadas"]


def test_arquivo_ida_e_volta_e_antigo():
    proj, _ed, _tipo, m = _com_muro(camadas=[mu.CamadaAterro(1.0, 17.0, R30, 2.0, 19.0, "areia")])
    bruto = provisorio.para_dicionario(proj)
    (m1,) = provisorio.de_dicionario(json.loads(json.dumps(bruto))).edificios[0].pavimentos[1].muros
    assert m1 == m and isinstance(m1.camadas[0], mu.CamadaAterro)
    (de,) = bruto["projeto"]["edificios"]
    (dmu,) = [x for p in de["pavimentos"] for x in p.get("muros", [])]
    del dmu["camadas"]
    (m2,) = provisorio.de_dicionario(json.loads(json.dumps(bruto))).edificios[0].pavimentos[1].muros
    assert m2.camadas == []


pytest.importorskip("PySide6")


def test_janela_de_camadas(qtbot):
    """A tabela: a soma tem de ser o aterro da obra pronta (2,70 m); γsat vazio = critério; φ' = 0 sem c' desliga."""
    from estructo.modelo import Edificio
    from estructo_ui.janelas.camadas_muro import COLUNAS, JanelaCamadasMuro
    ed = Edificio("T")
    m = mu.Muro(nome="M", pontos=[(0.0, 0.0), (5.0, 0.0)])
    j = JanelaCamadasMuro(m, ed)
    qtbot.addWidget(j)
    assert [j.tabela.horizontalHeaderItem(i).text() for i in range(j.tabela.columnCount())] == list(COLUNAS)
    assert j.tabela.rowCount() == 0 and not j.barra.botao_aplicar.isEnabled()
    j.adicionar()
    j.adicionar()
    assert "soma" in j.erros.text().lower() and not j.barra.botao_aplicar.isEnabled()      # 2,0 ≠ 2,7
    e = j.linhas[1]["espessura"].editor
    e.setText("1,7")
    e.textEdited.emit("1,7")
    assert j.erros.text() == "" and j.barra.botao_aplicar.isEnabled()
    assert "2,700" in j.soma.text()
    c = j.camadas()
    assert [x.espessura for x in c] == [1.0, 1.7] and c[0].gama_sat is None
    assert j.linhas[0]["gama_sat"].editor.placeholderText() == "critério"
    f = j.linhas[0]["phi"].editor
    f.setText("0")
    f.textEdited.emit("0")
    assert "coesão" in j.erros.text() and not j.barra.botao_aplicar.isEnabled()
    j.remover(0)
    assert len(j.camadas()) == 1


from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo)


def test_painel_do_muro_camadas_com_desfazer(janela_planta, monkeypatch):
    from estructo.modelo import comandos as cmd
    from estructo_ui.janelas import camadas_muro as jcm
    from estructo_ui.janelas import elementos as jel
    janela, _planta, ed, tipo = janela_planta
    m1 = mu.Muro(nome="M1", pontos=[(30.0, 40.0), (40.0, 40.0)])
    assert janela._executar_dominio(cmd.criar(ed, m1, tipo.id))
    janela._ao_clicar_no_3d(m1.id, False)
    assert janela.inspector.campos["camadas"].text() == "Homogêneo"
    botao = janela.inspector.findChild(object, f"acao_camadas_{jel.ACAO_CAMADAS_MURO}")
    assert botao is not None and botao.text() == "Camadas…"

    def exec_falso(dialogo):
        dialogo.adicionar()
        e = dialogo.linhas[0]["espessura"].editor
        e.setText("2,7")
        e.textEdited.emit("2,7")
        return 1
    monkeypatch.setattr(jcm.JanelaCamadasMuro, "exec", exec_falso)
    n = janela.pilha_desfazer.count()
    botao.click()
    assert [c.espessura for c in tipo.muros[0].camadas] == [2.7]
    assert janela.pilha_desfazer.count() == n + 1
    assert janela.inspector.campos["camadas"].text() == "1 camada"
    janela.pilha_desfazer.undo()
    assert tipo.muros[0].camadas == []
