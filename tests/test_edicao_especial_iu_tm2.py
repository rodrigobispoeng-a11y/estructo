"""IU.TM2 (25/12/2026, Eng. Rodrigo: «crie ferramentas iguais aos do tekla para modelagem»): dividir em partes, unir,
ajustar a ponta, cortar e copiar para outros pavimentos. Oráculo: geometria à mão em cada teste."""
import copy
import math

import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo import comandos as cm
from estructo.modelo import edicao_especial as ee
from estructo.modelo import elementos as el
from estructo.modelo.barras_metalicas import BarraMetalica

PERFIL = "W 200 × 15,0"


def _edificio():
    """V1 de 10 m na horizontal, com furo a 2 m e a 8 m; V2 de 4 m para cima, apoiada nela a 9 m do início."""
    e = Edificio(nome="E")
    e.pavimentos = [Pavimento(nome="Térreo", cota=0.0), Pavimento(nome="Tipo", cota=3.0), Pavimento(nome="Cobertura", cota=6.0)]
    pav = e.pavimentos[1]
    v1 = el.Viga(nome="V1", b=0.2, h=0.5, pontos=[(0.0, 0.0), (10.0, 0.0)], cargas=[el.CargaAplicada(valor=5.0, trecho=(1.0, 7.0))])
    v2 = el.Viga(nome="V2", b=0.2, h=0.4, pontos=[(9.0, 0.0), (9.0, 4.0)], apoios=[v1.id])
    pav.vigas = [v1, v2]
    pav.furos_viga = [el.FuroViga(nome="F1", viga_id=v1.id, posicao=2.0), el.FuroViga(nome="F2", viga_id=v1.id, posicao=8.0)]
    e.barras_metalicas = [BarraMetalica(nome="B1", perfil=PERFIL, inicio=(0.0, 0.0, 3.0), fim=(4.0, 0.0, 6.0), articulada_fim=True),
                          BarraMetalica(nome="B2", perfil=PERFIL, inicio=(6.0, -2.0, 3.0), fim=(6.0, 2.0, 3.0))]
    return e, pav


def _aplicar(e, dif):
    """Aplica e confere que o planejador não tinha tocado no modelo."""
    cm.aplicar(e, dif)
    return dif


def _pontos(pav):
    return {v.nome: [tuple(p) for p in v.pontos] for v in pav.vigas}


# --- dividir e unir ---------------------------------------------------------------------------------------------------
def test_dividir_em_partes_iguais_nao_toca_no_modelo_antes_de_aplicar():
    e, pav = _edificio()
    antes = copy.deepcopy(e)
    dif = ee.dividir(e, [pav.vigas[0].id, e.barras_metalicas[0].id], partes=4)
    assert e == antes
    _aplicar(e, dif)
    assert [v.pontos for v in pav.vigas if v.nome.startswith("V1")] == [
        [(0.0, 0.0), (2.5, 0.0)], [(7.5, 0.0), (10.0, 0.0)], [(5.0, 0.0), (7.5, 0.0)], [(2.5, 0.0), (5.0, 0.0)]]
    b = [x for x in e.barras_metalicas if x.nome != "B2"]
    assert [(x.inicio, x.fim) for x in b] == [((0.0, 0.0, 3.0), (1.0, 0.0, 3.75)), ((1.0, 0.0, 3.75), (2.0, 0.0, 4.5)),
                                              ((2.0, 0.0, 4.5), (3.0, 0.0, 5.25)), ((3.0, 0.0, 5.25), (4.0, 0.0, 6.0))]
    assert [x.articulada_fim for x in b] == [False, False, False, True]
    assert len({x.nome for x in e.barras_metalicas}) == 5


def test_dividir_peca_de_um_grupo_nao_solta_a_ponta_das_outras():
    """MET.21h com IU.TM2: a primeira parte perde a articulação do fim; as outras peças do grupo continuam articuladas."""
    from estructo.modelo.grupos_de_perfis import espalhar
    e, _pav = _edificio()
    b1, b2 = e.barras_metalicas
    b2.articulada_fim = True
    b1.grupo_perfil = b2.grupo_perfil = "G1"
    _aplicar(e, espalhar(e, ee.dividir(e, [b1.id], partes=2)))
    por_nome = {b.id: b for b in e.barras_metalicas}
    assert not por_nome[b1.id].articulada_fim and por_nome[b2.id].articulada_fim
    assert len(e.barras_metalicas) == 3 and {b.grupo_perfil for b in e.barras_metalicas} == {"G1"}


def test_dividir_e_unir_levam_a_folga_so_nas_pontas_de_fora():
    """MET.32 com IU.TM2: o perfil passa 0,10 m do início e para 0,05 m antes do fim; no corte, os dois terminam na linha.
    Com uma das partes lançada ao contrário, a folga do fim da reta é a do início dela."""
    e, _pav = _edificio()
    b1 = e.barras_metalicas[0]
    b1.ponta_inicio, b1.ponta_fim = 0.10, -0.05
    _aplicar(e, ee.dividir(e, [b1.id], partes=2))
    outra = e.barras_metalicas[-1]
    assert [(b.ponta_inicio, b.ponta_fim) for b in (b1, outra)] == [(0.10, 0.0), (0.0, -0.05)]
    outra.inicio, outra.fim = outra.fim, outra.inicio
    outra.ponta_inicio, outra.ponta_fim = outra.ponta_fim, outra.ponta_inicio
    outra.articulada_inicio, outra.articulada_fim = outra.articulada_fim, outra.articulada_inicio
    _aplicar(e, ee.unir(e, [b1.id, outra.id]))
    assert (b1.ponta_inicio, b1.ponta_fim) == (0.10, -0.05) and b1.fim == (4.0, 0.0, 6.0) and b1.articulada_fim


def test_unir_recusa_posicoes_diferentes_em_relacao_a_linha():
    e, _pav = _edificio()
    b1 = e.barras_metalicas[0]
    _aplicar(e, ee.dividir(e, [b1.id], partes=2))
    outra = e.barras_metalicas[-1]
    outra.desloc_lateral = 0.03
    with pytest.raises(cm.ComandoRecusado, match="posições diferentes"):
        ee.unir(e, [b1.id, outra.id])


def test_barra_de_altura_variavel_nao_se_divide_nem_se_une():
    from estructo.modelo.perfis_metalicos import nome_variavel
    e, _pav = _edificio()
    b1, b2 = e.barras_metalicas
    b1.perfil = b2.perfil = nome_variavel(400, 800, 200, 8, 12.5)
    b2.inicio, b2.fim = b1.fim, (8.0, 0.0, 9.0)
    for comando in (lambda: ee.dividir(e, [b1.id], partes=2), lambda: ee.unir(e, [b1.id, b2.id])):
        with pytest.raises(cm.ComandoRecusado, match="altura variável"):
            comando()


def test_dividir_por_distancia_da_ponta_final():
    e, pav = _edificio()
    _aplicar(e, ee.dividir(e, [pav.vigas[1].id, e.barras_metalicas[0].id], distancia=1.0, do_fim=True))
    assert _pontos(pav)["V2"] == [(9.0, 0.0), (9.0, 3.0)]
    assert e.barras_metalicas[0].fim == (3.2, 0.0, 5.4)                     # 4/5 do caminho: a barra tem 5 m
    with pytest.raises(cm.ComandoRecusado, match="sem comprimento"):
        ee.dividir(e, [pav.vigas[1].id], distancia=3.0)


def test_unir_as_partes_devolve_a_barra_e_a_viga():
    e, pav = _edificio()
    antes = copy.deepcopy(e)
    _aplicar(e, ee.dividir(e, [pav.vigas[0].id, e.barras_metalicas[0].id], partes=3))
    _aplicar(e, ee.unir(e, [v.id for v in pav.vigas if v.nome != "V2"]))
    _aplicar(e, ee.unir(e, [b.id for b in e.barras_metalicas if b.nome != "B2"]))
    assert _pontos(pav) == _pontos(antes.pavimentos[1])
    assert {f.nome: (f.viga_id, round(f.posicao, 9)) for f in pav.furos_viga} == {"F1": (pav.vigas[0].id, 2.0), "F2": (pav.vigas[0].id, 8.0)}
    assert e.barras_metalicas == antes.barras_metalicas


def test_peca_com_ligacao_ou_solda_nao_se_divide_nem_se_une():
    from types import SimpleNamespace

    from estructo.modelo.pecas_soldadas import SoldaMetalica
    e, pav = _edificio()
    b = e.barras_metalicas[0]
    outra = next(x for x in e.barras_metalicas if x is not b)
    v = pav.vigas[0]
    e.soldas_metalicas.append(SoldaMetalica(principal=outra.id, secundarias=[b.id]))
    e.ligacoes_metalicas.append(SimpleNamespace(id="lig", criadas={}, pecas=[v.id]))
    for ident in (b.id, v.id):
        for comando in (lambda i=ident: ee.dividir(e, [i], 2), lambda i=ident: ee.unir(e, [i])):
            with pytest.raises(cm.ComandoRecusado, match="tem ligação ou solda"):
                comando()


def test_unir_barras_recusa_o_que_nao_continua():
    e, _pav = _edificio()
    b1, b2 = e.barras_metalicas
    with pytest.raises(cm.ComandoRecusado, match="mesma reta"):
        ee.unir(e, [b1.id, b2.id])
    c = copy.deepcopy(b2)
    c.id, c.nome, c.inicio, c.fim = "c", "B3", (6.0, 2.5, 3.0), (6.0, 4.0, 3.0)
    e.barras_metalicas.append(c)
    with pytest.raises(cm.ComandoRecusado, match="se encontrar pela ponta"):
        ee.unir(e, [b2.id, "c"])
    c.inicio, c.angulo = (6.0, 2.0, 3.0), 0.5
    with pytest.raises(cm.ComandoRecusado, match="giros"):
        ee.unir(e, [b2.id, "c"])
    c.angulo, c.inicio, c.fim = 0.0, c.fim, c.inicio                       # sentido contrário: une do mesmo jeito
    _aplicar(e, ee.unir(e, [b2.id, "c"]))
    assert (b2.inicio, b2.fim) == ((6.0, -2.0, 3.0), (6.0, 4.0, 3.0)) and len(e.barras_metalicas) == 2


def test_barra_de_macro_nao_se_edita_sozinha():
    from estructo.modelo.conjuntos_metalicos import ConjuntoMetalico
    e, _pav = _edificio()
    b = e.barras_metalicas[0]
    e.conjuntos_metalicos = [ConjuntoMetalico(nome="TS1", barras={"0|a": b.id})]
    for fazer in (lambda: ee.dividir(e, [b.id], partes=2), lambda: ee.ajustar_na_linha(e, [b.id], (3.0, -1.0), (3.0, 1.0)),
                  lambda: ee.cortar_por_linha(e, [b.id], (3.0, -1.0), (3.0, 1.0), (4.0, 0.0))):
        with pytest.raises(cm.ComandoRecusado, match="solte a macro"):
            fazer()


# --- ajustar a ponta --------------------------------------------------------------------------------------------------
def test_ajustar_na_linha_encurta_ou_estende_a_ponta_mais_perto():
    e, pav = _edificio()
    v1, v2 = pav.vigas
    _aplicar(e, ee.ajustar_na_linha(e, [v1.id, v2.id], (11.0, -1.0), (11.0, 1.0)))      # V2 é paralela: fica
    assert v1.pontos == [(0.0, 0.0), (11.0, 0.0)] and v2.pontos == [(9.0, 0.0), (9.0, 4.0)]
    _aplicar(e, ee.ajustar_na_linha(e, [v1.id], (7.5, -1.0), (7.5, 1.0)))
    assert v1.pontos[0] == (0.0, 0.0) and v1.pontos[1] == pytest.approx((7.5, 0.0))
    assert [(f.nome, f.posicao) for f in pav.furos_viga] == [("F1", 2.0)]               # o furo do pedaço saiu com ele
    with pytest.raises(cm.ComandoRecusado, match="já termina nela"):
        ee.ajustar_na_linha(e, [v1.id], (7.5, -1.0), (7.5, 1.0))


def test_ajustar_o_comeco_deixa_furos_e_cargas_no_lugar():
    """V1 começa 1 m antes: o que estava a 2 m do início continua no mesmo ponto da planta, a 3 m."""
    e, pav = _edificio()
    v1 = pav.vigas[0]
    _aplicar(e, ee.ajustar_na_linha(e, [v1.id], (-1.0, -1.0), (-1.0, 1.0)))
    assert v1.pontos == [(-1.0, 0.0), (10.0, 0.0)]
    assert [f.posicao for f in pav.furos_viga] == [3.0, 9.0] and v1.cargas[0].trecho == (2.0, 8.0)
    _aplicar(e, ee.ajustar_na_linha(e, [v1.id], (0.5, -1.0), (0.5, 1.0)))
    assert v1.pontos == [(0.5, 0.0), (10.0, 0.0)] and v1.nome == "V1"
    assert [f.posicao for f in pav.furos_viga] == [1.5, 7.5]
    assert v1.cargas[0].trecho == pytest.approx((0.5, 6.5))
    assert pav.vigas[1].apoios == [v1.id]


def test_ajustar_a_viga_inclinada_segue_a_rampa():
    e, pav = _edificio()
    v2 = pav.vigas[1]
    v2.dfs, v2.dfs_fim = 0.0, 0.4                                             # desce 10 cm por metro
    _aplicar(e, ee.ajustar_na_linha(e, [v2.id], (0.0, 5.0), (1.0, 5.0)))
    assert v2.pontos[-1] == (9.0, 5.0) and v2.dfs_fim == pytest.approx(0.5)
    _aplicar(e, ee.ajustar_na_linha(e, [v2.id], (0.0, 2.0), (1.0, 2.0)))      # as duas pontas: 2 m e 3 m; a do início anda
    assert v2.pontos == [(9.0, 2.0), (9.0, 5.0)] and (v2.dfs, v2.dfs_fim) == pytest.approx((0.2, 0.5))


def test_ajustar_a_barra_inclinada_na_linha_e_na_peca():
    e, pav = _edificio()
    b1, b2 = e.barras_metalicas
    _aplicar(e, ee.ajustar_na_linha(e, [b1.id], (3.2, 0.0), (3.2, 1.0)))
    assert b1.fim == (3.2, 0.0, 5.4)                                          # sobe 3 m em 4 m
    # B2 está em x = 6, z = 3; uma barra horizontal em y = 1 e z = 3 que termina em x = 5 vai até ela
    nova = BarraMetalica(nome="B3", perfil=PERFIL, inicio=(0.0, 1.0, 3.0), fim=(5.0, 1.0, 3.0))
    e.barras_metalicas.append(nova)
    _aplicar(e, ee.ajustar_na_peca(e, [nova.id, b2.id], b2.id))
    assert (nova.inicio, nova.fim) == ((0.0, 1.0, 3.0), (6.0, 1.0, 3.0))
    nova.fim = (8.0, 1.0, 3.0)
    _aplicar(e, ee.ajustar_na_peca(e, [nova.id], b2.id))                      # a que passa volta até o eixo
    assert nova.fim == (6.0, 1.0, 3.0)
    paralela = BarraMetalica(nome="B4", perfil=PERFIL, inicio=(7.0, 0.0, 3.0), fim=(7.0, 1.0, 3.0))
    e.barras_metalicas.append(paralela)
    with pytest.raises(cm.ComandoRecusado, match="paralela"):
        ee.ajustar_na_peca(e, [paralela.id], b2.id)


# --- cortar -----------------------------------------------------------------------------------------------------------
def test_cortar_por_linha_tira_o_lado_clicado():
    e, pav = _edificio()
    v1, v2 = pav.vigas
    b1 = e.barras_metalicas[0]
    _aplicar(e, ee.cortar_por_linha(e, [v1.id, v2.id, b1.id], (2.4, -9.0), (2.4, 9.0), (0.0, 5.0)))
    assert v1.pontos == [(2.4, 0.0), (10.0, 0.0)] and v2.pontos == [(9.0, 0.0), (9.0, 4.0)]
    assert b1.inicio == (2.4, 0.0, 4.8) and b1.articulada_fim
    assert [(f.nome, round(f.posicao, 9), f.viga_id) for f in pav.furos_viga] == [("F2", 5.6, v1.id)]
    with pytest.raises(cm.ComandoRecusado, match="sairia inteira"):
        ee.cortar_por_linha(e, [v2.id], (2.4, -9.0), (2.4, 9.0), (20.0, 0.0))
    with pytest.raises(cm.ComandoRecusado, match="não alcança"):
        ee.cortar_por_linha(e, [v2.id], (2.4, -9.0), (2.4, 9.0), (0.0, 0.0))
    with pytest.raises(cm.ComandoRecusado, match="fora da linha"):
        ee.cortar_por_linha(e, [v2.id], (2.4, -9.0), (2.4, 9.0), (2.4, 1.0))


def test_cortar_por_poligono_no_meio_deixa_duas_pecas():
    e, pav = _edificio()
    v1, b2 = pav.vigas[0], e.barras_metalicas[1]
    furo = [(4.0, -1.0), (7.0, -1.0), (7.0, 1.0), (4.0, 1.0)]
    _aplicar(e, ee.cortar_por_poligono(e, [v1.id, b2.id], furo))
    assert _pontos(pav) == {"V1": [(0.0, 0.0), (4.0, 0.0)], "V2": [(9.0, 0.0), (9.0, 4.0)], "V1'": [(7.0, 0.0), (10.0, 0.0)]}
    segunda = pav.vigas[-1]
    assert [(f.nome, f.viga_id, round(f.posicao, 9)) for f in pav.furos_viga] == [("F1", v1.id, 2.0), ("F2", segunda.id, 1.0)]
    assert v1.cargas[0].trecho == (1.0, 4.0) and segunda.cargas == []          # a carga ia de 1 a 7 m
    assert [(b.inicio[1], b.fim[1]) for b in e.barras_metalicas[1:]] == [(-2.0, -1.0), (1.0, 2.0)]


def test_cortar_pela_peca_para_na_face_do_pilar():
    e, pav = _edificio()
    p = el.Pilar(nome="P1", x=5.0, y=0.0, nasce_pavimento_id=e.pavimentos[0].id, morre_pavimento_id=pav.id)
    el.sincronizar_lances(e, p)
    p.lances[0].b, p.lances[0].h = 0.4, 0.6
    e.pilares.append(p)
    contorno = ee.contorno_da_peca(e, p.id, pav.id)
    x0, x1 = min(q[0] for q in contorno), max(q[0] for q in contorno)
    assert x1 - x0 == pytest.approx(0.4)
    _aplicar(e, ee.cortar_por_poligono(e, [pav.vigas[0].id], contorno))
    assert _pontos(pav)["V1"][-1][0] == pytest.approx(x0) and _pontos(pav)["V1'"][0][0] == pytest.approx(x1)


def test_viga_quebrada_cortada_no_segundo_trecho():
    e, pav = _edificio()
    v = el.Viga(nome="V9", b=0.2, h=0.5, pontos=[(0.0, 8.0), (4.0, 8.0), (4.0, 12.0)])
    pav.vigas.append(v)
    _aplicar(e, ee.cortar_por_linha(e, [v.id], (0.0, 10.0), (1.0, 10.0), (0.0, 20.0)))
    assert v.pontos == [(0.0, 8.0), (4.0, 8.0), (4.0, 10.0)]
    assert math.isclose(ee.comprimento(v), 6.0)


# --- outros pavimentos ------------------------------------------------------------------------------------------------
def test_unir_e_copiar_para_pavimentos_pelo_catalogo_da_ia():
    from estructo.aplicacao import catalogo as cat
    e, pav = _edificio()
    v1 = pav.vigas[0].id
    cm.aplicar(e, ee.dividir(e, [v1], partes=3))
    cm.aplicar(e, cat.unir_pecas(e, [v.id for v in pav.vigas if v.nome.startswith("V1") or v.nome not in ("V1", "V2")]))
    assert _pontos(pav)["V1"] == [(0.0, 0.0), (pytest.approx(10.0), 0.0)] and len(pav.vigas) == 2
    destinos = [e.pavimentos[0].id, e.pavimentos[2].id]
    cm.aplicar(e, cat.copiar_para_pavimentos(e, [v1], destinos))
    assert [len(p.vigas) for p in e.pavimentos] == [1, 2, 1]


def test_copiar_so_a_selecao_para_varios_pavimentos():
    e, pav = _edificio()
    v1, v2 = pav.vigas
    b2 = e.barras_metalicas[1]
    antes = copy.deepcopy(pav)
    dif = _aplicar(e, ee.copiar_para_pavimentos(e, [v1.id, v2.id, b2.id], [e.pavimentos[0].id, e.pavimentos[2].id]))
    assert pav == antes and len(dif.criados) == 6
    for k, cota in ((0, 0.0), (2, 6.0)):
        copias = e.pavimentos[k].vigas
        assert [(v.nome, v.pontos) for v in copias] == [("V1", v1.pontos), ("V2", v2.pontos)]
        assert copias[1].apoios == [copias[0].id] and not e.pavimentos[k].furos_viga      # o furo não foi escolhido
        assert any(b.inicio == (6.0, -2.0, cota) and b.fim == (6.0, 2.0, cota) for b in e.barras_metalicas)
    assert len({b.nome for b in e.barras_metalicas}) == 4
    with pytest.raises(cm.ComandoRecusado, match="já existe uma barra"):
        ee.copiar_para_pavimentos(e, [b2.id], [e.pavimentos[2].id])
    with pytest.raises(cm.ComandoRecusado, match="outra planta"):
        ee.copiar_para_pavimentos(e, [v1.id], [pav.id])


# --- tela -------------------------------------------------------------------------------------------------------------
@pytest.fixture
def janela(qtbot, tmp_path):
    from PySide6.QtCore import QSettings

    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    e, pav = _edificio()
    j = JanelaPrincipal(QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(j)
    j.definir_projeto(Projeto(obra=Obra(nome="Obra"), edificios=[e]))
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.definir_arranjo("Só planta")
    j.abrir_editor(j.vista_principal.alvo)
    j.barra_topo.pavimento.setCurrentIndex(j.barra_topo.pavimento.findData(pav.id))
    return j, e, pav, j._planta_de_trabalho()


def _escolher(j, *objetos):
    j._selecionar_do_3d(frozenset(o.id for o in objetos))


def test_ajustar_e_cortar_pelos_cliques_da_planta(janela):
    j, e, pav, planta = janela
    v1 = pav.vigas[0]
    assert not j.registro.executar("editar.ajustar_ponta") and planta.comando is None      # sem seleção: avisa
    assert "escolha antes" in j.statusBar().currentMessage()
    _escolher(j, v1)
    j.registro.executar("editar.ajustar_ponta")
    assert planta.comando == "ajustar_pecas"
    planta.ponto_escolhido((12.0, -1.0))
    planta.ponto_escolhido((12.0, 1.0))
    assert v1.pontos[-1] == (12.0, 0.0) and planta.comando is None
    menu = j.comandos_modelador.especial.menu_cortar()
    assert [a.text() for a in menu.actions()] == ["Por linha…", "Por contorno…", "Por outra peça…"]
    menu.actions()[0].trigger()
    for p in ((9.5, -1.0), (9.5, 1.0), (11.0, 0.0)):
        planta.ponto_escolhido(p)
    assert v1.pontos[-1] == pytest.approx((9.5, 0.0))
    menu.actions()[1].trigger()
    for p in ((4.0, -1.0), (6.0, 1.0)):
        planta.ponto_escolhido(p)
    planta.concluir_e_selecionar()
    assert [v.nome for v in pav.vigas] == ["V1", "V2", "V3"]                               # o próximo título livre
    assert pav.vigas[2].pontos[0] == pytest.approx((6.0, 0.0))
    for _ in range(3):
        j.pilha_desfazer.undo()
    assert v1.pontos == [(0.0, 0.0), (10.0, 0.0)] and len(pav.vigas) == 2 and len(pav.furos_viga) == 2


def test_janelas_de_dividir_e_de_pavimentos(janela, monkeypatch):
    j, e, pav, _planta = janela
    especial = j.comandos_modelador.especial
    _escolher(j, *pav.vigas)

    def em_tres(dialogo):
        assert not dialogo.distancia.isEnabled()
        dialogo.partes.setValue(3)
        return True
    monkeypatch.setattr(especial, "executar_janela", em_tres)
    j.registro.executar("editar.dividir")
    assert len(pav.vigas) == 6 and len({v.nome for v in pav.vigas}) == 6
    j.pilha_desfazer.undo()
    _escolher(j, pav.vigas[0])

    def todos(dialogo):
        assert not dialogo.destinos() and not dialogo.barra.botao_aplicar.isEnabled()
        dialogo._marcar(dialogo.lista.item(0).checkState().Checked)
        assert len(dialogo.destinos()) == 2 and dialogo.barra.botao_aplicar.isEnabled()      # o da seleção não conta
        return True
    monkeypatch.setattr(especial, "executar_janela", todos)
    j.registro.executar("editar.copiar_pavimentos")
    assert [len(p.vigas) for p in e.pavimentos] == [1, 2, 1]


def test_menu_da_janela_do_aco(janela):
    j, e, _pav, _planta = janela
    b1, b2 = e.barras_metalicas
    w = j.abrir_nos_e_barras()
    assert not w.botao_editar.isEnabled()
    w.definir_selecao({b2.id})
    assert w.botao_editar.isEnabled()
    w.especial.executar_janela = lambda dialogo: True                                     # 2 partes iguais
    acoes = {a.text(): a for a in w.botao_editar.menu().actions()}
    acoes["Dividir…"].trigger()
    assert b2.fim == (6.0, 0.0, 3.0) and len(e.barras_metalicas) == 3
    w._mostrar()                                                                         # o desenho se refaz depois do comando
    w.definir_selecao({b.id for b in e.barras_metalicas if b is not b1})
    acoes["Unir"].trigger()
    assert b2.fim == (6.0, 2.0, 3.0) and len(e.barras_metalicas) == 2
    b3 = BarraMetalica(nome="B3", perfil=PERFIL, inicio=(0.0, 1.0, 3.0), fim=(5.0, 1.0, 3.0))
    j._executar_dominio(cm.criar(e, b3))
    w.recarregar()
    w.definir_selecao({b2.id, b3.id})
    w.especial.perguntar_peca = lambda nomes: "B2"
    acoes["Ajustar ponta até outra peça…"].trigger()
    assert next(b for b in e.barras_metalicas if b.id == b3.id).fim == (6.0, 1.0, 3.0)
