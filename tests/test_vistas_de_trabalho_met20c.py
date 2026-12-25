"""MET.20c: vistas em qualquer plano, lançamento de perfis nelas e a barra de aço em qualquer posição.

Oráculos: geometria analítica feita à mão no próprio teste, massa por metro do catálogo do fabricante e o pedido do Eng.
Rodrigo de 25/12/2026 («vistas em qualquer plano, para facilitar o lançamento dos perfis»).
"""
import math
from dataclasses import replace

import pytest

from estructo.aplicacoes import vista_de_trabalho as av
from estructo.modelo import ERRO, Edificio, Obra, Pavimento, Projeto, adicionar_edificio, validar
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import pre_moldado as pm
from estructo.modelo import vistas_trabalho as vt
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from estructo.modelo.revisoes import calcular_hash

W, HP, L = "W 310 × 38,7", "HP 250 × 62,0", "W 200 × 15,0"


def _galpao():
    """Dois vãos de 6 m por 5 m de largura; mezanino a 4 m e cobertura a 7 m, com viga nos dois lados."""
    f, m, c = (Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Mezanino", 4.0, 4.0, "Tipo"),
               Pavimento("Cobertura", 7.0, 3.0, "Cobertura"))
    e = Edificio(nome="Galpão", uso="Residencial", tipo_estrutura=pm.METALICA, pavimentos=[f, m, c])
    p = Projeto(obra=Obra("X", autores=["A"]))
    adicionar_edificio(p, e)
    for k, (x, y) in enumerate(((0.0, 0.0), (6.0, 0.0), (12.0, 0.0), (0.0, 5.0), (6.0, 5.0), (12.0, 5.0))):
        q = el.Pilar(nome=f"P{k + 1}", x=x, y=y, nasce_pavimento_id=f.id, morre_pavimento_id=c.id)
        q.lances = [el.LancePilar(z.id, perfil=HP) for z in (m, c)]
        e.pilares.append(q)
    for pav in (m, c):
        for k, y in enumerate((0.0, 5.0)):
            pav.vigas.append(el.Viga(nome=f"V{k + 1}", pontos=[(0.0, y), (6.0, y), (12.0, y)], perfil=W))
    return p, e


def _executar(p, e, dif):
    cm.Historico(p).executar(dif)


# --- o plano --------------------------------------------------------------------------------------------------------
def test_plano_por_dois_pontos_e_vertical():
    v = vt.por_dois_pontos((1.0, 2.0, 0.0), (4.0, 6.0, 3.0))              # em planta: (3; 4), comprimento 5
    assert v.u == pytest.approx((0.6, 0.8, 0.0)) and v.v == pytest.approx((0.0, 0.0, 1.0)) and v.vertical
    assert v.no_plano((4.0, 6.0, 3.0)) == pytest.approx((5.0, 3.0, 0.0))
    assert v.no_espaco(10.0, 2.5) == pytest.approx((7.0, 10.0, 2.5))
    assert v.normal == pytest.approx((0.8, -0.6, 0.0))                    # u × v
    with pytest.raises(vt.PlanoInvalido):
        vt.por_dois_pontos((1.0, 2.0, 0.0), (1.0, 2.0, 3.0))


def test_plano_por_tres_pontos_na_agua_do_telhado():
    # beiral a 7 m em y = 0 e cumeeira a 8,5 m em y = 2: a rampa sobe 1,5 em 2,0, triângulo 3-4-5
    v = vt.por_tres_pontos((0.0, 0.0, 7.0), (12.0, 0.0, 7.0), (6.0, 2.0, 8.5))
    assert v.u == pytest.approx((1.0, 0.0, 0.0)) and v.v == pytest.approx((0.0, 0.8, 0.6))
    assert v.no_plano((6.0, 2.0, 8.5)) == pytest.approx((6.0, 2.5, 0.0))
    assert v.no_plano((0.0, 0.0, 8.0))[2] == pytest.approx(0.8)          # distância de quem está 1 m acima do beiral
    assert v.paralela(0.8).no_plano((0.0, 0.0, 8.0))[2] == pytest.approx(0.0)
    with pytest.raises(vt.PlanoInvalido):
        vt.por_tres_pontos((0, 0, 0), (1, 1, 1), (3, 3, 3))


def test_vistas_prontas_e_vizinha():
    _p, e = _galpao()
    vistas = vt.prontas(e)
    assert [v.nome for v in vistas if v.grupo == vt.PLANTA] == ["Fundação", "Mezanino", "Cobertura"]
    assert [v.nome for v in vistas if v.grupo == vt.ALINHAMENTO] == ["Pilares P1, P2, P3", "Pilares P4, P5, P6", "Pilares P1, P4",
                                                                    "Pilares P2, P5", "Pilares P3, P6"]
    frente = next(v for v in vistas if v.nome == "Pilares P1, P2, P3")
    assert frente.no_plano((6.0, 0.0, 4.0)) == pytest.approx((6.0, 4.0, 0.0))
    assert vt.vizinha(vistas, frente, -1).nome == "Pilares P4, P5, P6" and vt.vizinha(vistas, frente, 1) is None


# --- o que aparece e a captura --------------------------------------------------------------------------------------
def test_conteudo_da_vista_e_capturas():
    _p, e = _galpao()
    frente = next(v for v in vt.prontas(e) if v.nome == "Pilares P1, P2, P3")
    c = av.conteudo(e, frente, divisoes=3)
    no_plano = {(x.peca.nome, x.peca.tipo) for x in c.pecas if x.situacao == "no plano"}
    assert no_plano == {("P1", "Pilar"), ("P2", "Pilar"), ("P3", "Pilar"), ("V1", "Viga")}
    assert {r.nome for r in c.referencias} >= {"Fundação", "Mezanino", "Cobertura"}
    no = av.capturar(c, (5.95, 3.96), 0.2)
    assert no.tipo == "Extremo" and no.espaco == pytest.approx((6.0, 0.0, 4.0))
    terco = av.capturar(c, (2.04, 7.03), 0.2)
    assert terco.tipo == "Divisão" and terco.espaco == pytest.approx((2.0, 0.0, 7.0))
    assert av.capturar(c, (3.0, 5.5), 0.2) is None


@pytest.mark.parametrize("texto, esperado", [("3;4,5", (3.0, 4.5)), ("@1,5;-1", (2.5, 1.0)), ("5<90", (1.0, 7.0)), ("2", (3.0, 2.0)),
                                             ("6;0;4", (6.0, 4.0))])
def test_coordenada_digitada(texto, esperado):
    vista = vt.por_dois_pontos((0.0, 0.0, 0.0), (1.0, 0.0, 0.0))
    assert av.ponto_digitado(texto, vista, anterior=(1.0, 2.0), cursor=(9.0, 2.0)) == pytest.approx(esperado)


def test_coordenada_invalida_ou_fora_do_plano():
    vista = vt.por_dois_pontos((0.0, 0.0, 0.0), (1.0, 0.0, 0.0))
    for texto in ("", "abc", "@1;2", "6;3;4"):               # sem ponto anterior; e o ponto a 3 m do plano
        with pytest.raises(ValueError):
            av.ponto_digitado(texto, vista)


# --- lançar ---------------------------------------------------------------------------------------------------------
def test_o_traco_vira_pilar_viga_ou_barra():
    p, e = _galpao()
    assert av.tipo_do_traco(e, (3.0, 0.0, 0.0), (3.0, 0.0, 7.0)) == "Pilar"
    assert av.tipo_do_traco(e, (3.0, 0.0, 0.0), (3.0, 0.0, 5.5)) == "Barra"            # montante que para no meio do lance
    assert av.tipo_do_traco(e, (0.0, 0.0, 4.0), (0.0, 5.0, 4.0)) == "Viga"
    assert av.tipo_do_traco(e, (0.0, 0.0, 5.5), (6.0, 0.0, 5.5)) == "Barra"            # travessa entre pavimentos
    assert av.tipo_do_traco(e, (0.0, 0.0, 4.0), (0.0, 5.0, 4.0), av.SO_BARRA) == "Barra"
    _executar(p, e, av.lancar(e, (3.0, 0.0, 7.0), (3.0, 0.0, 0.0), HP, padroes=p.padroes_titulo))
    novo = e.pilares[-1]
    assert (novo.nome, novo.x, novo.y, [x.perfil for x in novo.lances]) == ("P7", 3.0, 0.0, [HP, HP])
    _executar(p, e, av.lancar(e, (0.0, 0.0, 4.0), (0.0, 5.0, 4.0), W, padroes=p.padroes_titulo))
    viga = e.pavimentos[1].vigas[-1]
    assert (viga.nome, viga.perfil, viga.h) == ("V3", W, pytest.approx(0.310)) and viga.pontos == [(0.0, 0.0), (0.0, 5.0)]
    _executar(p, e, av.lancar(e, (0.0, 0.0, 0.0), (6.0, 0.0, 4.0), L, funcao="Contraventamento", articulada=True))
    b = e.barras_metalicas[0]
    assert (b.nome, b.funcao, b.articulada_inicio, b.articulada_fim) == ("B1", "Contraventamento", True, True)
    assert b.comprimento == pytest.approx(math.sqrt(52.0)) and not [x for x in validar(p) if x.severidade == ERRO]
    for a, c in (((0.0, 0.0, 0.0), (6.0, 0.0, 4.0)), ((6.0, 0.0, 4.0), (0.0, 0.0, 0.0)), ((0.0, 0.0, 0.0), (0.0, 0.0, 4.0)),
                 ((1.0, 1.0, 1.0), (1.0, 1.0, 1.01))):       # barra repetida, invertida, pilar sobre P1 e ponto quase igual
        with pytest.raises(cm.ComandoRecusado):
            av.lancar(e, a, c, L)


# --- a barra no modelo ----------------------------------------------------------------------------------------------
def _com_barra(**campos):
    p, e = _galpao()
    b = bm.BarraMetalica("B1", inicio=(0.0, 0.0, 0.0), fim=(6.0, 0.0, 4.0), perfil=W, **campos)
    e.barras_metalicas.append(b)
    return p, e, b


def test_arquivo_hash_e_validacao():
    p, e, b = _com_barra(funcao="Contraventamento", angulo=0.3)
    e.vistas_trabalho.append(replace(vt.por_tres_pontos((0, 0, 7), (12, 0, 7), (6, 2, 8.5)), nome="Água"))
    volta = de_dicionario(para_dicionario(p)).edificios[0]
    assert volta.barras_metalicas == [b] and volta.vistas_trabalho == e.vistas_trabalho
    antes = calcular_hash(p, e)
    e.vistas_trabalho.clear()                              # a vista é só do lançamento
    assert calcular_hash(p, e) == antes
    b.fim = (6.0, 0.0, 7.0)
    assert calcular_hash(p, e) != antes
    b.perfil = "W 999"
    assert any("fora do catálogo" in x.mensagem for x in validar(p))
    b.perfil, b.fim = W, (0.0, 0.0, 0.01)
    assert any("comprimento menor" in x.mensagem for x in validar(p))


def test_aviso_de_que_a_barra_ainda_nao_calcula():
    from estructo.modelo.barras_de_aco import avisos_da_central
    p, e, _b = _com_barra()
    aviso, = [a for a in avisos_da_central(p, e) if a.codigo == "ACO-04"]
    assert "fora do pórtico" in aviso.mensagem and "B1" in aviso.mensagem


def test_mover_girar_espelhar_apagar_e_desfazer():
    p, e, b = _com_barra()
    h = cm.Historico(p)
    d = cm.mover(e, [b.id], 1.0, 2.0)
    h.executar(d)
    assert e.barras_metalicas[0].inicio == pytest.approx((1.0, 2.0, 0.0)) and e.barras_metalicas[0].fim == pytest.approx((7.0, 2.0, 4.0))
    h.desfazer()
    assert e.barras_metalicas[0].inicio == pytest.approx((0.0, 0.0, 0.0))
    e.vistas_trabalho.append(replace(vt.por_dois_pontos((0, 0, 0), (1, 0, 0)), nome="Frente"))
    h.executar(cm.transformar_edificio(e, 1.0, 0.0, math.pi / 2))
    b = e.barras_metalicas[0]
    assert b.fim == pytest.approx((1.0, 6.0, 4.0))         # (6; 0) gira para (0; 6) e anda 1 em x
    assert e.vistas_trabalho[0].no_plano(b.fim) == pytest.approx((6.0, 4.0, 0.0))          # a vista criada vai junto
    h.executar(cm.apagar(e, [b.id]))
    assert not e.barras_metalicas


def test_terca_perpendicular_a_agua():
    # água 3-4-5 subindo em y (normal (0; −0,6; 0,8)): a altura da seção acompanha a normal nos dois sentidos da barra
    for a, b in (((0.0, 0.0, 7.0), (6.0, 0.0, 7.0)), ((6.0, 0.0, 7.0), (0.0, 0.0, 7.0))):
        giro = bm.giro_para(a, b, (0.0, -0.6, 0.8))
        assert abs(giro) == pytest.approx(math.atan2(0.6, 0.8))
        assert bm.eixos_locais(a, b, giro)[2] == pytest.approx((0.0, -0.6, 0.8))


def test_solido_volume_massa_e_posicao():
    from estructo.geometria.solidos import solidos_do_edificio
    _p, e, b = _com_barra()
    s, = solidos_do_edificio(e)[b.id]
    assert s.pavimento_id == e.pavimentos[1].id and s.elemento_id == b.id
    assert bm.massa(b) == pytest.approx(38.7 * math.sqrt(52.0))          # catálogo: 38,7 kg/m
    # sem o raio da mesa com a alma, o sólido fica até 4 % mais leve que o catálogo
    assert 0.95 * bm.massa(b) < s.volume * 7850.0 <= 1.01 * bm.massa(b)
    # a altura do perfil (310 mm) fica no plano vertical da barra: acima do eixo, h/2·cos(ângulo) = 0,155·6/√52
    assert s.z1 == pytest.approx(4.0 + 0.155 * 6.0 / math.sqrt(52.0), abs=2e-3)
    assert max(v[1] for v in s.vertices) == pytest.approx(0.165 / 2, abs=1e-3)               # meia mesa


def test_ifc_com_a_barra(tmp_path):
    ifcopenshell = pytest.importorskip("ifcopenshell")
    from estructo.bim.exportar_ifc import exportar_edificio
    p, e, _b = _com_barra(funcao="Contraventamento")
    destino = tmp_path / "a.ifc"
    exportar_edificio(e, destino, p)
    membro, = [m for m in ifcopenshell.open(str(destino)).by_type("IfcMember") if m.Name == "B1"]
    assert membro.PredefinedType in ("BRACE", "MEMBER", "NOTDEFINED", "USERDEFINED")


# --- a janela -------------------------------------------------------------------------------------------------------
@pytest.fixture
def janela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def test_janela_lanca_desfaz_cria_plano_e_segue_a_selecao(janela, qtbot):
    from PySide6.QtCore import QPoint, Qt
    from estructo_ui.vista_trabalho import quadro as qd
    p, e = _galpao()
    janela.definir_projeto(p)
    janela.trocar_etapa(2)
    assert not janela.ribbon.botoes["metalica.vista_trabalho"].isHidden()
    janela.registro.executar("metalica.vista_trabalho")
    w, = janela.vistas_de_trabalho
    assert w.vista.nome == "Pilares P1, P2, P3" and w.quadro.ferramenta == qd.BARRA
    w.resize(1200, 800)
    qtbot.waitExposed(w)
    w.quadro.grab()                                        # o primeiro desenho enquadra
    for ponto in ((0.05, 0.05), (6.05, 3.95)):             # perto do nó: a captura leva ao nó
        q = w.quadro.na_tela(ponto)
        qtbot.mouseMove(w.quadro, QPoint(round(q.x()), round(q.y())))
        qtbot.mouseClick(w.quadro, Qt.MouseButton.LeftButton, pos=QPoint(round(q.x()), round(q.y())))
    b, = e.barras_metalicas
    assert b.inicio == pytest.approx((0.0, 0.0, 0.0)) and b.fim == pytest.approx((6.0, 0.0, 4.0))
    qtbot.waitUntil(lambda: any(x.peca.id == b.id for x in w.quadro.conteudo.pecas))
    w._peca_clicada(b.id, False)
    assert janela._selecao_3d == {b.id} and janela.inspector.objetos[0].obj is e.barras_metalicas[0]
    janela.inspector.aplicado.emit({"fim_2": 7.0, "funcao": "Diagonal"})
    assert e.barras_metalicas[0].fim == pytest.approx((6.0, 0.0, 7.0)) and e.barras_metalicas[0].funcao == "Diagonal"
    w.desfazer()
    w.desfazer()
    assert not e.barras_metalicas
    # plano inclinado marcado nos nós do edifício, e uma barra digitada nele
    w.usar(qd.PLANO_3)
    for no in ((0.0, 0.0, 7.0), (12.0, 0.0, 7.0), (0.0, 5.0, 4.0)):
        w._no_marcado(no)
    assert w.vista.grupo == vt.SALVA and [v.nome for v in e.vistas_trabalho] == ["Plano 1"]
    for texto in ("0;1", "@6;0"):
        w.coordenada.setText(texto)
        w._ponto_digitado()
    assert len(e.barras_metalicas) + sum(len(q.vigas) for q in e.pavimentos) == 5
    assert len(e.barras_metalicas) == 1                    # fora da cota dos pavimentos: barra
    w.lancar((0.0, 0.0, 7.0), (6.0, 0.0, 7.0))             # em cima da V1
    assert "mesmo alinhamento" in w.statusBar().currentMessage() and len(e.pavimentos[2].vigas) == 2
    w.apagar_vista()
    assert not e.vistas_trabalho
    w.close()
    assert not janela.vistas_de_trabalho


def test_aplicar_perfil_aos_escolhidos(janela):
    p, e = _galpao()
    janela.definir_projeto(p)
    w = janela.abrir_vista_de_trabalho()
    w.definir_selecao({e.pilares[0].id, e.pavimentos[1].vigas[0].id})
    w.campos["perfil"].definir_valor(L)
    assert w.aplicar_aos_escolhidos()
    assert {x.perfil for x in e.pilares[0].lances} == {L} and e.pavimentos[1].vigas[0].perfil == L
    assert e.pavimentos[1].vigas[0].h == pytest.approx(0.200)
    janela.desfazer_modelo()
    assert {x.perfil for x in e.pilares[0].lances} == {HP} and e.pavimentos[1].vigas[0].perfil == W


def test_no_concreto_o_comando_some(janela):
    p, e = _galpao()
    e.tipo_estrutura = pm.MOLDADA_NO_LOCAL
    janela.definir_projeto(p)
    janela.trocar_etapa(2)
    assert janela.ribbon.botoes["metalica.vista_trabalho"].isHidden()
    janela.registro.executar("metalica.vista_trabalho")
    assert not janela.vistas_de_trabalho and "só no edifício metálico" in janela.statusBar().currentMessage()
