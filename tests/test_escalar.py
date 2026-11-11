"""J.13 Escalar objeto (pedido do Eng. Rodrigo, 11/11/2026 00h33): só textos, desenhos e anotações; os elementos
estruturais não escalam.

Oráculo: homotetia p' = c + f·(p − c), conta à mão em cada teste; tamanhos em mm de papel multiplicam por f."""
import pytest

from estructo.desenho import cotas as ct
from estructo.modelo import DesenhoPlanta
from estructo.modelo import comandos as cm


def _ed():
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    return ed, next(p for p in ed.pavimentos if p.nome == "Tipo")


def test_texto_e_nota_escalam_em_volta_do_ponto_base():
    """Centro (1;1), fator 2: texto em (3;2) vai para 1 + 2·2 = 5 e 1 + 2·1 = 3; altura 2,5 → 5 mm. Nota de (0;0) a
    (2;1) com largura 50 e margem 1,5: (−1;−1) e (3;1), largura 100, margem 3."""
    ed, pav = _ed()
    texto = DesenhoPlanta("Texto", "T1", pontos=[(3.0, 2.0)], texto="SALA", altura_texto=2.5)
    nota = DesenhoPlanta("Nota", "N1", pontos=[(0.0, 0.0)], texto="ver", largura=50.0, margem=1.5)
    pav.desenhos += [texto, nota]
    pilar = next(p for p in ed.pilares if p.nome == "P1")
    x0 = pilar.x
    dif = cm.escalar(ed, [texto.id, nota.id, pilar.id], (1.0, 1.0), 2.0)
    assert [e.id for e in dif.alterados] == [texto.id, nota.id]         # o pilar fica fora
    cm.aplicar(ed, dif)
    assert texto.pontos == [pytest.approx((5.0, 3.0))] and texto.altura_texto == pytest.approx(5.0)
    assert nota.pontos == [pytest.approx((-1.0, -1.0))]
    assert nota.largura == pytest.approx(100.0) and nota.margem == pytest.approx(3.0)
    assert pilar.x == x0
    # meio: volta ao que era
    cm.aplicar(ed, cm.escalar(ed, [texto.id], (1.0, 1.0), 0.5))
    assert texto.pontos == [pytest.approx((3.0, 2.0))] and texto.altura_texto == pytest.approx(2.5)


def test_so_elementos_estruturais_ou_fator_invalido_recusa():
    ed, pav = _ed()
    pilar = next(p for p in ed.pilares if p.nome == "P1")
    with pytest.raises(cm.ComandoRecusado, match="textos, desenhos"):
        cm.escalar(ed, [pilar.id, pav.vigas[0].id], (0.0, 0.0), 2.0)
    texto = DesenhoPlanta("Texto", "T1", pontos=[(3.0, 2.0)])
    pav.desenhos.append(texto)
    for f in (0.0, -1.0, float("nan"), float("inf")):
        with pytest.raises(cm.ComandoRecusado, match="positivo"):
            cm.escalar(ed, [texto.id], (0.0, 0.0), f)


def test_cota_solta_escala_a_medida_e_mantem_o_texto_do_estilo():
    """Cota linear de (0;0) a (2;0), linha em y = −1, escalada 1,5 em (0;0): (3;0) e linha em −1,5; mede 300 cm. A
    altura do texto da cota é do estilo de cota: não muda."""
    ed, pav = _ed()
    cota = DesenhoPlanta("Cota linear", "CT1", pontos=[(0.0, 0.0), (2.0, 0.0), (1.0, -1.0)], orientacao="horizontal")
    pav.desenhos.append(cota)
    cm.aplicar(ed, cm.escalar(ed, [cota.id], (0.0, 0.0), 1.5))
    assert cota.pontos == [pytest.approx((0.0, 0.0)), pytest.approx((3.0, 0.0)), pytest.approx((1.5, -1.5))]
    assert cota.altura_texto == 2.5
    g = ct.geometria(cota.tipo, cota.pontos, ct.ParametrosCota(), lambda v: v * 0.05, cota.orientacao)
    assert g.texto == "300"


def test_cota_parametrica_continua_no_pilar_e_so_a_linha_escala():
    """Cota amarrada aos cantos de baixo do P1 ((−0,1;−0,2) e (0,1;−0,2)), linha em (0;−0,7), escalada 2 em (0;0):
    os pontos amarrados ficam no pilar (que não escala) e a linha vai para (0;−1,4). Continua medindo 20 cm."""
    ed, pav = _ed()
    mapa = ct.mapa_de_ancoras(ed, pav)
    k1, k2 = ct.ancora_no_ponto(mapa, (-0.1, -0.2)), ct.ancora_no_ponto(mapa, (0.1, -0.2))
    cota = DesenhoPlanta("Cota linear", "CT1", pontos=[(-0.1, -0.2), (0.1, -0.2), (0.0, -0.7)], ancoras=[k1, k2],
                         orientacao="horizontal")
    pav.desenhos.append(cota)
    cm.aplicar(ed, cm.escalar(ed, [cota.id], (0.0, 0.0), 2.0))
    assert cota.ancoras == [k1, k2]
    pontos, perdida = ct.pontos_da_cota(cota, ct.mapa_de_ancoras(ed, pav))
    assert not perdida
    assert pontos == [pytest.approx((-0.1, -0.2)), pytest.approx((0.1, -0.2)), pytest.approx((0.0, -1.4))]


# --- interface ---------------------------------------------------------------------------------
def _janela_com_texto(qtbot):
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    texto = DesenhoPlanta("Texto", "T1", pontos=[(3.0, 2.0)], texto="SALA", altura_texto=2.5)
    assert janela._executar_dominio(cm.criar(ed, texto, tipo.id))
    return janela, planta, ed, tipo, texto


def test_botao_escalar_no_ribbon_e_na_linha_de_comando(qtbot):
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    assert "editar.escalar" in janela.ribbon.botoes and janela.registro.implementado("editar.escalar")
    assert [c.id for c, _r in janela.registro.sugestoes("SC")][0] == "editar.escalar"
    assert "editar.escalar" in [c.id for c, _r in janela.registro.sugestoes("scale")]
    # só um pilar escolhido: não começa e explica
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    janela._selecionar_do_3d(frozenset({p1.id}))
    assert janela.registro.executar("editar.escalar") is False or planta.comando != "escalar"
    assert "estruturais não escalam" in janela.statusBar().currentMessage()


def test_escalar_por_fator_digitado_ignora_o_pilar(qtbot):
    """Texto em (3;2) e o P1 escolhidos; base (1;1), fator 2 digitado: o texto vai para (5;3) com 5 mm; o P1 fica.
    Volta ao Selecionar; Ctrl+Z desfaz."""
    janela, planta, ed, tipo, texto = _janela_com_texto(qtbot)
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    x0 = p1.x
    janela._selecionar_do_3d(frozenset({texto.id, p1.id}))
    janela.registro.executar("editar.escalar")
    assert planta.comando == "escalar" and "não escala" in janela.statusBar().currentMessage()
    assert janela.nome_comando.text().startswith("Escalar") and "fator" in janela.dica_comando.text()
    planta.ponto_escolhido((1.0, 1.0))
    assert planta.digitar("2")
    assert planta.comando is None
    novo = next(d for d in tipo.desenhos if d.id == texto.id)
    assert novo.pontos == [pytest.approx((5.0, 3.0))] and novo.altura_texto == pytest.approx(5.0)
    assert p1.x == x0
    janela.pilha_desfazer.undo()
    novo = next(d for d in tipo.desenhos if d.id == texto.id)
    assert novo.pontos == [pytest.approx((3.0, 2.0))] and novo.altura_texto == pytest.approx(2.5)


def test_escalar_por_referencia_com_cliques_e_previa(qtbot):
    """Base (0;0), referência (1;0) e novo (0;3): fator 3 / 1 = 3; o texto (3;2) vai para (9;6), altura 7,5 mm. A
    prévia, com o cursor em (0;2), mostra a caixa do texto escalada 2 vezes."""
    janela, planta, ed, tipo, texto = _janela_com_texto(qtbot)
    janela._selecionar_do_3d(frozenset({texto.id}))
    janela.registro.executar("editar.escalar")
    caixa = planta.moveis[0]
    planta.ponto_escolhido((0.0, 0.0))
    planta.ponto_escolhido((1.0, 0.0))
    planta.ponto_cursor = (0.0, 2.0)
    planta._desenhar_previa()
    planta.ponto_escolhido((0.0, 3.0))
    novo = next(d for d in tipo.desenhos if d.id == texto.id)
    assert novo.pontos == [pytest.approx((9.0, 6.0))] and novo.altura_texto == pytest.approx(7.5)
    assert planta.comando is None and len(caixa) == 4


def test_u_tira_a_referencia_e_fator_invalido_nao_conclui(qtbot):
    janela, planta, ed, tipo, texto = _janela_com_texto(qtbot)
    janela._selecionar_do_3d(frozenset({texto.id}))
    janela.registro.executar("editar.escalar")
    planta.ponto_escolhido((0.0, 0.0))
    assert not planta.digitar("0.0001") and planta.comando == "escalar"       # menor que 0,001: continua
    planta.ponto_escolhido((1.0, 0.0))
    assert planta.desfazer_ponto() and planta.base2 is None and planta.base == (0.0, 0.0)
    assert planta.desfazer_ponto() and planta.base is None and planta.comando == "escalar"
