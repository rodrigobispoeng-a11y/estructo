"""MS.5d (12/12/2026, Eng. Rodrigo, cartão «Fazer a conferência do modelador como o TQS, fora do comando?»: «Como o
TQS, em segundo plano»). Com `Historico.conferir_depois`, o comando do usuário confere só os elementos que cria ou
altera; o que depende dos outros (abertura fora da laje, consistência da planta) aparece na validação que vem depois e
bloqueia o processamento, não a edição. O comando da IA continua com a recusa completa."""
import copy

import pytest

from estructo.modelo import ERRO, Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from tests.test_elementos_fisicos import _modelo, _pav


@pytest.fixture
def ctx():
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    h = cmd.Historico(proj)
    h.conferir_depois = True
    return proj, e, h


def _ids(e, nome_pav="Tipo"):
    pav = _pav(e, nome_pav)
    return {x.nome: x.id for x in (*pav.vigas, *pav.lajes, *pav.aberturas)} | {p.nome: p.id for p in e.pilares}


def test_relacao_com_outros_elementos_fica_para_a_validacao_de_depois(ctx):
    proj, e, h = ctx
    ids = _ids(e)
    h.executar(cmd.mover(e, [ids["A1"]], 20.0, 0.0))          # abertura sai da laje: o comando passa
    assert h.pode_desfazer
    assert h.problemas() is None                               # a validação do projeto inteiro ainda não veio
    h.validar_agora()
    erros = [p.mensagem for p in h.problemas() if p.severidade == ERRO]
    assert any("sai do contorno" in m for m in erros)          # e aparece nela (bloqueia o processamento)
    assert proj.incompleto()
    h.desfazer()
    assert not proj.incompleto()


def test_erro_do_proprio_elemento_continua_recusado(ctx):
    proj, e, h = ctx
    ids = _ids(e)
    antes = copy.deepcopy(e)
    rev = proj.revisao
    tipo = _pav(e, "Tipo")
    with pytest.raises(cmd.ComandoRecusado, match="nome de viga repetido"):
        h.executar(cmd.criar(e, el.Viga("V1", pontos=[(0, 0), (1, 0)]), tipo.id))
    with pytest.raises(cmd.ComandoRecusado, match="espessura"):
        h.executar(cmd.alterar(e, ids["L1"], espessura=0.0))
    with pytest.raises(cmd.ComandoRecusado):
        h.executar(cmd.alterar(e, e.pilares[0].id, lances=None))   # conferência que quebra: volta tudo
    assert e == antes and proj.revisao == rev and not h.pode_desfazer


def test_comando_da_ia_continua_com_a_recusa_completa(ctx):
    _proj, e, h = ctx
    ids = _ids(e)
    antes = copy.deepcopy(e)
    with pytest.raises(cmd.ComandoRecusado, match="sai do contorno"):
        h.executar(cmd.mover(e, [ids["A1"]], 20.0, 0.0), origem="IA: teste")
    assert e == antes


def test_sem_conferir_depois_a_recusa_e_a_de_antes(ctx):
    _proj, e, h = ctx
    h.conferir_depois = False
    with pytest.raises(cmd.ComandoRecusado, match="sai do contorno"):
        h.executar(cmd.mover(e, [_ids(e)["A1"]], 20.0, 0.0))
