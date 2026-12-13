"""M2b (12/12/2026, modelador abaixo de 100 ms): a planta do modelador guarda a cena de cada pavimento.

Oráculo: a mesma planta desenhada inteira numa vista nova (o caminho de sempre, sem cena guardada), na mesma escala de
tela e com a mesma seleção (`_retrato` do MS.2: tipo, Z, dados, caixa, caneta, pincel e texto de cada item, na ordem de
empilhamento). Depois de cada troca de pavimento, comando, desfazer, seleção e zoom, a vista que guarda as cenas tem de
ficar igual item a item; e os dicionários que a seleção e os grips leem (itens, títulos, dimensões) também.

Também: a volta sem mudança usa a cena guardada sem redesenhar (caminho rápido); qualquer mudança do modelo leva a volta
ao redesenho por partes; o orçamento de memória larga a cena usada há mais tempo; as vistas que não são a de trabalho
não guardam nada.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.test_planta_por_partes_ms2 import _desenhada_inteira, _retrato

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


@pytest.fixture(scope="module")
def obra():
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from estructo.modelo import arquivo
    return arquivo.abrir(str(EXEMPLO))


def _vista(qtbot, ed, pav_id, guardar=True):
    from estructo_ui.planta import VistaPlanta
    vista = VistaPlanta(None)
    vista.guardar_cenas = guardar
    qtbot.addWidget(vista)
    vista.resize(1200, 800)
    vista.show()
    vista.carregar(ed, pav_id)
    vista.redesenhar()          # o primeiro desenho é de antes do enquadrar: os tracejados de tela ficam no zoom de agora
    return vista


def _conferir(qtbot, vista, passo):
    inteira = _desenhada_inteira(vista)
    qtbot.addWidget(inteira)
    assert _retrato(vista) == _retrato(inteira), passo
    assert vista.figuras == inteira.figuras, passo
    for nome in ("itens", "rotulos", "rotulos_dim", "marcas_nivel_itens"):
        assert sorted(getattr(vista, nome)) == sorted(getattr(inteira, nome)), (passo, nome)
    assert vista.selecao == inteira.selecao, passo
    assert all(i.scene() is vista.cena for itens in vista.itens.values() for i in itens), passo
    # todo o estado que o desenho deixa na vista e que a cena guardada leva (revisor, 12/12/2026)
    from estructo_ui.planta.cenas import ESTADO_DA_CENA
    for nome in ESTADO_DA_CENA:
        meu, dele = getattr(vista, nome, None), getattr(inteira, nome, None)
        if nome in ("_partes", "_marca_desenhos", "_estilo_pintado", "_faces_apoios", "_desenhos_mantidos"):
            continue                                    # identidades da vista, memória preguiçosa, contas do MS.2
        if isinstance(meu, dict):
            assert sorted(map(str, meu)) == sorted(map(str, dele)), (passo, nome)
        elif isinstance(meu, (list, tuple, set, frozenset)) and dele is not None:
            assert len(meu) == len(dele), (passo, nome)
        else:
            assert meu == dele, (passo, nome)
    assert vista._caixa_total() == pytest.approx(inteira._caixa_total()), passo
    assert vista.cena.sceneRect() == inteira.cena.sceneRect(), passo


def _pavimentos(ed):
    cheios = sorted(ed.pavimentos, key=lambda p: -(len(p.vigas) + len(p.lajes)))
    return [p for p in cheios if p.vigas][:3]


def test_trocas_e_comandos_deixam_a_planta_igual_a_desenhada_inteira(qtbot, obra):
    from estructo.modelo import comandos as cm
    ed = obra.edificios[0]
    a, b, c = _pavimentos(ed)
    h = cm.Historico(obra)
    vista = _vista(qtbot, ed, a.id)
    pilar = next(p for p in ed.pilares if any(f.elemento_id == p.id and f.camada == "ativo" for f in vista.figuras))
    viga_b = b.vigas[len(b.vigas) // 2]
    centro = vista._centro()

    def ir(pav, esperado):
        vista.definir_pavimento(pav.id)
        assert vista.ultima_troca == esperado, (pav.nome, vista.ultima_troca)
        assert vista._centro() == pytest.approx(centro, abs=1e-6)     # a troca não mexe no zoom nem no centro

    passos = [
        ("1ª visita de B", lambda: ir(b, "inteira")),
        ("1ª visita de C", lambda: ir(c, "inteira")),
        ("volta a A sem mudança", lambda: ir(a, "rapida")),
        ("seleciona o pilar em A", lambda: vista.selecionar(frozenset([pilar.id]))),
        ("volta a B com a seleção", lambda: ir(b, "rapida")),
        ("move uma viga de B", lambda: vista.aplicar(h.executar(cm.mover(ed, [viga_b.id], 0.0, 0.03)))),
        ("volta a A depois do comando", lambda: ir(a, "por partes")),
        ("desfaz em A", lambda: vista.aplicar(h.desfazer())),
        ("volta a B depois do desfazer", lambda: ir(b, "por partes")),
        ("volta a A sem mudança de novo", lambda: ir(a, "rapida")),
    ]
    for nome, passo in passos:
        passo()
        _conferir(qtbot, vista, nome)
    # zoom em A e troca: C (guardada noutro zoom) vem por partes; A, que saiu já no zoom novo, volta pela cena guardada
    # (o estilo da seleção repinta as canetas no zoom de agora, como o redesenho)
    vista._aplicar_escala(vista._escala * 1.7)
    vista._mover_centro(*centro)
    centro = vista._centro()
    ir(c, "por partes")
    _conferir(qtbot, vista, "zoom e C")
    ir(a, "rapida")
    _conferir(qtbot, vista, "A depois do zoom")
    assert set(vista._cenas_guardadas) == {b.id, c.id}                 # a de A está no canvas, não na guarda
    vista.redesenhar()
    _conferir(qtbot, vista, "A redesenhada no zoom novo")


def test_marcadores_e_temporarias_acompanham_o_pavimento(qtbot, obra):
    """Os marcadores da consistência e as linhas temporárias não voltam com a cena guardada."""
    from estructo.modelo import consistencia_planta as cp
    ed = obra.edificios[0]
    a, b, _c = _pavimentos(ed)
    vista = _vista(qtbot, ed, a.id)
    vista.definir_pavimento(b.id)
    marcadores = [cp.Marcador(codigo="C-01", severidade="erro", mensagem="teste",
                              ponto=(0.0, 0.0), ids=(), pavimento_id=a.id)]
    vista.linhas_temporarias.append(((0.0, 0.0), (1.0, 1.0)))
    vista.redesenhar_linhas()
    vista.definir_pavimento(a.id)          # as temporárias de B somem; A volta pela cena guardada
    assert not vista.linhas_temporarias and not vista._itens_temporarios
    vista.definir_marcadores(marcadores)
    assert len(vista.itens_marcadores) == 1
    vista.definir_pavimento(b.id)
    assert vista.itens_marcadores == []
    vista.definir_pavimento(a.id)
    assert vista.ultima_troca == "rapida"
    assert len(vista.itens_marcadores) == 1 and vista.itens_marcadores[0].scene() is vista.cena


def test_orcamento_larga_a_cena_mais_antiga(qtbot, obra, monkeypatch):
    from estructo_ui.planta import cenas
    ed = obra.edificios[0]
    a, b, c = _pavimentos(ed)
    vista = _vista(qtbot, ed, a.id)
    vista.definir_pavimento(b.id)
    vista.definir_pavimento(c.id)
    assert list(vista._cenas_guardadas) == [a.id, b.id]
    um = vista._cenas_guardadas[b.id]["bytes"]
    assert um > 0
    monkeypatch.setattr(cenas, "ORCAMENTO_CENAS_MB", (um + 1) / 1024 / 1024)
    vista.definir_pavimento(a.id)          # guarda C; o orçamento só cabe uma: sai B (A saiu da guarda ao voltar)
    assert list(vista._cenas_guardadas) == [c.id]
    vista.definir_pavimento(b.id)
    assert vista.ultima_troca == "inteira"
    _conferir(qtbot, vista, "B desenhada de novo depois do orçamento")


def test_vista_sem_guarda_e_outro_edificio(qtbot, obra):
    ed = obra.edificios[0]
    a, b, _c = _pavimentos(ed)
    vista = _vista(qtbot, ed, a.id, guardar=False)
    cena = vista.cena
    vista.definir_pavimento(b.id)
    assert vista._cenas_guardadas is None and vista.cena is cena     # como antes: a mesma cena, desenhada de novo
    guarda = _vista(qtbot, ed, a.id)
    guarda.definir_pavimento(b.id)
    assert guarda._cenas_guardadas
    guarda.carregar(None)
    assert guarda._cenas_guardadas is None


def test_corte_completo_leva_a_caixa_dos_cortes(qtbot):
    """A caixa dos cortes do pavimento inteiro (desenhados abaixo da planta) volta com a cena: o enquadrar a usa."""
    import dataclasses
    from estructo.modelo import arquivo
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    ed = arquivo.abrir(str(EXEMPLO)).edificios[0]
    tipo = next(p for p in ed.pavimentos if p.cortes)
    tipo.cortes[0] = dataclasses.replace(tipo.cortes[0], tipo="completo")
    outro = next(p for p in ed.pavimentos if p is not tipo and p.vigas)
    vista = _vista(qtbot, ed, tipo.id)
    assert vista.caixa_cortes is not None
    # o lugar do corte completo abaixo da planta já depende do desenho anterior (a planta desenhada do zero o põe noutro
    # x): o oráculo aqui é a própria tela antes de sair do pavimento
    na_tela, caixa = _retrato(vista), vista._caixa_total()
    vista.definir_pavimento(outro.id)
    assert vista.caixa_cortes is None
    vista.definir_pavimento(tipo.id)
    assert vista.ultima_troca == "rapida"
    assert _retrato(vista) == na_tela
    assert vista._caixa_total() == pytest.approx(caixa)


def test_troca_com_isolamento_larga_a_cena_que_nao_fica(qtbot, obra):
    """Com isolamento a cena atual não é guardada: ao ir para um pavimento com cena guardada, ela é largada (nada
    fica solto na vista) e os itens fixos passam para a cena que entra."""
    from PySide6.QtWidgets import QGraphicsScene
    ed = obra.edificios[0]
    a, b, c = _pavimentos(ed)
    vista = _vista(qtbot, ed, a.id)
    vista.definir_pavimento(b.id)
    vista.definir_pavimento(c.id)
    alvo = next(f for f in vista.figuras if f.camada == "ativo")
    vista.definir_isolamento(ocultos=frozenset([alvo.elemento_id]))
    velha = vista.cena
    vista.definir_pavimento(a.id)
    assert vista.cena is not velha
    assert not any(g["cena"] is velha for g in vista._cenas_guardadas.values())
    assert velha.items() == []
    assert vista.grip.scene() is vista.cena
    assert vista.caixa_selecao.scene() is vista.canvas.camada     # M1a: o transitório fica na camada, fora das cenas
    soltas = [x for x in vista.findChildren(QGraphicsScene) if x is not vista.cena
              and not any(g["cena"] is x for g in vista._cenas_guardadas.values()) and x is not velha
              and x is not vista.canvas.camada]
    assert soltas == []
    _conferir(qtbot, vista, "A depois do isolamento")


def test_memoria_preguicosa_que_nao_existia_volta_a_nao_existir(qtbot, obra):
    """`_faces_apoios` só nasce quando uma laje com hachura a pede: a cena guardada antes disso não pode repô-la como
    None (o desenho seguinte quebrava em `_faces_dos_apoios`, achado na medida da OBRA-7)."""
    ed = obra.edificios[0]
    a, _b, _c = _pavimentos(ed)
    vista = _vista(qtbot, ed, a.id)
    vista.__dict__.pop("_faces_apoios", None)
    estado = vista._estado_do_desenho(("_faces_apoios", "figuras"))
    assert "_faces_apoios" not in estado and "figuras" in estado
    vista._faces_apoios = ("chave", None)
    vista._repor_estado(estado, ("_faces_apoios", "figuras"))
    assert "_faces_apoios" not in vars(vista)
    vista.redesenhar()
def test_pre_aquecer_nao_mexe_na_tela_e_a_visita_usa_a_cena_pronta(qtbot, obra):
    """M2b2: montar fora da tela a cena de outro pavimento deixa o pavimento à vista igual (itens, seleção, grip) e a
    visita seguinte entra pelo caminho rápido, igual à planta desenhada do zero; depois de um comando, a cena velha é
    refeita por partes no pré-aquecimento."""
    from estructo.modelo import comandos as cm
    ed = obra.edificios[0]
    a, b, c = _pavimentos(ed)
    vista = _vista(qtbot, ed, a.id)
    pilar = next(p for p in ed.pilares if any(f.elemento_id == p.id and f.camada == "ativo" for f in vista.figuras))
    vista.selecionar(frozenset([pilar.id]))
    antes = _retrato(vista)
    cena, selecao = vista.cena, vista.selecao
    ordem = []
    while (alvo := vista.proximo_a_pre_aquecer()) is not None:
        assert vista.pre_aquecer(alvo)
        ordem.append(alvo)
    assert set(ordem) == {p.id for p in ed.pavimentos} - {a.id}
    assert vista.cena is cena and vista.selecao == selecao and _retrato(vista) == antes
    assert vista.grip.scene() is cena
    _conferir(qtbot, vista, "A depois do pré-aquecimento")
    vista.definir_pavimento(b.id)
    assert vista.ultima_troca == "rapida"
    _conferir(qtbot, vista, "B montada fora da tela")
    h = cm.Historico(obra)
    viga = b.vigas[len(b.vigas) // 2]
    vista.aplicar(h.executar(cm.mover(ed, [viga.id], 0.0, 0.03)))
    assert vista.proximo_a_pre_aquecer() is not None          # todas ficaram velhas
    while (alvo := vista.proximo_a_pre_aquecer()) is not None:
        assert vista.pre_aquecer(alvo)
    vista.definir_pavimento(c.id)
    assert vista.ultima_troca == "rapida"
    _conferir(qtbot, vista, "C refeita fora da tela depois do comando")
    vista.aplicar(h.desfazer())


def test_pre_aquecer_espera_o_comando_e_o_orcamento(qtbot, obra, monkeypatch):
    from estructo_ui.planta import cenas
    ed = obra.edificios[0]
    a, _b, _c = _pavimentos(ed)
    vista = _vista(qtbot, ed, a.id)
    assert vista.proximo_a_pre_aquecer() is not None
    vista.comando = "medir"
    assert vista.proximo_a_pre_aquecer() is None
    vista.comando = None
    monkeypatch.setattr(cenas, "ORCAMENTO_CENAS_MB", 0.0)
    assert vista.proximo_a_pre_aquecer() is None
    vista.pre_aquecer(_b.id)
    assert not vista._cenas_guardadas                          # nem a montada coube
    assert not _vista(qtbot, ed, a.id, guardar=False).proximo_a_pre_aquecer()


def test_parada_conta_desde_o_ultimo_comando_e_a_ultima_entrada(qtbot, obra, monkeypatch):
    """IU.F74: com o cursor parado, um comando (geração), a troca de seleção ou uma tecla no canvas zeram o relógio."""
    from PySide6.QtCore import Qt
    from estructo_ui.planta import cenas
    relogio = [100.0]
    monkeypatch.setattr(cenas.time, "monotonic", lambda: relogio[0])
    ed = obra.edificios[0]
    a, _b, _c = _pavimentos(ed)
    vista = _vista(qtbot, ed, a.id)
    vista.ligar_pre_aquecimento()
    vista._relogio_pre_aquecer.stop()

    def passar(s):
        relogio[0] += s
        return vista._maquina_parada()

    assert not passar(0) and passar(cenas.PARADA_PARA_PRE_AQUECER_S)
    vista.invalidar_cenas()                                    # um comando pelo teclado, sem mexer o mouse
    assert not passar(0.1) and not passar(1.0) and passar(cenas.PARADA_PARA_PRE_AQUECER_S)
    vista.selecao = frozenset(vista.selecao) | {"x"}           # clique sem mexer o mouse
    assert not passar(0.1) and passar(cenas.PARADA_PARA_PRE_AQUECER_S)
    qtbot.keyClick(vista.canvas, Qt.Key.Key_Shift)             # tecla no canvas
    assert not passar(1.0) and passar(cenas.PARADA_PARA_PRE_AQUECER_S)
