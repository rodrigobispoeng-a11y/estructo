"""D-4611: o edifício misto, com todas as ferramentas liberadas e sem mudar a natureza do que já existe.

Oráculo: a decisão do Eng. Rodrigo (02/01/2027, «Deixe tudo liberado nesse caso») e, no cálculo, o próprio edifício de concreto, pré-moldado
ou metálico equivalente.
"""
from dataclasses import fields

import pytest

from estructo.analitico import estabilidade_limites as li
from estructo.analitico import estabilidade_pre_moldada as e7
from estructo.analitico import portico as pt
from estructo.analitico import vento_cobertura as vcb
from estructo.aplicacao import catalogo
from estructo.modelo import barras_de_aco as ba
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.modelo import pre_moldado as pm
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from estructo.modelo.revisoes import calcular_hash
from estructo.processamento import assinatura_edificio
from estructo_ui.ferramentas_metalicas import fora_do_edificio
from estructo_ui.janela_principal import JanelaPrincipal
from tests.test_edificio_metalico_met20a import _edificio, _projeto
from tests.test_estabilidade_pre_moldada_pre7 import _fatores
from tests.test_peca_pre_moldada_pre4 import portico

W = "W 310 × 38,7"


def _elementos(e):
    return [*e.pilares, *(v for p in e.pavimentos for v in p.vigas)]


def _virar_misto(e):
    antes, e.tipo_estrutura = e.tipo_estrutura, pm.MISTA
    pm.preparar_misto(e, antes)


def _calculo(snap):
    """O que o solver lê: tudo, menos o que identifica o arquivo de origem."""
    return {f.name: getattr(snap, f.name) for f in fields(snap) if f.name in ("nos", "barras", "secoes", "materiais", "casos", "parametros")}


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def test_no_misto_nenhum_comando_fica_de_fora(janela):
    janela.definir_projeto(_projeto(_edificio(tipo=pm.MISTA)))
    ids = {c.id for c in janela.registro.todos()}
    assert fora_do_edificio(janela.projeto.edificios[0], ids) == janela.registro.fora_do_tipo == frozenset()
    assert all(janela.registro.disponivel(i) for i in ids if not janela.registro.obter(i).funcionalidade)
    assert all(a.isVisible() for a in janela.acoes_etapa.values())
    assert pm.FUNCIONALIDADE in janela.projeto.funcionalidades
    assert not janela._em_edificio_metalico()                  # a viga nova do «Viga» sai em concreto


def test_arquivo_assinatura_e_criterios():
    e = _edificio(tipo=pm.MISTA)
    p = _projeto(e)
    assert pm.validar(e) == [] and de_dicionario(para_dicionario(p)).edificios[0].tipo_estrutura == pm.MISTA
    assert pm.criterios_de_outro_tipo(pm.MISTA) == ()
    antes = assinatura_edificio(e), calcular_hash(p, e)
    e.pre_moldado.viga.fck = 60.0
    assert assinatura_edificio(e) != antes[0] and calcular_hash(p, e) != antes[1]
    meio = assinatura_edificio(e)
    e.vento.cobertura = not e.vento.cobertura
    assert assinatura_edificio(e) != meio


def test_o_concreto_que_vira_misto_tem_o_mesmo_portico():
    p, e = portico(pm.MOLDADA_NO_LOCAL)
    antes = _calculo(pt.gerar(p, e))
    _virar_misto(e)
    assert all(x.moldada_no_local for x in _elementos(e)) and pc.pecas(e, p.criterios) == []
    assert _calculo(pt.gerar(p, e)) == antes
    assert e7.limites_de_deslocamento(e, p.criterios) is li.NBR_6118 and not e7.usa_gama_z_inteiro(e, p.criterios)


def test_o_pre_moldado_que_vira_misto_tem_o_mesmo_portico_e_as_mesmas_pecas():
    p, e = portico()
    antes, pecas = _calculo(pt.gerar(p, e)), pc.pecas(e, p.criterios)
    limites = e7.limites_de_deslocamento(e, p.criterios)
    _virar_misto(e)
    assert pecas and pc.pecas(e, p.criterios) == pecas and _calculo(pt.gerar(p, e)) == antes
    assert e7.limites_de_deslocamento(e, p.criterios) == limites and limites is not li.NBR_6118


def test_viga_pre_moldada_sobre_pilar_moldado_no_local():
    """NBR 9062, Anexo A, só na viga (0,50); o pilar fica com a rigidez da NBR 6118 (0,8) e com a majoração axial do edifício de concreto."""
    p, e = portico(pm.MOLDADA_NO_LOCAL)
    _virar_misto(e)
    for v in e.pavimentos[1].vigas:
        v.moldada_no_local = False
    snap = pt.gerar(p, e)
    assert _fatores(snap, e, "viga") == {0.50} and _fatores(snap, e, "pilar") == {0.80}
    assert next(x.valor for x in snap.parametros if x.chave == "portico_mulaxi") == 3.0
    assert e7.limites_de_deslocamento(e, p.criterios) is not li.NBR_6118
    assert {x.elemento for x in pc.pecas(e, p.criterios)} == {pc.VIGA}


def test_aco_do_pre_moldado_deixa_de_ser_peca_e_o_marcado_a_mao_e_avisado():
    p, e = portico()
    v = e.pavimentos[1].vigas[0]
    v.perfil = W
    el.sincronizar_perfil(v)
    _virar_misto(e)
    assert v.moldada_no_local and not any(x.moldada_no_local for x in e.pilares)
    assert ba.avisos_da_central(p, e) == []                    # sem o ACO-02 nem o ACO-03 dos outros tipos
    v.moldada_no_local = False
    aviso, = ba.avisos_da_central(p, e)
    assert aviso.codigo == "ACO-02" and v.nome in aviso.mensagem


def test_o_vento_da_cobertura_vale_no_misto():
    e = _edificio(tipo=pm.MOLDADA_NO_LOCAL)
    e.vento.cobertura = True
    e.vento.v0 = 30.0
    assert not vcb.ligado(e)
    e.tipo_estrutura = pm.MISTA
    assert vcb.ligado(e)


@pytest.mark.parametrize("tipo, no_local", [(pm.MISTA, True), (pm.PRE_MOLDADA, False), (pm.MOLDADA_NO_LOCAL, False)])
def test_viga_e_pilar_novos(tipo, no_local):
    from estructo_ui.janelas import elementos as jel
    e = _edificio(tipo=tipo)
    novos = [catalogo.criar_pilar(e, 0.0, 0.0), catalogo.criar_viga(e, e.pavimentos[1].id, [[0.0, 0.0], [5.0, 0.0]])]
    assert all(x.objeto.moldada_no_local is no_local for d in novos for x in d.criados)
    assert jel.novo_pilar(e).moldada_no_local is no_local and jel.nova_viga(e.pavimentos[1], None, e).moldada_no_local is no_local


def test_dados_do_edificio_troca_para_misto_e_desfaz(janela, qtbot):
    from estructo_ui.janelas.edificio import JanelaEdificio, SubstituirEdificio
    p, e = portico(pm.MOLDADA_NO_LOCAL)
    janela.definir_projeto(p)
    viga = e.pavimentos[1].vigas[0]
    d = JanelaEdificio(e, None, p)
    qtbot.addWidget(d)
    d.tipo_estrutura.setCurrentText(pm.MISTA)
    assert d.abas.isTabVisible(d.abas.indexOf(d.aba_pre_moldados)) and not d.vento_cobertura.isHidden()
    janela._configurar(SubstituirEdificio(p, e, d.edificio()))
    assert pm.e_misto(e) and viga is e.pavimentos[1].vigas[0] and all(x.moldada_no_local for x in _elementos(e))
    assert janela.registro.disponivel("lajes.alveolar") and janela.registro.disponivel("metalica.tesoura")
    janela.pilha_configuracoes.undo()
    assert e.tipo_estrutura == pm.MOLDADA_NO_LOCAL and not any(x.moldada_no_local for x in _elementos(e))
    assert janela.registro.fora_do_tipo


def _campos_da_viga(e, v):
    from estructo_ui.janelas import elementos as jel
    a = jel.AtributosViga(v, e.pavimentos[1])
    d = jel.descricao_viga(e, [a])
    valores = {p.chave: a.get(p.chave) for p in d.propriedades}
    return set(valores) - jel.AtributosViga.ocultos_para(valores)


def test_propriedades_da_viga_de_concreto_pre_moldada_e_de_aco():
    """Os campos à vista no misto são os da mesma viga no edifício do tipo dela, mais a marca e a série."""
    _p, e = portico(pm.PRE_MOLDADA)
    v = e.pavimentos[1].vigas[0]
    pre = _campos_da_viga(e, v)
    e.tipo_estrutura = pm.MISTA
    assert {"moldada_no_local", "secao_peca", "capa_h", "alca_ponta"} <= pre and _campos_da_viga(e, v) == pre | {"perfil_familia"}
    v.moldada_no_local = True
    concreto = _campos_da_viga(e, v)
    assert {"moldada_no_local", "perfil_familia", "b", "h"} <= concreto and not concreto & set(el.VIGA_PECA)
    v.perfil = W
    el.sincronizar_perfil(v)
    aco = _campos_da_viga(e, v)
    e.tipo_estrutura = pm.METALICA
    assert aco == _campos_da_viga(e, v) | {"moldada_no_local"} and "perfil" in aco


def _sem_pecas(e):
    return all(x.moldada_no_local for x in _elementos(e)) and not pm.segue_a_9062(e) and pc.pecas(e) == []


def test_viga_nova_do_tqs():
    from estructo.tqs import atualizar_original as ao
    from estructo.tqs import ida
    from tests import test_tqs_atualizar_original_pb4 as pb4
    e = pb4.origem()
    _virar_misto(e)
    base, novo = ida.pacote(e), pb4._montado_de(e)
    novo.tipo_estrutura = pm.MOLDADA_NO_LOCAL
    for x in _elementos(novo):
        x.moldada_no_local = False                             # o edifício lido do TQS não traz a marca
    pb4._pav(novo, "Cobertura").vigas.append(el.Viga("VC2", b=0.2, h=0.4, pontos=[(5.0, 0.0), (4.895, 4.0)]))
    pb4._executar(e, ao.planejar(e, base, ida.pacote(novo), novo).diferenca)
    assert "VC2" in {x.nome for x in _elementos(e)} and _sem_pecas(e)


def test_viga_nova_do_tekla():
    import copy

    from tests import test_tekla_atualizar as tk
    e = tk.edificio_metalico()
    _virar_misto(e)
    lido, antes = tk._ler(e), len(_elementos(e))
    nova = copy.deepcopy(tk._da(lido, "V1", "Viga")[0])
    tk._mover(nova, 0.0, 2500.0, 0.0)
    nova.update(id="", tipo="", pavimento="", base=None, nome="BEAM", guid="x")
    lido["pecas"].append(nova)
    tk._aplicar(e, lido)
    assert len(_elementos(e)) == antes + 1 and _sem_pecas(e)


def test_pecas_novas_do_ifc_revisado(tmp_path):
    from tests import test_ifc_revisado_as2d as ifc
    e, h = ifc._primeira(tmp_path, lambda a: ifc._obra(a, t={0: 16.0, 1: 16.0, 2: 16.0}))
    _virar_misto(e)
    antes = {x.id for x in _elementos(e)}
    ifc._revisar(e, h, ifc._crua(tmp_path, lambda a: ifc._obra(a, t={0: 19.0, 1: 16.0, 2: 16.0}, sem=(1,), extra=True)))
    assert {x.id for x in _elementos(e)} - antes and _sem_pecas(e)


def test_broca_nao_devolve_a_majoracao():
    p, e = portico()
    _virar_misto(e)
    assert e7.sem_majoracao_axial(e, p.criterios)
    e.pilares.append(el.Pilar("BR1", estaca_broca=True, moldada_no_local=True))
    assert e7.sem_majoracao_axial(e, p.criterios)
    e.pilares[0].moldada_no_local = True
    assert not e7.sem_majoracao_axial(e, p.criterios)
