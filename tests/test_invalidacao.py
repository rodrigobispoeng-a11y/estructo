"""H.4b (= G.1): diferenças alimentando a invalidação (PRC-03, PRC-04, PLANEJAMENTO 8.3, D-16).

Oráculo: as plantas afetadas e o estado das folhas esperados são escritos à mão a partir do modelo
de teste (P1 e P2 da Fundação ao Tipo; V1, V2, L1 e A1 no Tipo).
"""
import pytest

from estructo import processamento as prc
from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cmd
from estructo.modelo import invalidacao as inv
from estructo.modelo.emissao import ATUALIZAR, EM_EDICAO, EMITIDA, Folha, emitir
from tests.test_elementos_fisicos import _modelo, _pav


@pytest.fixture
def ctx():
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    f1, f2 = Folha("Formas — Tipo"), Folha("Armação — V1")
    emitir(f1, "08/11/2026")
    e.folhas += [f1, f2]
    prc.registrar_global(e, e.processamento, proj.revisao, "08/11/2026", proj.criterios)
    return proj, e, cmd.Historico(proj), _pav(e, "Tipo")


def _ids_plantas(e, *nomes):
    return sorted(_pav(e, n).id for n in nomes)


def test_viga_alterada_invalida_a_planta_e_as_folhas(ctx):
    proj, e, h, tipo = ctx
    assert prc.plantas_alteradas(e, e.processamento, proj.criterios) == []
    h.executar(cmd.alterar(e, tipo.vigas[0].id, h=0.6))
    ultima = h.invalidacoes[-1]
    assert ultima.plantas == (tipo.id,) and ultima.global_obrigatorio
    assert [f.status for f in e.folhas] == [ATUALIZAR, EM_EDICAO]      # PRC-04
    assert ultima.folhas_desatualizadas == 2 and ultima.folhas_para_atualizar == (e.folhas[0].id,)
    # o plano do D.2P concorda: a planta mudou desde o global
    assert tipo.id in prc.plantas_alteradas(e, e.processamento, proj.criterios)


def test_pilar_invalida_todas_as_plantas_por_onde_passa(ctx):
    proj, e, h, _ = ctx
    p1 = e.pilares[0]
    h.executar(cmd.alterar(e, p1.id, morre_pavimento_id=_pav(e, "Cobertura").id))
    # oráculo: passava por Fundação, Térreo e Tipo; agora também pela Cobertura
    assert list(h.invalidacoes[-1].plantas) == _ids_plantas(e, "Fundação", "Térreo", "Tipo", "Cobertura")


def test_desfazer_tambem_invalida_e_nao_volta_a_emitida(ctx):
    proj, e, h, tipo = ctx
    h.executar(cmd.alterar(e, tipo.vigas[0].id, h=0.6))
    h.desfazer()
    assert h.invalidacoes[-1].plantas == (tipo.id,)
    assert e.folhas[0].status == ATUALIZAR          # hipótese conservadora


def test_recusa_nao_invalida(ctx):
    proj, e, h, tipo = ctx
    with pytest.raises(cmd.ComandoRecusado):
        h.executar(cmd.alterar(e, tipo.vigas[0].id, h=0.0))
    assert h.invalidacoes == [] and e.folhas[0].status == EMITIDA


def test_criar_e_apagar_invalidam_a_planta(ctx):
    from estructo.modelo import elementos as el
    proj, e, h, tipo = ctx
    terreo = _pav(e, "Térreo")
    h.executar(cmd.criar(e, el.Laje("LT1", contorno=[(0, 0), (2, 0), (2, 2), (0, 2)]), terreo.id))
    assert h.invalidacoes[-1].plantas == (terreo.id,)
    h.executar(cmd.apagar(e, [tipo.aberturas[0].id]))
    assert h.invalidacoes[-1].plantas == (tipo.id,)


# --- achados do revisor (rodada 1) --------------------------------------------------------------
def test_plano_conta_as_folhas_que_ja_passaram_a_atualizar(ctx):
    proj, e, h, tipo = ctx
    h.executar(cmd.alterar(e, tipo.vigas[0].id, h=0.6))
    plano = prc.montar_plano(e, e.processamento, criterios=proj.criterios)
    assert (plano.folhas_desatualizadas, plano.folhas_a_atualizar) == (2, 1)


def test_desfazer_ate_o_global_libera_o_processamento_mas_nao_a_folha(ctx):
    proj, e, h, tipo = ctx
    h.executar(cmd.alterar(e, tipo.vigas[0].id, h=0.6))
    assert h.invalidacoes[-1].global_obrigatorio
    h.desfazer()
    ultima = h.invalidacoes[-1]
    assert not ultima.global_obrigatorio                     # conteúdo igual ao do último global (8.3)
    assert prc.plantas_alteradas(e, e.processamento, proj.criterios) == []
    assert e.folhas[0].status == ATUALIZAR                   # D-21


def test_refazer_invalida(ctx):
    proj, e, h, tipo = ctx
    h.executar(cmd.alterar(e, tipo.vigas[0].id, h=0.6))
    h.desfazer()
    h.refazer()
    assert h.invalidacoes[-1].plantas == (tipo.id,) and h.invalidacoes[-1].global_obrigatorio


def test_pilar_encurtado_e_apagado_com_propagacao(ctx):
    proj, e, h, tipo = ctx
    p1 = e.pilares[0]
    h.executar(cmd.alterar(e, p1.id, morre_pavimento_id=_pav(e, "Tipo").id))
    # D-590: o pilar chega à planta Tipo (topo 3,00): a V1 continua apoiada em P1.
    # oráculo: antes Fundação, Térreo, Tipo e Cobertura; depois Fundação, Térreo e Tipo → as quatro
    assert list(h.invalidacoes[-1].plantas) == _ids_plantas(e, "Fundação", "Térreo", "Tipo", "Cobertura")


def test_apagar_com_propagacao_marca_as_plantas(ctx):
    proj, e, h, tipo = ctx
    h.executar(cmd.apagar(e, [e.pilares[1].id], propagar=True))   # V1 perde o apoio em P2
    # D-590: P2 tem lances que chegam ao Térreo, ao Tipo e à Cobertura
    assert list(h.invalidacoes[-1].plantas) == _ids_plantas(e, "Fundação", "Térreo", "Tipo", "Cobertura")


def test_excecao_de_ocorrencia_invalida(ctx):
    from estructo.modelo import pavimento_tipo as pt
    proj, e, h, tipo = ctx
    h.executar(pt.alterar_ocorrencia(e, tipo.vigas[0].id, tipo.id, 3, h=0.6))
    assert h.invalidacoes[-1].plantas == (tipo.id,)


def test_janela_do_edificio_marca_as_folhas(qapp, ctx):
    import copy

    from estructo_ui.janelas.edificio import SubstituirEdificio
    proj, e, h, tipo = ctx
    novo = copy.deepcopy(e)
    _pav(novo, "Tipo").pe_direito = 3.00            # pé-direito: muda a forma (D-16)
    _pav(novo, "Cobertura").cota = 27.0
    comando = SubstituirEdificio(proj, e, novo)
    comando.redo()
    assert e.folhas[0].status == ATUALIZAR
    comando.undo()
    assert e.folhas[0].status == ATUALIZAR           # D-21: desfazer não devolve "Emitida"
