"""Thread «Interface e funções» (15/11/2026), lote 2: os comandos de Vigas que estavam em construção (P.10).
Oráculos à mão no edifício de teste (`tools.exemplo_3d.edificio_exemplo`, pavimento Tipo; V1 de (0; 0) a (14; 0),
b = 15 cm, alinhamento pelo eixo)."""
from __future__ import annotations

import pytest

from estructo.modelo import Eixo
from estructo.modelo import comandos as cm
from estructo.modelo import comandos_modelador as cmd
from estructo.modelo import elementos as el
from tests.apoios_de_teste import pilares_em
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)

LOTE_2 = ("vigas.retificar", "vigas.mover_face", "vigas.articular", "vigas.ligacao_pilar", "vigas.cruzamentos")


def _viga(tipo, nome):
    return next(v for v in tipo.vigas if v.nome == nome)


def test_lote_2_deixa_de_estar_em_construcao(janela_planta):  # noqa: F811
    janela, *_ = janela_planta
    assert all(janela.registro.implementado(i) for i in LOTE_2)


def test_retificar_leva_os_vertices_ao_eixo_e_ao_cruzamento(janela_planta):  # noqa: F811
    """Eixos A (x = 0) e 1 (y = 0). V4 desviada para (0,05; 0) e (0,03; 10,5), tolerância de 10 cm (critério):
    - (0,05; 0) está a 5 cm de A e a 0 de 1: vai para o cruzamento (0; 0);
    - (0,03; 10,5) está a 3 cm de A e a 10,5 m de 1: vai para o pé da perpendicular em A, (0; 10,5)."""
    janela, planta, ed, tipo = janela_planta
    ed.eixos[:] = [Eixo("A", pontos=[(0.0, -1.0), (0.0, 12.0)]), Eixo("1", pontos=[(-1.0, 0.0), (15.0, 0.0)])]
    v4 = _viga(tipo, "V4")
    janela._executar_dominio(cm.alterar(ed, v4.id, pontos=[(0.05, 0.0), (0.03, 10.5)]))
    janela._selecionar_do_3d(frozenset({v4.id}))
    assert janela.registro.executar("vigas.retificar") is not False
    assert v4.pontos == [pytest.approx((0.0, 0.0)), pytest.approx((0.0, 10.5))]
    janela.pilha_desfazer.undo()
    assert v4.pontos == [(0.05, 0.0), (0.03, 10.5)]
    # tolerância de 1 cm: os vértices a 5 e 3 cm de A ficam longe; recusa e nada muda
    with pytest.raises(cm.ComandoRecusado):
        cmd.retificar_vigas(ed, [v4.id], 0.01)
    # exceção de eixo por ocorrência (H.3): recusa, como o Ajustar face (revisor J.15i)
    v4.excecoes = {"2": {"pontos": [(0.0, 0.0), (0.0, 10.5)]}}
    with pytest.raises(cm.ComandoRecusado, match="exceção"):
        cmd.retificar_vigas(ed, [v4.id], 0.10)


def test_mover_face_muda_largura_e_excentricidade(janela_planta):  # noqa: F811
    """V1 (eixo em y = 0, b = 15 cm, faces em y = −7,5 e +7,5 cm). O clique (5; 0,07) escolhe a face de cima; o
    destino (5; 0,20) leva essa face a +20 cm. A de baixo fica em −7,5: b = 20 + 7,5 = 27,5 cm e, pelo eixo, a
    excentricidade é o meio das faces: (20 − 7,5)/2 = 6,25 cm."""
    janela, planta, ed, tipo = janela_planta
    v1 = _viga(tipo, "V1")
    janela.registro.executar("vigas.mover_face")
    assert planta.comando == "mover_face"
    planta.ponto_escolhido((5.0, 0.07))
    planta.ponto_escolhido((5.0, 0.20))
    assert planta.comando is None
    assert (v1.b, v1.excentricidade) == pytest.approx((0.275, 0.0625))
    janela.pilha_desfazer.undo()
    assert (v1.b, v1.excentricidade) == pytest.approx((0.15, 0.0))
    with pytest.raises(cm.ComandoRecusado):                 # a face de cima passando da de baixo
        cmd.mover_face(ed, v1.id, (5.0, 0.07), (5.0, -0.10))


def test_articular_alterna_a_ponta_sobre_viga_e_recusa_no_pilar(janela_planta):  # noqa: F811
    janela, planta, ed, tipo = janela_planta
    v9 = el.Viga("V9", b=0.15, h=0.40, pontos=[(2.0, 0.0), (2.0, 5.0)])     # apoiada no meio de V1 e de V2
    janela._executar_dominio(cm.criar(ed, v9, tipo.id))
    janela.registro.executar("vigas.articular")
    planta.ponto_escolhido((2.0, 4.9))
    assert v9.engaste_fim is True and v9.engaste_inicio is False
    janela.registro.executar("vigas.articular")
    planta.ponto_escolhido((2.0, 4.9))
    assert v9.engaste_fim is False
    with pytest.raises(cm.ComandoRecusado, match="pilar"):       # V1 começa no pilar P1
        cmd.alternar_articulacao(ed, _viga(tipo, "V1").id, (0.1, 0.0))


def test_ligacao_forcada_leva_a_ponta_ate_o_pilar(janela_planta):  # noqa: F811
    """Pilar 20 × 40 em (20; 0) e viga de (16; 0) a (19; 0): a ponta final vai ao pé da perpendicular do ponto de
    inserção do pilar na reta y = 0, (20; 0), que está dentro do pilar."""
    janela, planta, ed, tipo = janela_planta
    pilar, = pilares_em(ed, (20.0, 0.0))
    planta.redesenhar()
    v = el.Viga("V9", b=0.15, h=0.40, pontos=[(16.0, 0.0), (19.0, 0.0)])
    ed_pav = tipo
    ed_pav.vigas.append(v)
    planta.redesenhar()
    janela.registro.executar("vigas.ligacao_pilar")
    planta.ponto_escolhido((18.9, 0.02))
    planta.ponto_escolhido((20.0, 0.1))
    assert v.pontos == [(16.0, 0.0), pytest.approx((20.0, 0.0))]
    with pytest.raises(cm.ComandoRecusado, match="não passa"):   # reta de V2 (y = 5): o pé (20; 5) fica fora do pilar
        cmd.ligacao_forcada_com_pilar(ed, _viga(tipo, "V2").id, pilar.id, (14.0, 5.0))


def test_cruzamentos_usa_o_comando_de_apoios(janela_planta):  # noqa: F811
    janela, planta, *_ = janela_planta
    janela.registro.executar("vigas.cruzamentos")
    assert planta.comando == "apoio"
    planta.cancelar()
