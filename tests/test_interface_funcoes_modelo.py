"""Thread «Interface e funções» (15/11/2026), lote 5: comandos da aba Modelo que estavam em construção (P.10).
Oráculos à mão no edifício de teste (`tools.exemplo_3d.edificio_exemplo`, pavimento Tipo): vigas V1 (y = 0) a V7
(x = 14) nos eixos dos pilares, b = 15 cm, todas com as pontas em pilares."""
from __future__ import annotations

import pytest

from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import referencia_externa as rx
from estructo.modelo import Eixo
from estructo.modelo import comandos as cm
from estructo.modelo import comandos_modelador as cmd
from estructo.modelo import consultas_planta as cq
from estructo.modelo import elementos as el
from tests.apoios_de_teste import pilares_em
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)

LOTE_5 = ("modelagem.editar_eixos", "modelagem.furos", "modelagem.interferencias", "modelo.regerar",
          "modelagem.referencia", "modelagem.verificar", "modelagem.conectividade")


def test_lote_5_deixa_de_estar_em_construcao(janela_planta):  # noqa: F811
    janela, *_ = janela_planta
    assert all(janela.registro.implementado(i) for i in LOTE_5)


def test_editar_eixos_renomeia_e_move_com_um_desfazer(janela_planta):  # noqa: F811
    janela, _planta, ed, _tipo = janela_planta
    ed.eixos[:] = [Eixo("A", pontos=[(0.0, -1.0), (0.0, 12.0)], orientacao="Vertical"),
                   Eixo("B", pontos=[(20.0, -1.0), (20.0, 12.0)], orientacao="Vertical")]
    a, b = ed.eixos
    vistos = []

    def responder(linhas):
        vistos.extend(linhas)
        return {a.id: {"nome": "A1", "pontos": [(0.0, -1.0), (0.0, 12.0)]},
                b.id: {"nome": "B", "pontos": [(21.0, -1.0), (21.0, 12.0)]}}
    janela.comandos_modelador.pedir_eixos = responder
    assert janela.registro.executar("modelagem.editar_eixos") is not False
    assert vistos[0] == (a.id, "A", 0.0, -1.0, 0.0, 12.0)
    assert (a.nome, b.pontos, a.orientacao, b.orientacao) == ("A1", [(21.0, -1.0), (21.0, 12.0)], "Vertical", "")
    janela.pilha_desfazer.undo()
    assert (a.nome, b.pontos) == ("A", [(20.0, -1.0), (20.0, 12.0)])
    with pytest.raises(cm.ComandoRecusado, match="outro eixo B"):
        cmd.editar_eixos(ed, {a.id: {"nome": "B"}})
    with pytest.raises(cm.ComandoRecusado, match="outro eixo B"):       # o espaço no fim não faz outro nome
        cmd.editar_eixos(ed, {a.id: {"nome": "B "}})
    with pytest.raises(cm.ComandoRecusado, match="distintas"):
        cmd.editar_eixos(ed, {a.id: {"pontos": [(1.0, 1.0), (1.0, 1.0)]}})


def test_furos_e_shafts_abre_os_tres_comandos(janela_planta):  # noqa: F811
    janela, planta, _ed, tipo = janela_planta
    menu = janela.comandos_modelador.menu_furos()
    assert [x.text() for x in menu.actions()] == ["Shaft (abertura em laje)", "Furo em laje (passagem)", "Furo em viga"]
    menu.actions()[1].trigger()
    assert janela._lancar_abertura([(6.0, 6.0), (6.5, 6.0), (6.5, 6.5), (6.0, 6.5)])
    assert tipo.aberturas[-1].tipo == "Furo em laje"
    planta.cancelar()
    menu.actions()[2].trigger()
    assert planta.comando == "furo_viga"


def test_interferencias_das_instalacoes():
    """Shaft de (2,0; 4,9) a (2,5; 5,2) sobre a V2 (eixo y = 5, faces em 4,925 e 5,075): área comum
    0,5 × 0,15 = 0,075 m² = 750 cm²."""
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    tipo = next(p for p in ed.pavimentos if p.nome == "Tipo")
    assert cq.interferencias_de_instalacoes(ed) == []
    l1 = next(lj for lj in tipo.lajes if lj.nome == "L1")
    tipo.aberturas.append(el.Abertura("A9", laje_id=l1.id, contorno=[(2.0, 4.9), (2.5, 4.9), (2.5, 5.2), (2.0, 5.2)]))
    achadas = cq.interferencias_de_instalacoes(ed)
    assert [(i.pavimento, i.a_nome, i.b_nome) for i in achadas] == [("Tipo", "A9", "V2")]
    assert achadas[0].area == pytest.approx(0.075)


def test_regerar_redesenha_as_plantas(janela_planta, monkeypatch):  # noqa: F811
    janela, planta, *_ = janela_planta
    vezes = []
    monkeypatch.setattr(planta, "redesenhar", lambda *a, **k: vezes.append(1))
    assert janela.registro.executar("modelo.regerar") is not False
    assert vezes


def _dxf_em_cm(caminho):
    """Arquitetura em cm ($INSUNITS = 5): linha (0; 0)–(450; 0), círculo de centro (100; 100) e raio 50, um bloco
    com a linha (0; 0)–(100; 0) inserido em (200; 300) e um texto (fica de fora)."""
    import ezdxf
    doc = ezdxf.new()
    doc.header["$INSUNITS"] = 5
    bloco = doc.blocks.new("PORTA")
    bloco.add_line((0, 0), (100, 0))
    msp = doc.modelspace()
    msp.add_line((0, 0), (450, 0))
    msp.add_circle((100, 100), 50)
    msp.add_blockref("PORTA", (200, 300))
    msp.add_text("SALA")
    doc.saveas(caminho)


def test_referencia_externa_em_tamanho_real(janela_planta, tmp_path):  # noqa: F811
    """Em m: linha (0; 0)–(4,5; 0), círculo (1; 1) r = 0,5, a linha do bloco (2; 3)–(3; 3); sem o texto. Em qualquer
    escala da planta o fator é 1 (tamanho real). Ligar/desligar esconde a referência."""
    janela, planta, ed, tipo = janela_planta
    arquivo = tmp_path / "arquitetura.dxf"
    _dxf_em_cm(arquivo)
    janela.comandos_modelador.pedir_referencia = lambda: (str(arquivo), "m")
    assert janela.registro.executar("modelagem.referencia") is not False
    ref = tipo.desenhos[-1]
    assert rx.e_referencia(ref) and ref.nome == "REF arquitetura"
    for escala in (50, 100):
        prims, anots = dt.expandir(ref, escala)
        assert anots == []
        resumo = sorted((p.tipo, [tuple(round(c, 9) for c in q) for q in p.pontos], round(p.raio, 9)) for p in prims)
        assert resumo == [("Círculo", [(1.0, 1.0)], 0.5), ("Linha", [(0.0, 0.0), (4.5, 0.0)], 0.0),
                          ("Linha", [(2.0, 3.0), (3.0, 3.0)], 0.0)]
    assert el.validar_desenho(ref, "d") == []
    assert planta.itens_desenho.get(ref.id)
    janela.registro.executar("modelo.referencias_visiveis")
    assert not planta.itens_desenho.get(ref.id)
    janela.registro.executar("modelo.referencias_visiveis")
    assert planta.itens_desenho.get(ref.id)
    janela.pilha_desfazer.undo()
    assert ref not in tipo.desenhos
    vazio = tmp_path / "vazio.dxf"
    import ezdxf
    ezdxf.new().saveas(vazio)
    with pytest.raises(cm.ComandoRecusado, match="não tem linhas"):
        rx.inserir_referencia(ed, tipo.id, vazio)


def test_conectividade_acha_ponta_solta_e_pilar_sem_viga(janela_planta):  # noqa: F811
    """Tipo do exemplo: tudo ligado. V9 de (2; 0) a (2; −1,5): começa sobre a V1 (a 0 do eixo, b/2 = 7,5 cm) e
    termina solta. O pilar novo em (20; 0) não tem viga."""
    janela, planta, ed, tipo = janela_planta
    assert cq.conectividade(ed, tipo.id) == []
    v9 = el.Viga("V9", b=0.15, h=0.40, pontos=[(2.0, 0.0), (2.0, -1.5)])
    pilar, = pilares_em(ed, (20.0, 0.0))
    janela._executar_dominio(cm.criar(ed, v9, tipo.id))
    planta.redesenhar()
    achadas = cq.conectividade(ed, tipo.id)
    assert [(d.nome, d.problema) for d in achadas] == [
        ("V9", "ponta final solta (balanço): confira o apoio"), (pilar.nome, "nenhuma viga chega no pilar nesta planta")]
    vistos = []
    janela.comandos_modelador.mostrar_consulta = lambda titulo, linhas, nota="": vistos.extend(linhas)
    assert janela.registro.executar("modelagem.conectividade") is not False
    assert vistos[0] == ("V9", "ponta final solta (balanço): confira o apoio")
    assert v9.id in janela._selecao_3d
    vistos.clear()
    assert janela.registro.executar("modelagem.verificar") is not False
    assert vistos[0][0] == "Consistência do projeto"
    assert ("Interferências", "Nenhuma nesta planta") in vistos
    assert ("V9", "ponta final solta (balanço): confira o apoio") in vistos


def test_referencia_externa_com_bloco_espelhado(tmp_path):
    """DXF em m com o bloco PORTA (arco de centro (1; 0), r = 0,8, de 0° a 90°; círculo (2; 1), r = 0,5; polilinha
    (0; 0)–(1; 1)) inserido em (10; 0) com xscale = −1 (espelhado: x → 10 − x). No global: arco de centro (9; 0) indo de
    (9; 0,8) a (8,2; 0), anti-horário de 90° a 180° (início 90°, varredura 90°); círculo (8; 1); polilinha
    (10; 0)–(9; 1). O ezdxf entrega as peças do bloco espelhado com extrusão (0, 0, −1)."""
    import math

    import ezdxf
    doc = ezdxf.new()
    doc.header["$INSUNITS"] = 6
    bloco = doc.blocks.new("PORTA")
    bloco.add_arc((1, 0), 0.8, 0, 90)
    bloco.add_circle((2, 1), 0.5)
    bloco.add_lwpolyline([(0, 0), (1, 1)])
    doc.modelspace().add_blockref("PORTA", (10, 0), dxfattribs={"xscale": -1})
    arquivo = tmp_path / "espelhado.dxf"
    doc.saveas(arquivo)
    arco, circulo, poli = rx.primitivas_do_dxf(arquivo)[0]
    assert arco.pontos[0] == pytest.approx((9.0, 0.0)) and arco.raio == pytest.approx(0.8)
    assert (math.degrees(arco.inicio), math.degrees(arco.varredura)) == pytest.approx((90.0, 90.0))
    assert circulo.pontos[0] == pytest.approx((8.0, 1.0))
    assert [tuple(q) for q in poli.pontos] == [pytest.approx((10.0, 0.0)), pytest.approx((9.0, 1.0))]
