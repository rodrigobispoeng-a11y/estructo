"""MET.21h: peças de aço em grupos que dividem as mesmas propriedades. Oráculo: o que cada peça deve ter, escrito à mão."""
from __future__ import annotations

import pytest

from estructo.aco import troca_perfis as tp
from estructo.modelo import barras_de_aco as bda
from estructo.modelo import comandos as cm
from estructo.modelo import grupos_de_perfis as gp
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from estructo.modelo.revisoes import calcular_hash
from tests.test_barras_no_portico_met20c2 import _barra
from tests.test_vistas_de_trabalho_met20c import HP, W, _galpao

LEVE, PESADO = "W 200 × 15,0", "W 410 × 60,0"


def _executar(h, e, dif):
    h.executar(gp.espalhar(e, dif))


def _duas_barras():
    p, e = _galpao()
    a = _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0), perfil=LEVE, articulada_inicio=True, articulada_fim=True, carga_variavel=3.0)
    b = _barra(e, (6.0, 0.0, 2.0), (12.0, 0.0, 2.0), perfil=PESADO)
    return p, e, a, b, cm.Historico(p)


def test_agrupar_iguala_pelo_mais_pesado_e_desfaz():
    p, e, a, b, h = _duas_barras()
    _executar(h, e, gp.agrupar(e, [a.id, b.id]))
    assert (a.grupo_perfil, b.grupo_perfil) == ("G1", "G1") and a.perfil == b.perfil == PESADO
    assert not a.articulada_inicio and a.carga_variavel == 3.0 and b.carga_variavel == 0.0      # as cargas são de cada peça
    assert gp.texto(e, a) == "G1 (2 peças)"
    h.desfazer()
    assert a.perfil == LEVE and a.articulada_inicio and a.grupo_perfil == "" and gp.texto(e, a) == "—"


def test_mudar_uma_muda_as_outras_num_desfazer_so():
    p, e, a, b, h = _duas_barras()
    c = _barra(e, (0.0, 5.0, 2.0), (6.0, 5.0, 2.0), perfil=LEVE)                                  # fora do grupo
    _executar(h, e, gp.agrupar(e, [a.id, b.id]))
    _executar(h, e, cm.alterar(e, a.id, perfil=W, articulada_fim=True, nome="T1", carga_variavel=7.0))
    assert (b.perfil, b.articulada_fim) == (W, True) and b.nome != "T1" and b.carga_variavel == 0.0 and c.perfil == LEVE
    h.desfazer()
    assert a.perfil == b.perfil == PESADO and not b.articulada_fim
    _executar(h, e, gp.desagrupar(e, [a.id]))                                                      # sobraria uma: o grupo acaba
    assert a.grupo_perfil == b.grupo_perfil == ""
    _executar(h, e, cm.alterar(e, a.id, perfil=W))
    assert b.perfil == PESADO


def test_vigas_de_plantas_diferentes_e_a_que_vira_concreto_sai():
    p, e = _galpao()
    h = cm.Historico(p)
    vigas = [v for pav in e.pavimentos for v in pav.vigas][:3]
    _executar(h, e, gp.agrupar(e, [v.id for v in vigas]))
    _executar(h, e, bda.trocar_perfis(e, [{"id": vigas[0].id, "perfil": PESADO}]))
    from estructo.modelo.perfis_metalicos import perfil
    assert {v.perfil for v in vigas} == {PESADO} and vigas[2].h == pytest.approx(perfil(PESADO).h / 1000)
    _executar(h, e, cm.alterar(e, vigas[0].id, perfil=""))
    assert vigas[0].grupo_perfil == "" and {v.perfil for v in vigas[1:]} == {PESADO}


def test_pilares_dividem_o_perfil_de_cada_lance():
    p, e = _galpao()
    h = cm.Historico(p)
    a, b, c = e.pilares[:3]
    mezanino, cobertura = a.lances[0].pavimento_id, a.lances[1].pavimento_id
    _executar(h, e, gp.agrupar(e, [a.id, b.id]))
    _executar(h, e, bda.trocar_perfis(e, [{"id": a.id, "perfil": W, "pavimentos": [cobertura]}]))
    assert [x.perfil for x in b.lances] == [HP, W] and [x.perfil for x in c.lances] == [HP, HP]
    _executar(h, e, gp.agrupar(e, [b.id, c.id]))                                                   # o terceiro entra no grupo que já existe
    assert {x.grupo_perfil for x in (a, b, c)} == {"G1"}
    # por lance, o mais pesado entre os que entram: na cobertura, o HP de P3
    assert all({x.pavimento_id: x.perfil for x in q.lances} == {mezanino: HP, cobertura: HP} for q in (a, b, c))


def test_recusas():
    p, e, a, b, _h = _duas_barras()
    with pytest.raises(cm.ComandoRecusado, match="duas ou mais"):
        gp.agrupar(e, [a.id])
    with pytest.raises(cm.ComandoRecusado, match="tipo só"):
        gp.agrupar(e, [a.id, e.pilares[0].id])
    b.funcao = "Terça"
    with pytest.raises(cm.ComandoRecusado, match="mesma função"):
        gp.agrupar(e, [a.id, b.id])
    with pytest.raises(cm.ComandoRecusado, match="nenhuma"):
        gp.desagrupar(e, [a.id])


def test_lista_e_otimizar_tratam_o_grupo_como_um():
    from estructo.aco import lista_de_perfis as lp
    p, e, a, b, h = _duas_barras()
    _executar(h, e, gp.agrupar(e, [a.id, b.id]))
    g, = lp.grupos_da_peca(e, a.id)
    assert set(g.alvos) == {a.id, b.id}
    v = lp.verificador(p, e)
    do_grupo = next(x for x in lp.listar(v, g) if x.perfil == W)
    k = {q.elemento.id: n for n, q in enumerate(v.pecas)}
    assert do_grupo.aproveitamento == pytest.approx(max(y.aproveitamento for i in (a.id, b.id) for y in v.peca(k[i], W).verificacoes))
    assert [set(x.alvos) for x in tp.montar_grupos(e, tp.POR_PECA, {b.id})] == [{a.id, b.id}]


def test_grava_abre_e_nao_muda_o_hash():
    p, e, a, b, h = _duas_barras()
    a.perfil, b.articulada_inicio, b.articulada_fim = PESADO, True, True
    antes = calcular_hash(p, e)
    a.grupo_perfil = b.grupo_perfil = "G1"
    e.pilares[0].grupo_perfil = e.pavimentos[1].vigas[0].grupo_perfil = "G2"
    assert calcular_hash(p, e) == antes
    lido = de_dicionario(para_dicionario(p)).edificios[0]
    assert [x.grupo_perfil for x in lido.barras_metalicas] == ["G1", "G1"] and lido.pilares[0].grupo_perfil == "G2"


def test_pelo_programa_agrupar_mudar_nas_propriedades_e_desagrupar(qtbot):
    from estructo.aplicacao import catalogo as cat
    from estructo_ui.janela_principal import JanelaPrincipal
    p, e = _galpao()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(p)
    vigas = e.pavimentos[1].vigas
    j._selecionar_do_3d([v.id for v in vigas])                                                     # noqa: SLF001
    j.registro.executar("metalica.agrupar")
    assert {v.grupo_perfil for v in e.pavimentos[1].vigas} == {"G1"}
    j._selecionar_do_3d([vigas[0].id])                                                             # noqa: SLF001
    assert j.inspector.objetos[0].get("nome") == vigas[0].nome
    j._aplicar_propriedades({"perfil": PESADO})                                                    # noqa: SLF001
    assert {v.perfil for v in e.pavimentos[1].vigas} == {PESADO} and {v.perfil for v in e.pavimentos[2].vigas} == {W}
    j.desfazer_modelo()
    assert {v.perfil for v in e.pavimentos[1].vigas} == {W}
    j._selecionar_do_3d([e.pilares[0].id, e.pilares[1].id])                                        # noqa: SLF001
    j.registro.executar("metalica.agrupar")
    j._selecionar_do_3d([e.pilares[0].id])                                                         # noqa: SLF001
    j._aplicar_propriedades({"escopo": j.inspector.objetos[0].get("escopo"), "perfil": W})          # noqa: SLF001
    assert [x.perfil for x in e.pilares[1].lances] == [x.perfil for x in e.pilares[0].lances] != [HP, HP]
    j._selecionar_do_3d([v.id for v in e.pavimentos[1].vigas])                                     # noqa: SLF001
    j.registro.executar("metalica.desagrupar")
    assert {v.grupo_perfil for v in e.pavimentos[1].vigas} == {""}
    dif = cat.CATALOGO["agrupar_perfis"].funcao(e, [v.id for v in e.pavimentos[2].vigas])
    assert len(dif.alterados) == 2
    cm.Historico(p).executar(dif)
    assert len(cat.CATALOGO["desagrupar_perfis"].funcao(e, [e.pavimentos[2].vigas[0].id]).alterados) == 2
