"""Grip no vértice (pedido do Eng. Rodrigo, 09/11/2026 22h18): arrastar o vértice do pilar o torna poligonal; arrastar
a ponta da viga move a extremidade. Oráculos manuais nos comentários (fórmula do trapézio e da área de Gauss)."""
from __future__ import annotations

import pytest

from estructo.geometria import poligonos as pg
from estructo.geometria.solidos import contorno_do_pilar, solidos_do_pilar
from estructo.modelo import comandos as cm
from estructo.modelo.elementos import validar_pilar
from tests.test_cortes_edicao import _janela, _pixel
from tests.test_vista_planta import _pav
from tools.exemplo_3d import edificio_exemplo


def _p1(ed):
    return next(p for p in ed.pilares if p.nome == "P1")


def test_vertice_do_pilar_torna_poligonal_em_todos_os_lances_iguais():
    ed = edificio_exemplo()
    tipo = _pav(ed, "Tipo")
    p1 = _p1(ed)                                       # 20 × 40 cm, centro em (0; 0), ângulo 0
    cantos = contorno_do_pilar(p1, p1.lance(tipo.id))
    k = min(range(4), key=lambda i: abs(cantos[i][0] - 0.1) + abs(cantos[i][1] - 0.2))   # canto (0,1; 0,2)
    dif = cm.mover_vertice(ed, p1.id, k, (0.3, 0.2), tipo.id)
    novo = dif.alterados[0].depois
    assert novo.forma == "Poligonal" and (novo.x, novo.y) == (0.0, 0.0)
    # todos os lances tinham a mesma seção 20 × 40: todos viram o mesmo trapézio
    assert all(lc.poligono == novo.lances[0].poligono for lc in novo.lances)
    # trapézio: bases 0,20 (y = −0,2) e 0,40 (y = +0,2), altura 0,40 → A = (0,20 + 0,40)/2 · 0,40 = 0,12 m²
    assert abs(pg.area_assinada(novo.lances[0].poligono)) == pytest.approx(0.12)
    assert not validar_pilar(ed, novo, "p")
    assert dif.alterados[0].antes.lances[0].poligono is None


def test_vertice_do_pilar_recusa_lados_cruzados():
    ed = edificio_exemplo()
    tipo = _pav(ed, "Tipo")
    p1 = _p1(ed)
    cantos = contorno_do_pilar(p1, p1.lance(tipo.id))
    # canto (−0,1; −0,2) levado a (0,3; 0): o lado que volta de (−0,1; 0,2) cruza o lado x = 0,1 em y = 0,1 (laço)
    k = min(range(4), key=lambda i: abs(cantos[i][0] + 0.1) + abs(cantos[i][1] + 0.2))
    with pytest.raises(cm.ComandoRecusado):
        cm.mover_vertice(ed, p1.id, k, (0.3, 0.0), tipo.id)
    with pytest.raises(cm.ComandoRecusado):
        cm.mover_vertice(ed, p1.id, 9, (0.0, 0.0), tipo.id)


def test_pilar_poligonal_no_3d_e_lances_novos():
    ed = edificio_exemplo()
    tipo = _pav(ed, "Tipo")
    p1 = _p1(ed)
    cantos = contorno_do_pilar(p1, p1.lance(tipo.id))
    k = min(range(4), key=lambda i: abs(cantos[i][0] - 0.1) + abs(cantos[i][1] - 0.2))
    novo = cm.mover_vertice(ed, p1.id, k, (0.3, 0.2), tipo.id).alterados[0].depois
    prismas = solidos_do_pilar(ed, novo)
    assert prismas and all(abs(pg.area_assinada(pr.contorno)) == pytest.approx(0.12) for pr in prismas)
    # planta: o contorno é o trapézio e a dimensão passa a ser a área (0,12 m² = 1200 cm²)
    from estructo import planta as pl
    ed.pilares[ed.pilares.index(p1)] = novo
    (f,) = [f for f in pl.figuras_da_planta(ed, tipo.id) if f.elemento_id == p1.id and f.camada == "ativo"]
    assert f.dimensao == "A=1200 cm²" and abs(pg.area_assinada(f.contornos[0])) == pytest.approx(0.12)


def test_ponta_da_viga_arrasta_a_extremidade():
    ed = edificio_exemplo()
    tipo = _pav(ed, "Tipo")
    v1 = next(v for v in tipo.vigas if v.nome == "V1")   # (0; 0) → (14; 0)
    dif = cm.mover_vertice(ed, v1.id, 1, (12.0, 0.0), tipo.id)
    assert dif.alterados[0].depois.pontos == [(0.0, 0.0), (12.0, 0.0)]
    assert v1.pontos == [(0.0, 0.0), (14.0, 0.0)]       # o comando só descreve; quem aplica é o histórico
    with pytest.raises(cm.ComandoRecusado):
        cm.mover_vertice(ed, v1.id, 1, (0.0, 0.0), tipo.id)


def test_grips_de_vertice_na_planta(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    janela._ao_clicar_no_3d(v1.id, False)
    assert [(g.pos().x(), g.pos().y()) for g in planta.grips_vertice] == [(0.0, 0.0), (14.0, 0.0)]
    alvo = [(12.0, 0.0)]
    planta.resolver_ponto = lambda pos: (alvo[0], None)
    assert planta.pegar_vertice(_pixel(planta, 14.0, 0.0))
    planta.arrastar_vertice(_pixel(planta, 12.0, 0.0))
    planta.soltar_vertice(_pixel(planta, 12.0, 0.0))
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    assert v1.pontos == [(0.0, 0.0), (12.0, 0.0)]
    janela.pilha_desfazer.undo()
    assert next(v for v in tipo.vigas if v.nome == "V1").pontos == [(0.0, 0.0), (14.0, 0.0)]
    # pilar: quatro grips nos cantos; o arrasto deixa o pilar poligonal
    p1 = _p1(ed)
    janela._ao_clicar_no_3d(p1.id, False)
    for _ in range(25):                                  # aproxima no pilar (20 × 40 cm), como o usuário faria
        planta.zoom_em(_pixel(planta, 0.0, 0.0), 1.3)
    grips = [(g.pos().x(), g.pos().y()) for g in planta.grips_vertice]
    assert len(grips) == 4 and (pytest.approx(0.1), pytest.approx(0.2)) in [(pytest.approx(x), pytest.approx(y)) for x, y in grips]
    k = min(range(4), key=lambda i: abs(grips[i][0] - 0.1) + abs(grips[i][1] - 0.2))
    alvo[0] = (0.3, 0.2)
    assert planta.pegar_vertice(_pixel(planta, *grips[k]))
    planta.soltar_vertice(_pixel(planta, 0.3, 0.2))
    assert _p1(ed).forma == "Poligonal"
    assert len(planta.grips_vertice) == 4                # segue escolhido, com os grips no polígono novo
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_pilar_poligonal_salvo_e_aberto(tmp_path):
    from estructo.modelo import Obra, Projeto
    from estructo.modelo import arquivo
    ed = edificio_exemplo()
    tipo = _pav(ed, "Tipo")
    p1 = _p1(ed)
    novo = cm.mover_vertice(ed, p1.id, 0, (-0.2, -0.3), tipo.id).alterados[0].depois
    ed.pilares[ed.pilares.index(p1)] = novo
    caminho = arquivo.salvar(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]), tmp_path / "p.estr")
    aberto = next(p for p in arquivo.abrir(caminho).edificios[0].pilares if p.nome == "P1")
    assert aberto.forma == "Poligonal" and aberto.lances[0].poligono == novo.lances[0].poligono


def test_pilar_poligonal_recusa_ponto_fixo_e_volta_a_retangular_pelo_b_h():
    """Revisor M: o ponto fixo moveria x;y e com eles o polígono; fica recusado. b × h digitados no painel voltam a
    seção a retangular (D-42)."""
    from estructo.modelo.elementos import alterar_secao
    ed = edificio_exemplo()
    tipo = _pav(ed, "Tipo")
    p1 = _p1(ed)
    novo = cm.mover_vertice(ed, p1.id, 0, (-0.2, -0.3), tipo.id).alterados[0].depois
    ed.pilares[ed.pilares.index(p1)] = novo
    with pytest.raises(cm.ComandoRecusado):
        cm.fixar_canto_pilar(ed, novo.id, "Canto 1", tipo.id)
    alterar_secao(novo, tipo.id, b=0.25, escopo="todas")
    assert all(lc.poligono is None and lc.b == 0.25 for lc in novo.lances) and novo.forma == "Retangular"


def test_viga_que_termina_no_pilar_nao_e_puxada(qtbot):
    """Revisor m2: ponta dentro do pilar P1 (0; 0), perto do eixo de V1 (y = 0): a captura no pilar vale."""
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    n = len(tipo.vigas)
    janela.iniciar_comando("modelagem.viga")
    planta.ponto_escolhido((0.05, 4.0))
    planta.ponto_escolhido((0.05, 0.15))
    assert planta.concluir_viga()
    assert len(tipo.vigas) == n + 1 and tipo.vigas[-1].pontos == [(0.05, 4.0), (0.05, 0.15)]
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_painel_do_pilar_poligonal_trava_b_e_h(qtbot):
    """Pedido de 10/11/2026 00h02: no pilar poligonal, b e h ficam vazios e travados; Forma Retangular volta ao b × h."""
    janela, planta, ed, tipo = _janela(qtbot)
    p1 = _p1(ed)
    janela._executar_dominio(cm.mover_vertice(ed, p1.id, 0, (-0.2, -0.3), tipo.id))
    p1 = _p1(ed)
    janela._selecionar_do_3d(frozenset({p1.id}))
    b, h = janela.inspector.campos["b"], janela.inspector.campos["h"]
    assert not b.isEnabled() and not h.isEnabled() and b.valor() is None and b.editor.text() == ""
    janela._aplicar_propriedades({"forma": "Retangular"})
    assert all(lc.poligono is None for lc in p1.lances) and p1.forma == "Retangular"
    janela._selecionar_do_3d(frozenset({p1.id}))
    assert janela.inspector.campos["b"].isEnabled() and janela.inspector.campos["b"].valor() == pytest.approx(0.2)
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_grips_na_seta_de_inclinacao_e_no_eixo(qtbot):
    """Pedidos de 10/11/2026 04h59 (seta de inclinação) e 05h11 (eixos): escolhidos, os dois pontos viram grips e o
    arrasto move só aquele ponto; Ctrl+Z volta. Seta de (1;1) a (3;1): a ponta vai a (3;2). Eixo A de (−1;0) a (15;0):
    a ponta final vai a (16;0)."""
    from estructo.modelo.elementos import DesenhoPlanta, Eixo
    janela, planta, ed, tipo = _janela(qtbot)
    seta = DesenhoPlanta("Inclinação", "I1", pontos=[(1.0, 1.0), (3.0, 1.0)], texto="Rampa", inclinacao=8.0)
    eixo = Eixo("A", pontos=[(-1.0, 0.0), (15.0, 0.0)])
    assert janela._executar_dominio(cm.criar(ed, seta, tipo.id))
    assert janela._executar_dominio(cm.criar(ed, eixo))
    for ident, ponta, k, novo, esperado in (
            (seta.id, (3.0, 1.0), 1, (3.0, 2.0), [(1.0, 1.0), (3.0, 2.0)]),
            (eixo.id, (15.0, 0.0), 1, (16.0, 0.0), [(-1.0, 0.0), (16.0, 0.0)])):
        planta.selecionar([ident])
        planta._mostrar_grips_vertice()
        antes = [(g.pos().x(), g.pos().y()) for g in planta.grips_vertice]
        assert antes[k] == ponta and len(antes) == 2
        alvo = [novo]
        planta.resolver_ponto = lambda pos, a=alvo: (a[0], None)
        assert planta.pegar_vertice(_pixel(planta, *ponta))
        planta.arrastar_vertice(_pixel(planta, *novo))
        planta.soltar_vertice(_pixel(planta, *novo))
        _, _, _, obj = cm.localizar(ed, ident)
        assert [tuple(p) for p in obj.pontos] == esperado
        janela.pilha_desfazer.undo()
        assert tuple(cm.localizar(ed, ident)[3].pontos[k]) == ponta
    with pytest.raises(cm.ComandoRecusado):
        cm.mover_vertice(ed, seta.id, 1, (1.0, 1.0), tipo.id)          # seta sem comprimento
