"""P.13 (Análise): os diagnósticos do gerador, da checagem e do solver na Central de avisos. Oráculos por construção:

- muro integrado sem tensão admissível nem kv (S7-MURO-SOLO, erro do gerador, dado de solo faltando): erro grave
  ANA-S7-MURO-SOLO, ligado ao muro e à planta dele;
- topo do muro longe da laje (S7-MURO-TOPO, aviso do gerador): aviso ANA-S7-MURO-TOPO;
- erro do solver que não é consistência (S2-MATERIAL): erro, não grave;
- diagnóstico com id de planta: sem elemento, com a planta;
- mecanismo do solver: ANA-MECANISMO, erro grave, um por elemento dos nós do mecanismo;
- o mesmo diagnóstico em dois snapshots entra uma vez; a Central bloqueia o Processar só com erro grave.
"""
from __future__ import annotations

import pytest

from estructo import avisos as av
from estructo.analitico import central, portico
from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo import muros as mu


def _projeto(sigma=200.0, laje=True):
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Subsolo", 0.0, 3.0, "Subsolo")])
    pav = ed.pavimentos[0]
    m = mu.Muro(nome="M1", pontos=[(0.0, 0.0), (4.0, 0.0)], altura=3.0, altura_base=0.4, largura_base=2.0, ponta=0.3,
                espessura_topo=0.2, espessura_base=0.2, integrado=True, drenagem_eficaz=True, tensao_admissivel=sigma)
    pav.muros.append(m)
    if laje:
        pav.lajes.append(el.Laje("L1", contorno=[(0.0, 2.0), (4.0, 2.0), (4.0, 6.0), (0.0, 6.0)], espessura=0.12))
    return Projeto(edificios=[ed]), ed, pav, m


def _por_codigo(lista):
    return {a.codigo: a for a in lista}


def test_muro_sem_solo_e_erro_grave_ligado_ao_muro():
    proj, ed, pav, m = _projeto(sigma=None)
    s = portico.gerar(proj, ed)
    a = _por_codigo(central.avisos_de_analise(proj, ed, [s]))["ANA-S7-MURO-SOLO"]
    assert (a.gravidade, a.elemento_id, a.pavimento_id, a.origem) == (av.ERRO_GRAVE, m.id, pav.id, av.ANALISE)
    assert a.mensagem.startswith("Muro M1") and a.mensagem.endswith(".")
    assert av.bloqueia_processamento(central.avisos_de_analise(proj, ed, [s]))


def test_topo_livre_e_aviso_e_nao_bloqueia():
    proj, ed, pav, m = _projeto()
    lista = central.avisos_de_analise(proj, ed, [portico.gerar(proj, ed)])
    a = _por_codigo(lista)["ANA-S7-MURO-TOPO"]
    assert (a.gravidade, a.elemento_id, a.pavimento_id) == (av.AVISO, m.id, pav.id)
    assert all(x.codigo.startswith("ANA-") and x.gravidade == av.AVISO for x in lista)
    assert not av.bloqueia_processamento(lista)


def test_erro_do_solver_planta_e_repetidos():
    proj, ed, pav, _m = _projeto()
    d1 = ct.Diagnostico("erro", "S2-MATERIAL", "material sem módulo", "X9")
    d2 = ct.Diagnostico("aviso", "K2-DIAFRAGMA", "planta com aberturas", pav.id)
    lista = central.avisos_de_analise(proj, ed, [ss.Bloqueado([d1]), d1, d2, d2])
    assert [(a.codigo, a.gravidade, a.elemento_id, a.pavimento_id) for a in lista] == [
        ("ANA-S2-MATERIAL", av.ERRO, None, None), ("ANA-K2-DIAFRAGMA", av.AVISO, None, pav.id)]
    assert lista[0].mensagem == "Material sem módulo."


def test_mecanismo_vira_erro_grave_por_elemento():
    proj, ed, pav, m = _projeto()
    origem = (ct.OrigemAnalitica(m.id, 1, "casca", None, 0, 1, "teste"),)
    nos = [ct.NoAnalitico(n, x, y, 0.0, ct.TODOS_GL, "C1", pav.id, 0, origem)
           for n, x, y in (("A", 0, 0), ("B", 1, 0), ("C", 1, 1), ("D", 0, 1))]
    casca = ct.CascaAnalitica("S0", ("A", "B", "C", "D"), 0.2, "M", (("ELU", (1.0, 1.0)),), origem)
    snap = ct.com_hash(ct.AnalysisSnapshot(ct.VERSAO_ESQUEMA, 1, "h", "IV", "teste", (), tuple(nos), (), (),
                                           (ct.MaterialAnalitico("M", 30.0),), (), (), (ct.ConjuntoRigidez("ELU", "t"),),
                                           (), (ct.CasoAnalise("PP", "ELU"),), (), (), (), (casca,), ()))
    with pytest.raises(ss.MecanismoLocalizado) as e:
        ss.resolver_snapshot(snap, "PP")
    (a,) = central.avisos_de_analise(proj, ed, [e.value])
    assert (a.codigo, a.gravidade, a.elemento_id, a.pavimento_id) == ("ANA-MECANISMO", av.ERRO_GRAVE, m.id, pav.id)


def test_tipo_inesperado_recusa():
    proj, ed, _pav, _m = _projeto()
    with pytest.raises(TypeError):
        central.avisos_de_analise(proj, ed, ["texto"])


def test_montar_central_com_a_analise():
    proj, ed, _pav, _m = _projeto(sigma=None)
    c = av.montar_central(proj, ed, {av.ANALISE: [portico.gerar(proj, ed)]})
    assert c.bloqueia_processamento()
    assert any(a.codigo == "ANA-S7-MURO-SOLO" for a in c.avisos())


def test_bloqueado_do_solver_mantem_o_erro_grave_de_origem():
    """Revisão do S.9: o solver troca o erro do gerador por S2-SNAPSHOT; a Central volta ao código de origem (grave) e,
    com o snapshot junto, fica só a linha com a mensagem do gerador."""
    proj, ed, _pav, m = _projeto(sigma=None)
    s = portico.gerar(proj, ed)
    from estructo.analitico import cargas
    with pytest.raises(ss.Bloqueado) as e:
        ss.resolver_snapshot(cargas.carregar_portico(proj, ed, s), "PP")
    so = central.avisos_de_analise(proj, ed, [e.value])
    assert [(a.codigo, a.gravidade, a.elemento_id) for a in so if a.gravidade != av.AVISO] == [
        ("ANA-S7-MURO-SOLO", av.ERRO_GRAVE, m.id)]
    assert av.bloqueia_processamento(so)
    junto = central.avisos_de_analise(proj, ed, [s, e.value])
    graves = [a for a in junto if a.gravidade == av.ERRO_GRAVE]
    assert len(graves) == 1 and "tensão admissível" in graves[0].mensagem
    assert not [a for a in junto if a.codigo == "ANA-S2-SNAPSHOT"]


def test_graves_sao_erros_emitidos_como_erro():
    """Cada código de GRAVES sai como erro em algum ponto do gerador ou da checagem (sem entrada morta)."""
    import pathlib
    import re
    fonte = "".join(p.read_text(encoding="utf-8") for p in (pathlib.Path(__file__).resolve().parents[1] / "estructo" / "analitico").rglob("*.py"))
    for codigo in central.GRAVES:
        assert re.search(r'erro\(\s*"' + re.escape(codigo) + '"', fonte), codigo


def test_carga_fora_da_analise_chega_a_central_pelo_processamento(qtbot, monkeypatch):
    """Revisão do código (24/12/2026): a carga pontual lançada fora da laje não entra na grelha e o usuário tem de saber.
    O aviso fica preso à carga e à planta; o aviso de hipótese do modelo segue só no snapshot."""
    import estructo.analitico.central as ca
    from estructo import execucao_global as eg
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import andamento as ja
    from test_protensao_w1_processamento import _caso
    monkeypatch.setattr(ja.JanelaAndamento, "exec", ja.JanelaAndamento.executar_aqui)
    proj, ed, ter, v = _caso(L=5.0)
    v.protensao = el.PROTENSAO_VIGA[0]
    carga = el.CargaPontual(nome="CP1", pontos=[(2.5, 4.0)], permanente=[0.0, 0.0, 50.0, 0.0, 0.0])
    ter.cargas_pontuais.append(carga)
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.definir_projeto(proj)
    janela.processar_global(eg.DIMENSIONAR["vigas"], "Dimensionar vigas", ed)
    avisos = janela.central.por_origem.get(av.ANALISE, [])
    assert [a.codigo for a in avisos] == ["ANA-K4-PONTUAL-SEM-APOIO"]
    assert "CP1" in avisos[0].mensagem and ter.nome in avisos[0].mensagem
    assert (avisos[0].elemento_id, avisos[0].pavimento_id) == (carga.id, ter.id)
    assert ca.CARGA_FORA < ca.DO_GLOBAL


def test_aviso_do_portico_igual_ao_da_grelha_sai_uma_vez():
    from estructo.analitico import central
    grelha = ct.Diagnostico("aviso", "K3-ARTICULACAO-SEM-TRECHO", "V1: ignorada", "v1")
    portico = ct.Diagnostico("aviso", "K2-ARTICULACAO-SEM-TRECHO", "V1: ignorada", "v1")
    empuxo = ct.Diagnostico("aviso", "EMP-SEM-PILAR", "E1: nenhum pilar", "e1")
    lista = central.diagnosticos_do_global({"Tipo": (grelha,)}, (portico, empuxo, empuxo))
    assert [(d.codigo, d.elemento_id) for d in lista] == [("K3-ARTICULACAO-SEM-TRECHO", "v1"), ("EMP-SEM-PILAR", "e1")]
