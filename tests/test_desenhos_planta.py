"""J.3h: textos, símbolos de nível e de inclinação e caixas de nota gravados na planta (pedidos de 09/11/2026 22h39 a
22h52). Oráculos à mão: translação (x + dx, y + dy); giro de 90° em volta da origem (x, y) → (−y, x)."""
from __future__ import annotations

import math

import pytest

from estructo import processamento
from estructo.modelo import DesenhoPlanta, Obra, Projeto, validar
from estructo.modelo import arquivo
from estructo.modelo import comandos as cm
from tests.test_vista_planta import _pav
from tools.exemplo_3d import edificio_exemplo


def _modelo():
    ed = edificio_exemplo()
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[ed])
    return projeto, ed, _pav(ed, "Tipo"), cm.Historico(projeto)


def test_criar_mover_girar_e_desfazer_um_texto():
    projeto, ed, tipo, hist = _modelo()
    t = DesenhoPlanta("Texto", "T1", pontos=[(1.0, 2.0)], texto="Ver detalhe 3")
    assert hist.executar(cm.criar(ed, t, tipo.id))
    assert tipo.desenhos == [t]
    hist.executar(cm.mover(ed, [t.id], 0.5, -1.0))
    assert t.pontos == [(1.5, 1.0)]
    hist.executar(cm.girar(ed, [t.id], (0.0, 0.0), math.pi / 2))
    assert t.pontos[0] == pytest.approx((-1.0, 1.5)) and t.angulo == pytest.approx(math.pi / 2)
    hist.desfazer()
    hist.desfazer()
    assert t.pontos == [(1.0, 2.0)] and t.angulo == 0.0
    hist.desfazer()
    assert tipo.desenhos == []


def test_inclinacao_espelhada_e_copiada():
    projeto, ed, tipo, hist = _modelo()
    seta = DesenhoPlanta("Inclinação", "I1", pontos=[(1.0, 1.0), (3.0, 1.0)], texto="Rampa", inclinacao=8.33)
    hist.executar(cm.criar(ed, seta, tipo.id))
    hist.executar(cm.espelhar(ed, [seta.id], (5.0, 0.0), (5.0, 1.0)))          # por x = 5: (x, y) → (10 − x, y)
    copia = tipo.desenhos[-1]
    assert copia.id != seta.id and copia.pontos == [(9.0, 1.0), (7.0, 1.0)] and copia.inclinacao == 8.33
    assert seta.pontos == [(1.0, 1.0), (3.0, 1.0)]


def test_validacao_dos_desenhos():
    projeto, ed, tipo, hist = _modelo()
    tipo.desenhos = [DesenhoPlanta("Nota", pontos=[(0.0, 0.0)], cor_fundo="amarelo", opacidade=1.5),
                     DesenhoPlanta("Inclinação", pontos=[(0.0, 0.0), (0.0, 0.0)]),
                     DesenhoPlanta("Círculo", pontos=[(0.0, 0.0)])]
    msgs = [p.mensagem for p in validar(projeto)]
    assert any("cor do fundo" in m for m in msgs) and any("opacidade" in m for m in msgs)
    assert any("dois pontos diferentes" in m for m in msgs) and any("tipo de desenho desconhecido" in m for m in msgs)
    tipo.desenhos = [DesenhoPlanta("Nível", pontos=[(0.0, 0.0)], estilo="vista")]
    assert not [m for m in (p.mensagem for p in validar(projeto)) if "Nível" in m]


def test_desenho_salvo_e_aberto_e_fora_da_assinatura(tmp_path):
    projeto, ed, tipo, hist = _modelo()
    antes = processamento.assinatura_formas(ed, tipo)
    tipo.desenhos.append(DesenhoPlanta("Nota", "N1", pontos=[(2.0, 3.0)], texto="Conferir\ncom arquitetura",
                                       cor_fundo="#80D8FF", opacidade=0.3, largura=60.0))
    assert processamento.assinatura_formas(ed, tipo) == antes      # desenho não muda o modelo (D-16)
    caminho = arquivo.salvar(projeto, tmp_path / "p.estr")
    lido = arquivo.abrir(caminho)
    nota = _pav(lido.edificios[0], "Tipo").desenhos[0]
    assert nota.pontos == [(2.0, 3.0)] and nota.texto == "Conferir\ncom arquitetura" and nota.cor_fundo == "#80D8FF"
    assert nota.opacidade == 0.3 and nota.largura == 60.0
