"""P.6c7b (D-193 item 5; contrato S.7g da Análise): etapas construtivas do muro.

Oráculos independentes (contas à mão, sem o código):
- muro do exemplo L-INT (`test_muro_p6c1._lint`): H = 4,45 m, h = 0,25 m, então a altura útil do fuste é
  H − h = 4,45 − 0,25 = 4,20 m (o aterro até o topo do fuste);
- empuxo do edifício padrão (`Empuxo()`, P.6c7): q = 20 kPa (D-450, antes 10 kPa), sem nível d'água;
- a regra de herança é a das fases do MuroCalc (`murocalc/fases.py`, `valores`, só leitura): o campo None vale o da
  etapa anterior; a primeira parte do muro (aterro H − h, q e NA do empuxo efetivo, situação Permanente).
"""
import json
import math

import pytest

from estructo.modelo import arquivo
from estructo.modelo import arquivo_provisorio as provisorio
from estructo.modelo import comandos as cmd
from estructo.modelo import muros as mu
from estructo.modelo import pavimento_tipo as pt
from estructo.modelo.empuxo import Empuxo

from test_muro_p6c1 import _com_muro, _erros

E = mu.EtapaMuro


# --- padrões --------------------------------------------------------------------------------------------------------
def test_padroes():
    e = E("Cortina")
    assert (e.travado_pela_laje, e.altura_aterro, e.sobrecarga, e.nivel_agua, e.situacao) == (True, None, None, None,
                                                                                             None)
    assert mu.Muro().etapas == [] and mu.Muro().etapas is not mu.Muro().etapas
    assert mu.SITUACOES_ETAPA == ("Permanente", "Transitória")


def test_lista_vazia_vale_uma_etapa_unica_travada():
    """Sem etapas: "Única", travada, aterro 4,45 − 0,25 = 4,20 m, q = 20 kPa e sem NA (empuxo padrão, D-450), Permanente."""
    proj, ed, _tipo, m = _com_muro()
    (u,) = mu.etapas_efetivas(ed, m)
    assert u == E("Única", True, pytest.approx(4.20, abs=1e-12), 20.0, None, "Permanente")
    assert not _erros(proj)


# --- herança --------------------------------------------------------------------------------------------------------
def test_heranca_etapa_a_etapa():
    """Edifício com NA na cota −1,00 e q = 10; o muro sobrepõe q = 15 kPa. Três etapas:

    | etapa   | travada | aterro (m)        | q (kPa)       | NA (m)        | situação              |
    |---------|---------|-------------------|---------------|---------------|-----------------------|
    | Cortina | não     | 2,00 (própria)    | 15 (do muro)  | −1,00 (edif.) | Transitória (própria) |
    | Laje    | sim     | 2,00 (Cortina)    | 0 (própria)   | −0,50 (própr.)| Transitória (Cortina) |
    | Final   | sim     | 4,20 (própria)    | 0 (Laje)      | −0,50 (Laje)  | Permanente (própria)  |

    O q = 0 da Laje é valor, não herança (só None herda). O nome e o travamento não herdam."""
    proj, ed, _tipo, m = _com_muro(sobrecarga=15.0)
    ed.empuxo = Empuxo(nivel_agua=-1.0)
    m.etapas = [E("Cortina", False, 2.0, None, None, "Transitória"),
                E("Laje", True, None, 0.0, -0.5, None),
                E("Final", True, 4.20, None, None, "Permanente")]
    assert not _erros(proj)
    efetivas = mu.etapas_efetivas(ed, m)
    assert efetivas == [E("Cortina", False, 2.0, 15.0, -1.0, "Transitória"),
                        E("Laje", True, 2.0, 0.0, -0.5, "Transitória"),
                        E("Final", True, 4.20, 0.0, -0.5, "Permanente")]
    assert m.etapas[1].altura_aterro is None and m.etapas[2].sobrecarga is None      # o muro não muda
    efetivas[0].altura_aterro = 9.0
    assert m.etapas[0].altura_aterro == 2.0                                         # cópias


def test_primeira_etapa_toda_herdada_do_muro():
    """Etapa só com nome: aterro 4,20 m, q e NA do edifício (q = 12, NA = −2,00), Permanente."""
    _proj, ed, _tipo, m = _com_muro()
    ed.empuxo = Empuxo(sobrecarga=12.0, nivel_agua=-2.0)
    m.etapas = [E("Única etapa", False)]
    assert mu.etapas_efetivas(ed, m) == [E("Única etapa", False, pytest.approx(4.20, abs=1e-12), 12.0, -2.0,
                                           "Permanente")]


# --- validação: um caso por regra -----------------------------------------------------------------------------------
@pytest.mark.parametrize("etapas, caminho", [
    ([E("")], "etapas[0].nome"),                                         # nome vazio
    ([E("  ")], "etapas[0].nome"),                                       # só espaços
    ([E("A"), E("A")], "etapas[1].nome"),                                # nome repetido
    ([E("A", altura_aterro=-0.01)], "etapas[0].altura_aterro"),          # abaixo de 0
    ([E("A", altura_aterro=4.21)], "etapas[0].altura_aterro"),           # acima de H − h = 4,20
    ([E("A", altura_aterro=float("nan"))], "etapas[0].altura_aterro"),
    ([E("A", sobrecarga=-0.01)], "etapas[0].sobrecarga"),
    ([E("A", nivel_agua=float("inf"))], "etapas[0].nivel_agua"),         # NA não finito
    ([E("A", nivel_agua=float("nan"))], "etapas[0].nivel_agua"),
    ([E("A", situacao="Provisória")], "etapas[0].situacao"),             # situação desconhecida
    ([E("A", travado_pela_laje="sim")], "etapas[0].travado_pela_laje"),
    (["A"], "etapas[0]"),                                                # não é etapa
])
def test_validacao_por_regra(etapas, caminho):
    proj, _ed, _tipo, _m = _com_muro(etapas=etapas)
    (p,) = _erros(proj)
    assert p.caminho.endswith(f"muros[0].{caminho}")


def test_limites_aceitos():
    """Aterro 0 e H − h = 4,20 m aceitos; q = 0; NA negativo; as duas situações."""
    proj, _ed, _tipo, _m = _com_muro(etapas=[E("A", altura_aterro=0.0, sobrecarga=0.0, nivel_agua=-3.0,
                                               situacao="Transitória"),
                                             E("B", altura_aterro=4.20, situacao="Permanente")])
    assert not _erros(proj)


# --- arquivo --------------------------------------------------------------------------------------------------------
def _etapas_exemplo():
    return [E("Cortina", False, 2.0, 5.0, None, "Transitória"), E("Laje", True, None, None, -0.5, None)]


def test_ida_e_volta_json_e_sqlite(tmp_path):
    proj, _ed, _tipo, m = _com_muro(etapas=_etapas_exemplo())
    assert not _erros(proj)
    lido = provisorio.de_dicionario(json.loads(json.dumps(provisorio.para_dicionario(proj))))
    (m1,) = lido.edificios[0].pavimentos[1].muros
    assert m1 == m and all(isinstance(e, E) for e in m1.etapas)
    lido2 = arquivo.abrir(arquivo.salvar(proj, tmp_path / "etapas.estr"))
    (m2,) = lido2.edificios[0].pavimentos[1].muros
    assert m2.etapas == _etapas_exemplo()


def test_arquivo_antigo_sem_o_campo():
    proj, _ed, _tipo, _m = _com_muro(etapas=_etapas_exemplo())
    bruto = provisorio.para_dicionario(proj)
    (dm,) = [x for p in bruto["projeto"]["edificios"][0]["pavimentos"] for x in p.get("muros", [])]
    del dm["etapas"]
    (m,) = provisorio.de_dicionario(json.loads(json.dumps(bruto))).edificios[0].pavimentos[1].muros
    assert m.etapas == []
    dm["etapas"] = [{"nome": "A", "kv": 1.0}]                     # campo desconhecido: leitura estrita
    with pytest.raises(provisorio.ArquivoInvalido):
        provisorio.de_dicionario(json.loads(json.dumps(bruto)))


def test_etapas_na_excecao_da_ocorrencia():
    """H.3: a exceção lida do arquivo traz as etapas como dicionários; a ocorrência resolvida as tem como `EtapaMuro`."""
    _proj, _ed, tipo, m = _com_muro()
    m.excecoes = {pt.chave(tipo.id, 2): {"etapas": [{"nome": "Cortina", "travado_pela_laje": False}]}}
    assert pt.resolver(m, tipo.id, 2).etapas == [E("Cortina", False)]
    assert pt.resolver(m, tipo.id, 1).etapas == []


# --- comando de domínio ---------------------------------------------------------------------------------------------
def test_comando_alterar_e_desfazer():
    proj, ed, tipo, _m = _com_muro()
    h = cmd.Historico(proj)
    h.executar(cmd.alterar(ed, "M1", etapas=_etapas_exemplo()))
    assert tipo.muros[0].etapas == _etapas_exemplo()
    h.desfazer()
    assert tipo.muros[0].etapas == []
    h.refazer()
    assert tipo.muros[0].etapas == _etapas_exemplo()
    with pytest.raises(cmd.ComandoRecusado):
        h.executar(cmd.alterar(ed, "M1", etapas=[E("A", altura_aterro=5.0)]))      # > H − h: recusado
    assert tipo.muros[0].etapas == _etapas_exemplo()


# --- tela -----------------------------------------------------------------------------------------------------------
def _muro_simples():
    return mu.Muro(nome="M1", pontos=[(0.0, 0.0), (10.0, 0.0)], altura=3.0, altura_base=0.30)   # H − h = 2,70


def test_janela_de_etapas(qtbot):
    """A tabela: célula vazia = herda (o herdado em cinza); nome repetido e aterro acima de H − h desligam o OK."""
    from estructo.modelo import Edificio
    from estructo_ui.janelas.etapas_muro import COLUNAS, JanelaEtapasMuro
    ed = Edificio("T")
    m = _muro_simples()
    j = JanelaEtapasMuro(m, ed)
    qtbot.addWidget(j)
    assert [j.tabela.horizontalHeaderItem(i).text() for i in range(j.tabela.columnCount())] == list(COLUNAS)
    assert j.tabela.rowCount() == 0 and not j.barra.botao_aplicar.isEnabled()
    j.adicionar()
    j.adicionar()
    assert [c["nome"].text() for c in j.linhas] == ["Etapa 1", "Etapa 2"]
    assert j.linhas[0]["altura_aterro"].editor.placeholderText() == "2,700"         # H − h herdado
    assert j.linhas[0]["nivel_agua"].editor.placeholderText() == "sem água"
    j.linhas[0]["travado_pela_laje"].setChecked(False)
    a = j.linhas[0]["altura_aterro"].editor
    a.setText("1,5")
    a.textEdited.emit("1,5")
    assert j.linhas[1]["altura_aterro"].editor.placeholderText() == "1,500"         # herda da Etapa 1
    assert j.barra.botao_aplicar.isEnabled()
    assert j.etapas() == [E("Etapa 1", False, 1.5), E("Etapa 2", True)]
    j.linhas[1]["nome"].setText("Etapa 1")
    assert not j.barra.botao_aplicar.isEnabled() and "repetido" in j.erros.text()
    j.linhas[1]["nome"].setText("Laje")
    a.setText("2,8")
    a.textEdited.emit("2,8")                                                        # > 2,70
    assert not j.linhas[0]["altura_aterro"].valido() and not j.barra.botao_aplicar.isEnabled()
    a.setText("")
    a.textEdited.emit("")
    j.linhas[1]["situacao"].setCurrentIndex(j.linhas[1]["situacao"].findData("Transitória"))
    j.linhas[1]["situacao"].escolhaAlterada.emit("Transitória")
    assert j.etapas() == [E("Etapa 1", False), E("Laje", True, situacao="Transitória")]
    j.remover(0)
    assert j.etapas() == [E("Laje", True, situacao="Transitória")]


from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo)


def test_painel_do_muro_etapas_com_desfazer(janela_planta, monkeypatch):
    """Grupo Etapas construtivas com o resumo e o botão "Etapas…"; o OK da tabela aplica pelo `alterar`, uma ação só
    no Ctrl+Z."""
    from estructo_ui.janelas import elementos as jel
    from estructo_ui.janelas import etapas_muro as jem
    janela, _planta, ed, tipo = janela_planta
    m1 = mu.Muro(nome="M1", pontos=[(30.0, 40.0), (40.0, 40.0)])
    assert janela._executar_dominio(cmd.criar(ed, m1, tipo.id))
    janela._ao_clicar_no_3d(m1.id, False)
    grupos = {p.chave: p.grupo for p in jel.DESCRICAO_MURO.propriedades}
    assert grupos["etapas"] == "Etapas construtivas" and "Etapas construtivas" in janela.inspector.grupos
    assert janela.inspector.campos["etapas"].text() == "Única, travada pela laje"
    botao = janela.inspector.findChild(object, f"acao_etapas_{jel.ACAO_ETAPAS_MURO}")
    assert botao is not None and botao.text() == "Etapas…"

    def exec_falso(dialogo):
        dialogo.adicionar()
        dialogo.adicionar()
        dialogo.linhas[0]["travado_pela_laje"].setChecked(False)
        dialogo.linhas[0]["nome"].setText("Cortina")
        return 1
    monkeypatch.setattr(jem.JanelaEtapasMuro, "exec", exec_falso)
    n = janela.pilha_desfazer.count()
    botao.click()
    m = tipo.muros[0]
    assert m.etapas == [E("Cortina", False), E("Etapa 2", True)]
    assert janela.pilha_desfazer.count() == n + 1                                  # uma ação só
    assert janela.inspector.campos["etapas"].text() == "2 etapas, 1 em balanço"
    janela.pilha_desfazer.undo()
    assert tipo.muros[0].etapas == []
    janela.pilha_desfazer.redo()
    assert [e.nome for e in tipo.muros[0].etapas] == ["Cortina", "Etapa 2"]
    assert math.isclose(mu.etapas_efetivas(ed, tipo.muros[0])[0].altura_aterro, 3.0 - 0.30)


def test_resumo_etapas():
    from estructo_ui.janelas.elementos import resumo_etapas
    assert resumo_etapas([]) == "Única, travada pela laje"
    assert resumo_etapas([E("A")]) == "1 etapa, todas travadas pela laje"
    assert resumo_etapas([E("A", False), E("B", False), E("C")]) == "3 etapas, 2 em balanço"
