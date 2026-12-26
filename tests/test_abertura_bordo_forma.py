"""Pedido de 10/11/2026 00h14: abertura e fechamento de bordo também por forma retangular (dois cantos opostos) ou
circular (centro e um ponto do círculo). Oráculos à mão: os cantos do retângulo e o raio do círculo."""
import math

import pytest

from estructo.geometria import poligonos as pg
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)


def _centro_da_laje(tipo, nome):
    laje = next(lj for lj in tipo.lajes if lj.nome == nome)
    return pg.centroide(laje.contorno)


def test_abertura_retangular_e_circular(janela_planta):  # noqa: F811
    janela, planta, ed, tipo = janela_planta
    cx, cy = _centro_da_laje(tipo, "L2")
    assert janela.iniciar_abertura() and planta.acao_forma.isVisible()
    assert planta.forma_lancamento() == "Retangular"        # padrão da abertura
    n = len(tipo.aberturas)
    planta.ponto_escolhido((cx - 0.4, cy - 0.2))
    planta.ponto_escolhido((cx + 0.4, cy + 0.3))
    assert len(tipo.aberturas) == n + 1
    cantos = {(round(x, 9), round(y, 9)) for x, y in tipo.aberturas[-1].contorno}
    assert cantos == {(round(cx - 0.4, 9), round(cy - 0.2, 9)), (round(cx + 0.4, 9), round(cy - 0.2, 9)),
                      (round(cx + 0.4, 9), round(cy + 0.3, 9)), (round(cx - 0.4, 9), round(cy + 0.3, 9))}
    assert planta.comando is None                            # concluída: volta ao Selecionar (pedido de 11/11/2026)
    assert janela.iniciar_abertura()
    planta.definir_forma("Circular")                          # centro e um ponto a 0,3 m: raio 0,3
    planta.ponto_escolhido((cx + 1.0, cy))
    planta.ponto_escolhido((cx + 1.3, cy))
    assert len(tipo.aberturas) == n + 2
    circ = tipo.aberturas[-1].contorno
    assert len(circ) >= 32
    assert all(math.dist(p, (cx + 1.0, cy)) == pytest.approx(0.3, abs=1e-9) for p in circ)
    janela.pilha_desfazer.undo()
    assert len(tipo.aberturas) == n + 1


def test_bordo_retangular_fecha_o_contorno(janela_planta):  # noqa: F811
    janela, planta, ed, tipo = janela_planta
    assert janela.iniciar_bordo() and planta.forma_lancamento() == "Poligonal"   # padrão do bordo
    planta.definir_forma("Retangular")
    n = len(tipo.bordos)
    planta.ponto_escolhido((20.0, 0.0))
    planta.ponto_escolhido((22.0, 3.0))
    assert len(tipo.bordos) == n + 1 and planta.comando is None
    pts = tipo.bordos[-1].pontos
    assert pts[0] == pts[-1] and len(pts) == 5                # poligonal fechada: os 4 lados
    assert {tuple(p) for p in pts} == {(20.0, 0.0), (22.0, 0.0), (22.0, 3.0), (20.0, 3.0)}
    planta.ativar_selecionar()
    assert not planta.acao_forma.isVisible()
    # o bordo fechado (primeiro ponto repetido no fim) passa na consistência e delimita um vazio de 2 m × 3 m
    from estructo.auditoria import consistencia
    erros, _avisos = consistencia(janela.projeto)
    assert not [p for p in erros if "bordo" in p.caminho.lower() or tipo.bordos[-1].nome in p.mensagem]
    janela.iniciar_comando("modelagem.laje")
    vazio = next(v for v in planta.vazios if pg.ponto_no_poligono((21.0, 1.5), v) == pg.DENTRO)
    assert abs(pg.area(vazio)) == pytest.approx(6.0)
