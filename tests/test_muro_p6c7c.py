"""P.6c7c (D-271): γsat padrão do aterro como critério configurável `muros_gama_sat`.

Decisão do Eng. Rodrigo (13/11/2026, D-271): "pode adotar 20 kN/m³ mas deixe como critério configurável". O campo
`Empuxo.gama_sat` passa a ser None = o critério; o muro continua com None = o do edifício.

Oráculos independentes (cálculo manual, sem fórmula):
- padrão 20,0 kN/m³: o número da decisão, Godoy (1972), areia medianamente compacta (faixa 19–20 kN/m³), apud Cintra,
  Aoki & Albiero (2011); faixa do critério 10–30 kN/m³ escolhida para recusar erro de unidade (2 tf/m³ digitado como
  kN/m³, ou 200);
- precedência padrão → escritório → edifício → elemento (`estructo.criterios`, PLANEJAMENTO 7.2): com 21,0 no edifício
  e 22,0 no muro, o muro M1 resolve 22,0 e outro muro sem sobrescrita resolve 21,0;
- γsat ≥ γ: γ = 20,5 kN/m³ com γsat vazio e critério 20,0 → 20,0 < 20,5, erro; com critério 21,0 → 21,0 ≥ 20,5, sem
  erro.
"""
import json
import math

import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto, adicionar_edificio, validar
from estructo.modelo import arquivo
from estructo.modelo import arquivo_provisorio as provisorio
from estructo.modelo import muros as mu
from estructo.modelo import template_edificio as tpl
from estructo.modelo.empuxo import Empuxo, gama_sat_do_criterio, validar_empuxo

from test_muro_p6c1 import _com_muro, _erros


def _definir(proj, valor, escopo="escritório", alvo=""):
    """Sobrescrita do critério no escopo: muda a que existe (o edifício novo já traz a sua, `adicionar_edificio`)."""
    for c in proj.criterios:
        if c.chave == "muros_gama_sat" and c.escopo == escopo and c.alvo == alvo:
            c.valor = valor
            return
    proj.criterios.append(Criterio("muros_gama_sat", valor, escopo, alvo))


# --- critério -------------------------------------------------------------------------------------------------------
def test_definicao_do_criterio():
    d = cr.POR_CHAVE["muros_gama_sat"]
    assert d.rotulo == "Muros: γsat padrão do aterro" and d.grupo == "Muros de arrimo"
    assert (d.padrao, d.minimo, d.maximo, d.grandeza, d.tipo) == (20.0, 10.0, 30.0, "peso_especifico", "número")
    assert d.item == "Godoy (1972), areia medianamente compacta; D-271"
    assert d.escopos == ("escritório", "edifício", "elemento") and d.elementos == ("Muros",)
    assert d.afeta == ("análise global (esforços)", "dimensionamento de muros")
    assert cr.ETAPA_DO_RESULTADO["dimensionamento de muros"] == 5
    assert cr.etapas_invalidadas(["muros_gama_sat"]) == [4, 5]
    muros = list(cr.da_categoria("Muros"))
    assert muros.index("muros_gama_sat") == 5      # depois dos 5 do muro integrado (S.7b3) e antes dos do P.6c8a
    assert not d.valido(9.99) and d.valido(10.0) and d.valido(30.0) and not d.valido(30.01)


# --- padrão None e resolução ----------------------------------------------------------------------------------------
def test_padrao_none_e_resolucao_pelo_catalogo():
    assert Empuxo().gama_sat is None and Edificio("T").empuxo.gama_sat is None
    assert mu.Muro().gama_sat is None
    assert gama_sat_do_criterio() == 20.0
    proj, ed, _tipo, m = _com_muro()
    assert ed.empuxo.gama_sat is None
    assert mu.empuxo_efetivo(ed, m).gama_sat == 20.0                    # assinatura antiga (dois argumentos)
    assert mu.empuxo_efetivo(ed, m, proj).gama_sat == 20.0              # com projeto e sem sobrescrita
    assert ed.empuxo.gama_sat is None                                   # resolver não grava no edifício
    assert not _erros(proj) and not [p for p in validar(proj) if "empuxo" in p.caminho]


def test_resolucao_por_criterio_no_edificio_e_no_elemento():
    proj, ed, tipo, m = _com_muro()
    outro = mu.Muro(nome="M2", pontos=[(0.0, 20.0), (5.0, 20.0)])
    tipo.muros.append(outro)
    _definir(proj, 21.0, "edifício", ed.id)
    assert mu.empuxo_efetivo(ed, m, proj).gama_sat == 21.0
    assert mu.empuxo_efetivo(ed, m).gama_sat == 20.0                    # sem projeto: o catálogo
    _definir(proj, 22.0, "elemento", m.id)
    assert mu.empuxo_efetivo(ed, m, proj).gama_sat == 22.0              # o elemento vence o edifício
    assert mu.empuxo_efetivo(ed, outro, proj).gama_sat == 21.0
    _definir(proj, 19.5, "escritório")
    assert mu.empuxo_efetivo(ed, outro, proj).gama_sat == 21.0          # o edifício vence o escritório


def test_explicito_vence_o_criterio():
    proj, ed, _tipo, m = _com_muro()
    _definir(proj, 21.0, "edifício", ed.id)
    _definir(proj, 22.0, "elemento", m.id)
    ed.empuxo.gama_sat = 20.0                                           # valor do usuário no edifício
    assert mu.empuxo_efetivo(ed, m, proj).gama_sat == 20.0
    m.gama_sat = 19.0                                                   # o muro sobrepõe o edifício
    ed.empuxo.gama = 18.0
    assert mu.empuxo_efetivo(ed, m, proj).gama_sat == 19.0


# --- γsat ≥ γ com o valor resolvido ---------------------------------------------------------------------------------
def test_gama_sat_maior_que_gama_com_o_valor_resolvido():
    assert validar_empuxo(Empuxo(gama=20.5)) and validar_empuxo(Empuxo(gama=20.5))[0][0] == "empuxo.gama_sat"
    assert validar_empuxo(Empuxo(gama=20.5), gama_sat=21.0) == []
    assert validar_empuxo(Empuxo(gama=20.0)) == []                     # γsat = γ é aceito
    proj, ed, _tipo, m = _com_muro()
    ed.empuxo.gama = 20.5
    caminhos = [p.caminho for p in validar(proj) if p.caminho.endswith("empuxo.gama_sat")]
    assert caminhos == ["edificios[0].empuxo.gama_sat"]
    _definir(proj, 21.0, "edifício", ed.id)
    assert not [p for p in validar(proj) if "gama_sat" in p.caminho]
    # o muro sobrepõe γ: a relação usa o γsat resolvido no muro (o critério no elemento)
    m.gama = 21.5
    assert [p.caminho for p in _erros(proj)] == ["edificios[0].pavimentos[1].muros[0].gama_sat"]
    _definir(proj, 22.0, "elemento", m.id)
    assert not _erros(proj)
    # só o critério no muro, sem campo sobreposto: 18,0 < γ = 18,63 do edifício (padrão) também é erro do muro
    proj2, _ed2, _tipo2, m2 = _com_muro()
    _definir(proj2, 18.0, "elemento", m2.id)
    assert [p.caminho for p in _erros(proj2)] == ["edificios[0].pavimentos[1].muros[0].gama_sat"]
    _definir(proj2, 18.7, "elemento", m2.id)
    assert not _erros(proj2)


# --- arquivo e template ---------------------------------------------------------------------------------------------
def test_ida_e_volta_com_none_e_com_valor_explicito(tmp_path):
    proj, ed, _tipo, _m = _com_muro()
    _definir(proj, 21.0, "edifício", ed.id)
    lido = provisorio.de_dicionario(json.loads(json.dumps(provisorio.para_dicionario(proj))))
    assert lido.edificios[0].empuxo.gama_sat is None
    assert mu.empuxo_efetivo(lido.edificios[0], lido.edificios[0].pavimentos[1].muros[0], lido).gama_sat == 21.0
    lido2 = arquivo.abrir(arquivo.salvar(proj, tmp_path / "gsat.estr"))
    assert lido2.edificios[0].empuxo.gama_sat is None
    assert mu.empuxo_efetivo(lido2.edificios[0], lido2.edificios[0].pavimentos[1].muros[0], lido2).gama_sat == 21.0
    # arquivo gravado no P.6c7 com 20,0 explícito: continua 20,0 (valor do usuário), mesmo com critério 21,0
    bruto = provisorio.para_dicionario(proj)
    bruto["projeto"]["edificios"][0]["empuxo"]["gama_sat"] = 20.0
    lido3 = provisorio.de_dicionario(json.loads(json.dumps(bruto)))
    assert lido3.edificios[0].empuxo.gama_sat == 20.0
    assert mu.empuxo_efetivo(lido3.edificios[0], lido3.edificios[0].pavimentos[1].muros[0], lido3).gama_sat == 20.0


def test_template_deixa_none(tmp_path):
    proj, ed, _tipo, _m = _com_muro()
    ed.empuxo.gama_sat = 21.0
    destino = tpl.salvar(tpl.do_projeto(proj, ed), tmp_path / "t.json")
    assert tpl.ler(destino).edificio.empuxo.gama_sat is None


# --- tela -----------------------------------------------------------------------------------------------------------
def _janela(qtbot, gsat_edificio: float | None = None):
    from estructo_ui.janelas.edificio import JanelaEdificio
    p = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(p, Edificio("Torre", "Residencial", pavimentos=[
        Pavimento("Fundação", -1.0, 1.0, "Fundação"), Pavimento("Térreo", 0.0, 3.0, "Térreo")]))
    if gsat_edificio is not None:
        _definir(p, gsat_edificio, "edifício", e.id)
    j = JanelaEdificio(e, projeto=p)
    qtbot.addWidget(j)
    return j, e, p


def _digitar(campo, texto):
    campo.editor.setText(texto)
    campo.editor.textEdited.emit(texto)


def test_tela_campo_vazio_do_criterio(qtbot):
    j, e, _p = _janela(qtbot)
    campo = j.campos_empuxo["gama_sat"]
    assert campo.editor.text() == "" and j.empuxo().gama_sat is None
    assert j.gama_sat_do_criterio() == 20.0
    unidade = campo.unidade                                              # perfil de apresentação (kN/m³ ou tf/m³)
    esperado = "20,00 kN/m³" if unidade == "kN/m³" else f"{20.0 / 9.80665:.2f}".replace(".", ",") + " tf/m³"
    assert campo.editor.placeholderText() == f"do critério ({esperado})"
    assert "Muros: γsat padrão do aterro" in campo.editor.toolTip()
    _digitar(campo, "21" if unidade == "kN/m³" else "2,1")
    assert j.empuxo().gama_sat is not None and j.barra.botao_aplicar.isEnabled()
    _digitar(campo, "")                                                  # vazio volta ao critério
    assert j.empuxo().gama_sat is None and campo.valido()


def test_tela_dica_e_validacao_com_o_criterio_do_edificio(qtbot):
    j, e, _p = _janela(qtbot, 21.0)
    campo = j.campos_empuxo["gama_sat"]
    assert j.gama_sat_do_criterio() == 21.0
    if campo.unidade == "kN/m³":
        assert campo.editor.placeholderText() == "do critério (21,00 kN/m³)"
    gama = j.campos_empuxo["gama"]
    fator = 1.0 if gama.unidade == "kN/m³" else 1 / 9.80665
    _digitar(gama, f"{20.5 * fator:.4f}".replace(".", ","))            # 20,5 ≤ 21,0 do critério: aceito
    assert j.barra.botao_aplicar.isEnabled(), j.pendencias.text()
    _digitar(gama, f"{21.5 * fator:.4f}".replace(".", ","))            # 21,5 > 21,0: γsat < γ
    assert not j.barra.botao_aplicar.isEnabled() and "γsat" in j.pendencias.text()


def test_painel_do_muro_vazio_continua_do_edificio():
    from estructo_ui.janelas import elementos as jel
    prop = next(p for p in jel.DESCRICAO_MURO.propriedades if p.chave == "gama_sat")
    assert not prop.obrigatorio and "<b>Vazio</b> = o valor do edifício" in prop.ajuda
    assert math.isclose(mu.empuxo_efetivo(Edificio("T"), mu.Muro()).gama_sat, 20.0)
