"""P.6c7 (D-270, D-193): dados de solo e empuxo do edifício (aba Empuxo, como o Vento) e a sobreposição no muro.

Oráculos independentes:
- padrões: os números do MuroCalc lidos à mão em `murocalc/project.py` (só leitura): `new_criteria` method='Rankine';
  `GAMMA_SOLO_PADRAO` = 1,90 tf/m³ × 9,80665 kN/tf = 18,632635 kN/m³; `new_segment` φ' = 30°, c' = 0, δ = 20°, q = 10
  kPa, water_level None. γsat = 20 kN/m³ é a decisão da D-271 (Godoy, 1972, areia medianamente compacta); desde o
  P.6c7c (mudança de contrato pedida pelo Eng. Rodrigo, não de oráculo) o campo é None = o critério `muros_gama_sat`
  e o valor resolvido continua 20,0.
- ângulos em rad no domínio (ADR-0001): 30° = π/6 = 0,5235988 rad; 20° = π/9 = 0,3490659 rad.
- faixas: um caso por faixa, cada um com o valor logo fora do limite (γ = 0; γsat = γ − 0,01; φ' = 90°; c' = −0,01;
  δ = −0,01 e δ = φ' + 1°; q = −0,01) e o limite aceito (φ' = 0, c' = 0, δ = φ', q = 0, γsat = γ).
- atrito na base: o MuroCalc usa tg(2/3·φ') com o φ' do solo de fundação (Das, 7ª ed., cap. 8); φ' = 30° dá
  tg(20°) = 0,36397 (conferido à mão), e o campo `atrito_base` guarda o φ' (rad), não o coeficiente.
"""
import json
import math

import pytest

from estructo.modelo import ERRO, Edificio, Obra, Pavimento, Projeto, adicionar_edificio, validar
from estructo.modelo import arquivo
from estructo.modelo import arquivo_provisorio as provisorio
from estructo.modelo import comandos as cmd
from estructo.modelo import muros as mu
from estructo.modelo import template_edificio as tpl
from estructo.modelo.empuxo import Empuxo, validar_empuxo

from test_muro_p6c1 import _com_muro, _erros


# --- padrões -------------------------------------------------------------------------------------------------------
def test_padroes_do_murocalc():
    e = Empuxo()
    assert e.metodo == "Rankine"
    assert e.gama == pytest.approx(18.632635, abs=1e-6)
    assert e.gama_sat is None                                           # P.6c7c: None = critério (D-271)
    assert mu.empuxo_efetivo(Edificio("T"), mu.Muro()).gama_sat == 20.0   # resolvido: o mesmo 20,0 do P.6c7
    assert e.phi == pytest.approx(0.5235988, abs=1e-7) and e.delta == pytest.approx(0.3490659, abs=1e-7)
    assert (e.coesao, e.sobrecarga, e.nivel_agua) == (0.0, 20.0, None)   # D-450: 20 kPa (MuroCalc: 10)
    assert validar_empuxo(e) == []
    assert Edificio("T").empuxo == Empuxo()
    m = mu.Muro()
    assert all(getattr(m, c) is None for c in ("metodo", "gama", "gama_sat", "phi", "coesao", "delta", "sobrecarga",
                                               "nivel_agua", "tensao_admissivel", "atrito_base"))
    assert math.tan(2 / 3 * math.radians(30.0)) == pytest.approx(0.36397, abs=1e-5)   # atrito na base (Das)


# --- validação: um caso por faixa -----------------------------------------------------------------------------------
G = 18.632635


@pytest.mark.parametrize("campos, caminho", [
    (dict(metodo="Terzaghi"), "metodo"),
    (dict(gama=0.0), "gama"),
    (dict(gama_sat=G - 0.01), "gama_sat"),
    (dict(phi=math.radians(90.0)), "phi"),
    (dict(phi=math.radians(50.0)), "phi"),                # MuroCalc: φ' < 50°
    (dict(phi=0.0, delta=0.0, coesao=0.0), "coesao"),     # MuroCalc: φ' = 0 exige c' > 0
    (dict(phi=-0.01), "phi"),
    (dict(coesao=-0.01), "coesao"),
    (dict(delta=-0.01), "delta"),
    (dict(delta=math.radians(31.0)), "delta"),          # δ > φ' = 30°
    (dict(sobrecarga=-0.01), "sobrecarga"),
    (dict(nivel_agua=float("nan")), "nivel_agua"),
    (dict(gama=float("inf")), "gama"),
])
def test_validacao_por_faixa(campos, caminho):
    e = Empuxo(**campos)
    assert [c for c, _m in validar_empuxo(e, "x")] == [f"x.{caminho}"]
    ed = Edificio("T", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")])
    ed.empuxo = e
    problemas = validar(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    assert any(p.severidade == ERRO and p.caminho == f"edificios[0].empuxo.{caminho}" for p in problemas)


def test_limites_aceitos():
    assert validar_empuxo(Empuxo(phi=0.0, delta=0.0, coesao=0.01, sobrecarga=0.0, gama_sat=G, gama=G)) == []
    assert validar_empuxo(Empuxo(phi=math.radians(49.9), delta=0.0)) == []
    assert validar_empuxo(Empuxo(delta=math.radians(30.0), metodo="Coulomb", nivel_agua=-2.5)) == []
    assert validar_empuxo(None) == [("empuxo", "dados de empuxo inválidos.")]


@pytest.mark.parametrize("campos, caminho", [
    (dict(gama=-1.0), "gama"),
    (dict(phi=math.radians(95.0)), "phi"),
    (dict(coesao=-5.0), "coesao"),
    (dict(sobrecarga=-1.0), "sobrecarga"),
    (dict(metodo="Terzaghi"), "metodo"),
    (dict(gama=20.0, gama_sat=19.0), "gama_sat"),        # os dois no muro: a relação é do muro
    (dict(phi=math.radians(25.0), delta=math.radians(26.0)), "delta"),
    (dict(tensao_admissivel=0.0), "tensao_admissivel"),
    (dict(atrito_base=math.radians(90.0)), "atrito_base"),
    (dict(atrito_base=-0.1), "atrito_base"),
])
def test_validacao_da_sobreposicao_no_muro(campos, caminho):
    proj, _ed, _tipo, _m = _com_muro(**campos)
    assert [p.caminho.rsplit(".", 1)[1] for p in _erros(proj)] == [caminho]


def test_relacao_com_o_herdado_do_edificio():
    """φ' = 15° no muro com o δ = 20° herdado: δ > φ' no empuxo efetivo; γ = 21 no muro com o γsat = 20 herdado."""
    proj, ed, _tipo, m = _com_muro(phi=math.radians(15.0))
    (p,) = _erros(proj)
    assert p.caminho.endswith(".delta") and "herdados do edifício" in p.mensagem
    m.phi, m.gama = None, 21.0
    (p,) = _erros(proj)
    assert p.caminho.endswith(".gama_sat")
    m.gama = None
    assert not _erros(proj)
    ed.empuxo.gama = -1.0                       # o erro do edifício sai só no edifício, não repetido nos muros
    m.coesao = 5.0
    assert not _erros(proj)


# --- herança --------------------------------------------------------------------------------------------------------
def test_empuxo_efetivo_resolve_a_heranca():
    proj, ed, _tipo, m = _com_muro()
    ed.empuxo = Empuxo(metodo="Coulomb", gama=19.0, gama_sat=21.0, coesao=5.0, sobrecarga=15.0, nivel_agua=-1.0)
    assert mu.empuxo_efetivo(ed, m) == ed.empuxo
    assert mu.empuxo_efetivo(ed, m) is not ed.empuxo
    m.metodo, m.phi, m.sobrecarga, m.nivel_agua = "Rankine", math.radians(28.0), 0.0, -2.0
    ef = mu.empuxo_efetivo(ed, m)
    assert (ef.metodo, ef.phi, ef.sobrecarga, ef.nivel_agua) == ("Rankine", math.radians(28.0), 0.0, -2.0)
    assert (ef.gama, ef.gama_sat, ef.coesao, ef.delta) == (19.0, 21.0, 5.0, ed.empuxo.delta)   # herdados
    assert ed.empuxo.metodo == "Coulomb" and ed.empuxo.sobrecarga == 15.0                     # o edifício não muda
    assert mu.empuxo_efetivo(object(), mu.Muro()) == Empuxo(gama_sat=20.0)   # sem edifício: padrão (γsat resolvido)


# --- arquivo --------------------------------------------------------------------------------------------------------
def test_ida_e_volta_json_e_sqlite(tmp_path):
    proj, ed, tipo, m = _com_muro(metodo="Coulomb", phi=math.radians(32.0), nivel_agua=-1.5,
                                  tensao_admissivel=250.0, atrito_base=math.radians(28.0))
    ed.empuxo = Empuxo(metodo="Coulomb", gama=17.5, gama_sat=19.5, phi=math.radians(33.0), coesao=4.0,
                       delta=math.radians(22.0), sobrecarga=12.0, nivel_agua=-0.8)
    assert not _erros(proj)
    lido = provisorio.de_dicionario(json.loads(json.dumps(provisorio.para_dicionario(proj))))
    assert lido.edificios[0].empuxo == ed.empuxo
    (m1,) = lido.edificios[0].pavimentos[1].muros
    assert m1 == m
    lido2 = arquivo.abrir(arquivo.salvar(proj, tmp_path / "empuxo.estr"))
    assert lido2.edificios[0].empuxo == ed.empuxo
    (m2,) = lido2.edificios[0].pavimentos[1].muros
    assert (m2.metodo, m2.phi, m2.nivel_agua, m2.tensao_admissivel, m2.atrito_base) == \
        ("Coulomb", math.radians(32.0), -1.5, 250.0, math.radians(28.0))
    assert m2.gama is None and m2.sobrecarga is None


def test_arquivo_antigo_sem_os_campos(tmp_path):
    proj, _ed, _tipo, _m = _com_muro()
    bruto = provisorio.para_dicionario(proj)
    (de,) = bruto["projeto"]["edificios"]
    del de["empuxo"]
    (dm,) = [x for p in de["pavimentos"] for x in p.get("muros", [])]
    for c in ("metodo", "gama", "gama_sat", "phi", "coesao", "delta", "sobrecarga", "nivel_agua",
              "tensao_admissivel", "atrito_base"):
        del dm[c]
    lido = provisorio.de_dicionario(json.loads(json.dumps(bruto)))
    assert lido.edificios[0].empuxo == Empuxo()
    (m,) = lido.edificios[0].pavimentos[1].muros
    assert m.phi is None and m.tensao_admissivel is None
    de["empuxo"] = {"gama": 18.0, "kv": 1.0}                    # campo desconhecido: leitura estrita
    with pytest.raises(provisorio.ArquivoInvalido):
        provisorio.de_dicionario(json.loads(json.dumps(bruto)))


def test_template_volta_ao_padrao(tmp_path):
    """O solo é do local da obra, como o V0: o template não leva o empuxo do edifício."""
    proj, ed, _tipo, _m = _com_muro()
    ed.empuxo = Empuxo(gama=17.0, gama_sat=19.0)
    destino = tpl.salvar(tpl.do_projeto(proj, ed), tmp_path / "t.json")
    assert tpl.ler(destino).edificio.empuxo == Empuxo()
    assert ed.empuxo.gama == 17.0


def test_comando_alterar_e_desfazer():
    proj, ed, tipo, _m = _com_muro()
    h = cmd.Historico(proj)
    h.executar(cmd.alterar(ed, "M1", phi=math.radians(25.0), delta=math.radians(15.0), metodo="Coulomb"))
    assert (tipo.muros[0].phi, tipo.muros[0].metodo) == (math.radians(25.0), "Coulomb")
    h.desfazer()
    assert (tipo.muros[0].phi, tipo.muros[0].metodo) == (None, None)
    with pytest.raises(cmd.ComandoRecusado):
        h.executar(cmd.alterar(ed, "M1", phi=math.radians(15.0)))     # δ = 20° herdado > φ' = 15°: recusado
    assert tipo.muros[0].phi is None


# --- tela -----------------------------------------------------------------------------------------------------------
def _janela_edificio(qtbot):
    from estructo_ui.janelas.edificio import JanelaEdificio
    p = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(p, Edificio("Torre", "Residencial", pavimentos=[
        Pavimento("Fundação", -1.0, 1.0, "Fundação"), Pavimento("Térreo", 0.0, 3.0, "Térreo")]))
    j = JanelaEdificio(e, projeto=p)
    qtbot.addWidget(j)
    return j, e, p


def _digitar(campo, texto):
    campo.editor.setText(texto)
    campo.editor.textEdited.emit(texto)


def test_aba_empuxo_ao_lado_do_vento_com_desfazer(qtbot):
    from PySide6.QtGui import QUndoStack
    from estructo_ui.janelas.edificio import SubstituirEdificio
    j, e, p = _janela_edificio(qtbot)
    abas = [j.abas.tabText(i) for i in range(j.abas.count())]
    assert abas.index("Empuxo") == abas.index("Vento") + 1
    assert j.empuxo() == Empuxo() and not j.barra.botao_aplicar.isEnabled()
    assert j.campos_empuxo["phi"].unidade == "°" and j.campos_empuxo["phi"].editor.text() == "30,0"
    _digitar(j.campos_empuxo["phi"], "32")
    j.metodo_empuxo.setCurrentIndex(j.metodo_empuxo.findData("Coulomb"))
    _digitar(j.campos_empuxo["nivel_agua"], "-1,5")
    assert j.barra.botao_aplicar.isEnabled()
    novo = j.edificio()
    assert novo.empuxo.metodo == "Coulomb" and novo.empuxo.phi == pytest.approx(math.radians(32.0))
    assert novo.empuxo.nivel_agua == pytest.approx(-1.5)
    _digitar(j.campos_empuxo["nivel_agua"], "")                 # vazio = sem água
    assert j.empuxo().nivel_agua is None
    _digitar(j.campos_empuxo["delta"], "40")                   # δ > φ': a validação do domínio desliga o OK
    assert not j.barra.botao_aplicar.isEnabled() and "δ (atrito muro-solo)" in j.pendencias.text()
    _digitar(j.campos_empuxo["delta"], "20")
    _digitar(j.campos_empuxo["gama"], "-1")                    # fora da faixa do campo
    assert not j.campos_empuxo["gama"].valido() and not j.barra.botao_aplicar.isEnabled()
    _digitar(j.campos_empuxo["gama"], "1,9")
    assert j.barra.botao_aplicar.isEnabled()
    pilha = QUndoStack()
    pilha.push(SubstituirEdificio(p, e, j.edificio()))
    assert e.empuxo.metodo == "Coulomb" and e.empuxo.phi == pytest.approx(math.radians(32.0))
    pilha.undo()
    assert e.empuxo == Empuxo()
    pilha.redo()
    assert e.empuxo.metodo == "Coulomb"


from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo)


def test_painel_do_muro_solo_e_empuxo(janela_planta):
    """Grupo Solo e empuxo (vazio = o do edifício) e Solo de fundação (vazio = a informar), pelo `alterar`, uma ação no
    Ctrl+Z; o "Do edifício" do método volta a None."""
    from estructo_ui.janelas import elementos as jel
    janela, _planta, ed, tipo = janela_planta
    m1 = mu.Muro(nome="M1", pontos=[(30.0, 40.0), (40.0, 40.0)])
    assert janela._executar_dominio(cmd.criar(ed, m1, tipo.id))
    janela._ao_clicar_no_3d(m1.id, False)
    grupos = {p.chave: p.grupo for p in jel.DESCRICAO_MURO.propriedades}
    assert {c for c, g in grupos.items() if g == "Solo e empuxo"} == {
        "metodo", "gama", "gama_sat", "phi", "coesao", "delta", "sobrecarga", "nivel_agua"}
    assert {c for c, g in grupos.items() if g == "Solo de fundação"} == {"tensao_admissivel", "atrito_base"}
    o = janela.inspector.objetos[0]
    assert o.get("metodo") == jel.METODO_DO_EDIFICIO and o.get("phi") is None
    assert janela.inspector.campos["phi"].editor.text() == ""       # vazio = o do edifício
    janela._aplicar_propriedades({"phi": math.radians(28.0), "metodo": "Coulomb", "tensao_admissivel": 200.0})
    m = tipo.muros[0]
    assert (m.phi, m.metodo, m.tensao_admissivel) == (math.radians(28.0), "Coulomb", 200.0)
    assert mu.empuxo_efetivo(ed, m).phi == math.radians(28.0)
    janela._ao_clicar_no_3d(m1.id, False)
    janela._aplicar_propriedades({"metodo": jel.METODO_DO_EDIFICIO, "phi": None})
    assert (tipo.muros[0].metodo, tipo.muros[0].phi) == (None, None)
    janela.pilha_desfazer.undo()
    assert (tipo.muros[0].metodo, tipo.muros[0].phi) == ("Coulomb", math.radians(28.0))
    janela.pilha_desfazer.undo()
    assert (tipo.muros[0].metodo, tipo.muros[0].phi, tipo.muros[0].tensao_admissivel) == (None, None, None)
    janela._ao_clicar_no_3d(m1.id, False)
    janela._aplicar_propriedades({"phi": math.radians(15.0)})        # δ = 20° herdado > 15°: recusado
    assert tipo.muros[0].phi is None
