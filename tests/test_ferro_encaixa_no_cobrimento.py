"""Pedido do Eng. Rodrigo (23/11/2026 19h35, editor da laje): «arrastar o ferro para próximo de uma borda (linha) deve
reconhecer o cobrimento do ferro».

Oráculo à mão (escala 1:50: 1 mm de papel = 0,05 m; alcance de 3 mm = 0,15 m; cobrimento padrão 3,0 cm, viga em
CAA II, NBR 6118:2023 Tabela 7.2):
- barra reta de (0; 0) a (4; 0) e a face da viga, vertical em x = 5 (de y = −1 a 1);
- grip da ponta (índice 1) solto em (4,90; 0,2): a ponta anda no alinhamento (y = 0) e encaixa em 5 − 0,03 = 4,97;
- solto em (5,05; 0), além da face: volta para 4,97;
- solto em (4,50; 0), a 0,47 da posição do cobrimento (> 0,15): fica em 4,50;
- com o cobrimento do documento 2,5 cm: 4,975;
- face horizontal (paralela à barra) não encaixa; a ponta da esquerda encaixa numa face em x = −1: −0,97."""
from __future__ import annotations

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferro_desenho import Ferro


def _doc(*linhas, cobrimento=None):
    doc = dd.DocumentoDesenho(objetos=[dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(0.0, 0.0), (4.0, 0.0)], bitola=8.0,
                                                                         marca=1), id="F")])
    doc.escala = 50
    for k, (p, q) in enumerate(linhas):
        doc.objetos.append(dd.ObjetoDesenho(1, primitiva=Primitiva("Linha", [p, q]), id=f"L{k}"))
    if cobrimento is not None:
        doc.aplicacao = {"tipo": "laje", "cobrimento": cobrimento}
    return doc


def _ponta(doc, indice, ponto):
    cd.aplicar(doc, cd.mover_vertice(doc, "F", indice, ponto, alinhado=True))
    return doc.objetos[0].ferro.pontos


FACE = ((5.0, -1.0), (5.0, 1.0))


@pytest.mark.parametrize("solto, esperado", [((4.90, 0.2), 4.97), ((5.05, 0.0), 4.97), ((4.50, 0.0), 4.50)])
def test_ponta_perto_da_face_para_no_cobrimento(solto, esperado):
    pts = _ponta(_doc(FACE), 1, solto)
    assert pts[1] == pytest.approx((esperado, 0.0))
    assert pts[0] == pytest.approx((0.0, 0.0))


def test_cobrimento_do_documento():
    assert _ponta(_doc(FACE, cobrimento=0.025), 1, (4.9, 0.0))[1] == pytest.approx((4.975, 0.0))


def test_linha_paralela_nao_encaixa_e_a_outra_ponta_encaixa():
    assert _ponta(_doc(((3.0, 0.05), (6.0, 0.05))), 1, (4.9, 0.0))[1] == pytest.approx((4.9, 0.0))
    assert _ponta(_doc(((-1.0, -1.0), (-1.0, 1.0))), 0, (-0.9, 0.0))[0] == pytest.approx((-0.97, 0.0))
