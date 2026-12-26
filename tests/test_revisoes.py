"""H.4: revisões e snapshots imutáveis (PLANEJAMENTO 8.3).

Oráculo: a contagem das revisões é feita à mão (um comando confirmado = +1; recusa = +0), e o
conteúdo do snapshot é conferido contra os valores escritos no teste antes da alteração.
"""
import copy

import pytest

from estructo.modelo import Criterio, Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cmd
from estructo.modelo import revisoes as rv
from tests.test_elementos_fisicos import _modelo, _pav


@pytest.fixture
def ctx():
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    return proj, e, cmd.Historico(proj), _pav(e, "Tipo")


def test_cada_comando_confirmado_avanca_a_revisao(ctx):
    proj, e, h, tipo = ctx
    r0 = proj.revisao
    v1 = tipo.vigas[0]
    h.executar(cmd.alterar(e, v1.id, h=0.5))
    assert proj.revisao == r0 + 1 and v1.revisao == r0 + 1
    with pytest.raises(cmd.ComandoRecusado):
        h.executar(cmd.alterar(e, v1.id, h=0.0))
    assert proj.revisao == r0 + 1 and v1.revisao == r0 + 1       # recusa não conta
    # 10/11/2026: a laje de contorno por vigas não se move sozinha; a abertura serve de "outro elemento"
    h.executar(cmd.mover(e, [tipo.aberturas[0].id], 0.0, 0.0))
    assert tipo.aberturas[0].revisao == r0 + 2 and v1.revisao == r0 + 1   # só o alterado sobe


def test_criado_ganha_a_revisao_e_desfazer_volta_a_de_antes(ctx):
    proj, e, h, tipo = ctx
    v1 = tipo.vigas[0]
    h.executar(cmd.alterar(e, v1.id, h=0.5))
    r1 = proj.revisao
    h.executar(cmd.alterar(e, v1.id, h=0.6))
    assert v1.revisao == r1 + 1
    h.desfazer()
    assert (v1.h, v1.revisao) == (0.5, r1)       # conteúdo da r1, revisão da r1
    assert proj.revisao == r1 + 2                 # o projeto continua subindo
    h.refazer()
    assert (v1.h, v1.revisao) == (0.6, r1 + 1)


def test_snapshot_de_r42_nao_muda_com_o_modelo_em_r43(ctx):
    proj, e, h, tipo = ctx
    proj.revisao = 41
    h.executar(cmd.alterar(e, tipo.vigas[0].id, h=0.45))
    assert proj.revisao == 42
    foto = rv.congelar(proj, e.id)
    resultado = foto.procedencia                  # "resultado" calculado sobre r42
    h.executar(cmd.alterar(e, tipo.vigas[0].id, h=0.80))
    assert proj.revisao == 43
    assert resultado.revisao == 42 and rv.estado(resultado, proj) == rv.DESATUALIZADO
    congelado = _pav(foto.edificio(), "Tipo").vigas[0]
    assert (congelado.h, congelado.revisao) == (0.45, 42)    # o snapshot guarda o que era a r42
    congelado.h = 9.9                                        # mexer na cópia não muda o snapshot
    assert _pav(foto.edificio(), "Tipo").vigas[0].h == 0.45
    with pytest.raises(Exception):
        foto.revisao = 43                                    # dataclass congelada


def test_resultado_volta_a_ser_atual_quando_o_conteudo_e_equivalente(ctx):
    proj, e, h, tipo = ctx
    foto = rv.congelar(proj, e.id)
    assert rv.estado(foto.procedencia, proj) == rv.ATUAL
    h.executar(cmd.alterar(e, tipo.vigas[0].id, h=0.80))
    assert rv.estado(foto.procedencia, proj) == rv.DESATUALIZADO
    h.desfazer()                                  # revisão nova, conteúdo igual ao da foto
    assert proj.revisao > foto.revisao and rv.estado(foto.procedencia, proj) == rv.ATUAL


def test_criterio_do_edificio_entra_no_hash(ctx):
    proj, e, _, tipo = ctx
    foto = rv.congelar(proj, e.id)
    proj.criterios.append(Criterio("grelha_espacamento_macica", 0.40, "pavimento", tipo.id))
    assert rv.estado(foto.procedencia, proj) == rv.DESATUALIZADO


def test_snapshot_reconstroi_o_mesmo_edificio(ctx):
    proj, e, h, tipo = ctx
    h.executar(cmd.alterar(e, tipo.lajes[0].id, espessura=0.15))
    foto = rv.congelar(proj, e.id)
    assert foto.edificio() == e and foto.edificio() is not foto.edificio()
    assert rv.calcular_hash(proj, copy.deepcopy(e)) == foto.hash


# --- achados do revisor (rodada 1) --------------------------------------------------------------
def test_documentacao_e_registro_do_processamento_nao_desatualizam(ctx):
    from estructo import processamento as prc
    from estructo.modelo.anotacoes import Anotacao
    from estructo.modelo.emissao import Folha
    proj, e, _, _ = ctx
    foto = rv.congelar(proj, e.id)
    prc.registrar_global(e, e.processamento, foto.revisao, "08/11/2026", proj.criterios)
    e.anotacoes.append(Anotacao(titulo="Nota"))
    e.folhas.append(Folha("Formas — Tipo"))
    assert rv.estado(foto.procedencia, proj) == rv.ATUAL


def test_nome_e_pavimento_novo_desatualizam(ctx):
    from estructo.modelo import Pavimento
    proj, e, _, _ = ctx
    foto = rv.congelar(proj, e.id)
    e.nome = "Torre A"
    assert rv.estado(foto.procedencia, proj) == rv.DESATUALIZADO
    e.nome = "Torre"
    assert rv.estado(foto.procedencia, proj) == rv.ATUAL
    e.pavimentos.append(Pavimento("Ático", 29.04, 3.0, "Cobertura"))
    assert rv.estado(foto.procedencia, proj) == rv.DESATUALIZADO


def test_numero_igual_e_ordem_das_listas_nao_mudam_o_hash(ctx):
    proj, e, _, tipo = ctx
    foto = rv.congelar(proj, e.id)
    e.pilares[0].x = -0.0                                      # 0,0 == −0,0
    tipo.lajes[0].espessura = 0.12                             # já era 0,12
    e.pilares.reverse()
    assert rv.estado(foto.procedencia, proj) == rv.ATUAL
    tipo.lajes[0].rebaixo = 0                                  # int 0 == 0,0
    assert rv.estado(foto.procedencia, proj) == rv.ATUAL


def test_criado_e_propagado_ganham_a_revisao(ctx):
    from estructo.modelo import elementos as el
    proj, e, h, tipo = ctx
    nova = el.Viga("V9", pontos=[(0.0, 0.0), (0.0, -2.0)])          # nasce no P1 (C-04)
    h.executar(cmd.criar(e, nova, tipo.id))
    assert nova.revisao == proj.revisao
    r = proj.revisao
    h.executar(cmd.apagar(e, [e.pilares[1].id], propagar=True))   # V1 perde o apoio (propagado)
    assert tipo.vigas[0].revisao == r + 1
    h.desfazer()
    assert tipo.vigas[0].revisao == 0
