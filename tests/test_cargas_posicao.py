"""Bloqueio da carga pontual fora da estrutura (22/11/2026, pedido do Eng. Rodrigo; D-466).

Caso base do K.4a: laje L1 (0..4 × 0..2,5) com vigas 20 × 50 nos eixos; furo de 0,5 × 0,5 em (1,0..1,5; 1,0..1,5);
abertura em (2,5..3,0; 1,0..1,5); sapata 1,2 × 1,2 centrada em (6,0; 1,25) na Fundação (fora da laje). Pontos:
(1,25; 1,25) no furo → recusa; (2,75; 1,25) na abertura → recusa; (6,0; 1,25) na sapata → recusa; (8,0; 8,0) fora de
tudo → recusa; (2,0; 0,05) na V1 e (3,5; 2,0) na laje → aceita. A cobertura não tem bloqueio (D-464).
"""
import pytest

from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el

from test_cargas_k4a import _caso


def _quadrado(x0, y0, lado):
    return [(x0, y0), (x0 + lado, y0), (x0 + lado, y0 + lado), (x0, y0 + lado)]


def _montar():
    proj, ed, tipo, laje = _caso()
    laje.furos = [_quadrado(1.0, 1.0, 0.5)]
    tipo.aberturas.append(el.Abertura("A1", laje_id=laje.id, contorno=_quadrado(2.5, 1.0, 0.5)))
    fund = ed.pavimentos[0]
    fund.sapatas.append(el.Sapata("S1", origem=(6.0, 1.25), contorno=_quadrado(-0.6, -0.6, 1.2)))
    return proj, ed, tipo, fund


@pytest.mark.parametrize("ponto,trecho", [((1.25, 1.25), "furo"), ((2.75, 1.25), "abertura"),
                                          ((8.0, 8.0), "fora da projeção")])
def test_recusa_no_tipo(ponto, trecho):
    _proj, ed, tipo, _fund = _montar()
    with pytest.raises(cmd.ComandoRecusado, match=trecho):
        cmd.criar(ed, el.CargaPontual("C1", pontos=[ponto], permanente=[0, 0, 5, 0, 0]), tipo.id)


def test_recusa_sobre_sapata():
    _proj, ed, _tipo, fund = _montar()
    with pytest.raises(cmd.ComandoRecusado, match="fundação S1"):
        cmd.criar(ed, el.CargaPontual("C1", pontos=[(6.0, 1.25)], permanente=[0, 0, 5, 0, 0]), fund.id)


def test_aceita_na_viga_e_na_laje_e_recusa_mover_para_o_furo():
    _proj, ed, tipo, _fund = _montar()
    for p in ((2.0, 0.05), (3.5, 2.0)):
        cmd.aplicar(ed, cmd.criar(ed, el.CargaPontual("C", pontos=[p], permanente=[0, 0, 5, 0, 0]), tipo.id))
    assert len(tipo.cargas_pontuais) == 2
    with pytest.raises(cmd.ComandoRecusado):
        cmd.alterar(ed, tipo.cargas_pontuais[1].id, pontos=[(1.25, 1.25)])


def test_cobertura_pode_passar_da_estrutura():
    _proj, ed, tipo, _fund = _montar()
    c = el.CargaCobertura(pontos=el.retangulo_cobertura((-1.0, -1.0), (5.0, 3.5)), permanente=0.7)
    cmd.aplicar(ed, cmd.criar(ed, c, tipo.id))
    assert tipo.cargas_cobertura == [c]
