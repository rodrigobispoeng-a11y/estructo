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


def test_girar_e_espelhar_uma_nao_mexe_nas_que_ficaram_paradas():
    p, e = _galpao()
    h = cm.Historico(p)
    a, b = e.pavimentos[1].vigas
    a.engaste_inicio = b.engaste_inicio = True
    _executar(h, e, gp.agrupar(e, [a.id, b.id]))
    _executar(h, e, cm.espelhar(e, [a.id], (0.0, 20.0), (1.0, 20.0), apagar_originais=True))
    assert (b.engaste_inicio, b.engaste_fim) == (True, False)
    x, y = (_barra(e, (k, 0.0, 2.0), (k + 6.0, 0.0, 2.0), angulo=0.3) for k in (0.0, 6.0))
    _executar(h, e, gp.agrupar(e, [x.id, y.id]))
    _executar(h, e, cm.espelhar(e, [x.id], (0.0, 20.0), (1.0, 20.0), apagar_originais=True))
    assert x.angulo == pytest.approx(-0.3) and y.angulo == 0.3
    _executar(h, e, cm.alterar(e, y.id, angulo=0.5))                                               # o giro pedido na própria peça vale para todas
    assert x.angulo == 0.5


def test_espelhar_um_u_troca_a_rotula_so_nele():
    """O U espelhado troca as pontas (D-4241); a rótula muda de ponta com elas, e as barras do grupo que ficaram paradas não."""
    p, e = _galpao()
    h = cm.Historico(p)
    x, y = (_barra(e, (k, 0.0, 2.0), (k + 6.0, 0.0, 2.0), perfil="U 200 × 75 × 4,75", articulada_inicio=True, articulada_fim=False) for k in (0.0, 6.0))
    _executar(h, e, gp.agrupar(e, [x.id, y.id]))
    _executar(h, e, cm.espelhar(e, [x.id], (0.0, 20.0), (1.0, 20.0), apagar_originais=True))
    assert (x.articulada_inicio, x.articulada_fim) == (False, True) and x.inicio[0] == pytest.approx(6.0)
    assert (y.articulada_inicio, y.articulada_fim) == (True, False)


def test_pincel_nao_poe_nem_tira_do_grupo():
    p, e, a, b, h = _duas_barras()
    livre = _barra(e, (0.0, 5.0, 2.0), (6.0, 5.0, 2.0), perfil=LEVE)
    _executar(h, e, gp.agrupar(e, [a.id, b.id]))
    _executar(h, e, cm.aplicar_propriedades(e, livre.id, [a.id]))
    assert a.grupo_perfil == b.grupo_perfil == "G1" and a.perfil == b.perfil == LEVE and livre.grupo_perfil == ""
    _executar(h, e, cm.aplicar_propriedades(e, a.id, [livre.id]))
    assert livre.grupo_perfil == ""


def test_pincel_no_pilar_leva_o_perfil_com_as_medidas():
    from estructo.modelo.perfis_metalicos import perfil
    p, e = _galpao()
    h = cm.Historico(p)
    a, b = e.pilares[:2]
    _executar(h, e, bda.trocar_perfis(e, [{"id": a.id, "perfil": PESADO}]))
    _executar(h, e, cm.aplicar_propriedades(e, a.id, [b.id]))
    assert [(x.perfil, x.h) for x in b.lances] == [(PESADO, pytest.approx(perfil(PESADO).h / 1000))] * 2


def test_as_duas_diagonais_do_x_saem_juntas():
    p, e = _galpao()
    h = cm.Historico(p)
    k = dict(perfil='L 2.1/2" × 3/8"', funcao="Contraventamento", so_tracao=True, articulada_inicio=True, articulada_fim=True)
    pares = [[_barra(e, (0.0, y, z), (6.0, y, 4.0 - z), **k) for z in (0.0, 4.0)] for y in (0.0, 5.0)]
    _executar(h, e, gp.agrupar(e, [pares[0][0].id, pares[1][0].id]))
    assert {b.grupo_perfil for par in pares for b in par} == {"G1"}
    _executar(h, e, gp.desagrupar(e, [pares[0][0].id]))
    assert [{b.grupo_perfil for b in par} for par in pares] == [{""}, {"G1"}]


def test_pilar_com_lance_que_vira_concreto_sai():
    import copy
    p, e = _galpao()
    h = cm.Historico(p)
    a, b, c = e.pilares[:3]
    _executar(h, e, gp.agrupar(e, [a.id, b.id, c.id]))
    lances = copy.deepcopy(a.lances)
    lances[1].perfil = ""
    _executar(h, e, cm.alterar(e, a.id, lances=lances))
    assert a.grupo_perfil == "" and b.grupo_perfil == c.grupo_perfil == "G1" and [x.perfil for x in b.lances] == [HP, HP]


def test_assinatura_do_edificio_nao_ve_o_nome_do_grupo():
    from estructo import processamento as pr
    p, e, a, b, _h = _duas_barras()
    antes = pr.assinatura_edificio(e)
    a.grupo_perfil = b.grupo_perfil = "G1"
    assert pr.assinatura_edificio(e) == antes


def test_propriedades_da_peca_de_outro_edificio(qtbot):
    from estructo.modelo import adicionar_edificio
    from estructo_ui.janela_principal import JanelaPrincipal
    p, _e = _galpao()
    outro = _galpao()[1]
    outro.nome = "Outro"
    adicionar_edificio(p, outro)
    v, w = outro.pavimentos[1].vigas
    cm.Historico(p).executar(gp.agrupar(outro, [v.id, w.id]))
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(p)
    from estructo_ui.janelas.elementos import AtributosViga
    j.inspector.objetos = [AtributosViga(v, outro.pavimentos[1])]
    assert j._edificio_de_trabalho() is not outro                                                  # noqa: SLF001
    j._aplicar_no_grupo(j.inspector.objetos, {"perfil": PESADO})                                   # noqa: SLF001
    assert v.perfil == w.perfil == PESADO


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
