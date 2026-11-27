"""P.6c5c: ferro do muro editado à mão perde o C declarado pela aplicação; Ø5 fora do muro.

Oráculo: o C declarado (P.6c4) só vale para o eixo desenhado pela aplicação. Mover, girar ou espelhar a barra mantêm o
comprimento do eixo e o C; mudar um vértice muda o comprimento e o C passa a ser o da convenção do desenho
(`ferro_desenho.comprimento_cm` sem o declarado). O Ø5 é fio CA-60 (NBR 7480) e o ferro do muro é CA-50
(`desenho.ferros.BITOLAS["50A"]` começa em 6,3).
"""
import copy

import pytest

from estructo.aplicacoes import do_modelo as dmo
from estructo.aplicacoes import muro_desenho as md
from estructo.desenho import comandos_documento as cd
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import relacao_ferros as rf
from estructo.desenho.ferros import BITOLAS
from estructo.fundacoes.muros import central as mc
from estructo.modelo import muros as mu
from tests.test_muro_p6c8a import _caso


def _doc():
    ed, m = _caso(drenagem_eficaz=True)
    return md.novo(dmo.dados_do_muro(m, mc.calcular_muro(None, ed, m)))


def _ferro_declarado(doc):
    return next(o for o in doc.objetos if o.ferro is not None and o.ferro.comprimento_cm is not None
                and len(o.ferro.pontos) >= 2 and not o.ferro.ganchos_no_eixo)


def test_mover_e_girar_mantem_o_declarado():
    doc = _doc()
    o = _ferro_declarado(doc)
    c = o.ferro.comprimento_cm
    cd.aplicar(doc, cd.mover(doc, [o.id], 1.0, 0.5))
    cd.aplicar(doc, cd.rodar(doc, [o.id], (0.0, 0.0), 0.3))
    assert next(x for x in doc.objetos if x.id == o.id).ferro.comprimento_cm == c


def test_vertice_movido_zera_o_declarado_e_some_o_aviso():
    doc = _doc()
    o = _ferro_declarado(doc)
    k = len(o.ferro.pontos) - 1          # o último vértice (depois dele vem o grip do meio, 26/11/2026)
    px, py = fdz.pontos_do_grip(o.ferro)[k]
    cd.aplicar(doc, cd.mover_vertice(doc, o.id, k, (px, py + 0.30)))     # 30 cm a mais (ou a menos) no eixo
    f = next(x for x in doc.objetos if x.id == o.id).ferro
    assert f.comprimento_cm is None
    assert fdz.comprimento_cm(f) == fdz.comprimento_cm(copy.replace(f, comprimento_cm=None))
    assert not [a for a in rf.conferir(doc) if a.codigo == "COMPRIMENTO-DECLARADO"]


def test_editar_ferro_quantidade_mantem_e_pontos_zeram():
    doc = _doc()
    o = _ferro_declarado(doc)
    c = o.ferro.comprimento_cm
    cd.aplicar(doc, cd.editar_ferro(doc, o.id, quantidade=o.ferro.quantidade + 1))
    assert next(x for x in doc.objetos if x.id == o.id).ferro.comprimento_cm == c
    pts = [(x * 1.1, y * 1.1) for x, y in o.ferro.pontos]
    cd.aplicar(doc, cd.editar_ferro(doc, o.id, pontos=pts))
    assert next(x for x in doc.objetos if x.id == o.id).ferro.comprimento_cm is None
    cd.aplicar(doc, cd.editar_ferro(doc, o.id, comprimento_cm=c))         # passado de propósito: fica
    assert next(x for x in doc.objetos if x.id == o.id).ferro.comprimento_cm == c


def test_o5_fora_do_muro():
    assert 5.0 not in BITOLAS["50A"] and min(BITOLAS["50A"]) == 6.3
    assert 5.0 not in mu.BITOLAS_MURO and set(mu.BITOLAS_MURO) <= set(BITOLAS["50A"])
    arr = mu.ArranjoMuro(distribuicao=mu.BarrasMuro(5.0, 0.20))
    (p,) = mu.validar_arranjo(arr, nome="M1")
    assert p.caminho.endswith("distribuicao") and "Ø5" in p.mensagem and "Ø6,3" in p.mensagem


@pytest.mark.parametrize("phi", [6.3, 8.0, 10.0, 12.5, 16.0, 20.0, 22.0, 25.0])
def test_bitolas_do_muro_desenham(phi):
    """Toda bitola aceita no arranjo do muro tem ferro CA-50 no desenho."""
    assert phi in BITOLAS["50A"] and phi in mu.BITOLAS_MURO


def test_empilhar_rotulos_desafoga_a_base():
    """[C] Quatro rótulos com âncoras em 3,0; 0,25; 0,20 e 0,05 m, afastamento 0,10 e piso 0: de cima para baixo
    3,0; 0,25; 0,15 e 0,05 → o último fica em 0,05 (acima do piso) e nada sobe. Com âncoras em 0,10; 0,05 e 0,02 o
    empilhamento descendo daria 0,10; 0,00; −0,10, abaixo do piso: a coluna sobe para 0,20; 0,10 e 0,00."""
    def ys(ancoras):
        return [round(i["ylab"], 9) for i in md.empilhar_rotulos([{"y": y} for y in ancoras], 0.10, 0.0)]
    assert ys([0.20, 3.0, 0.05, 0.25]) == [3.0, 0.25, 0.15, 0.05]
    assert ys([0.02, 0.10, 0.05]) == [0.20, 0.10, 0.0]


def test_croquis_do_t1_fora_da_secao_da_armacao():
    """Regra do Eng. Rodrigo de 16/11/2026 (substitui os rótulos em leque): nenhum ferro tem linha de chamada; o croqui
    de cada ferro de perfil fica fora do gabarito da seção da armação (à esquerda do fuste ou embaixo da base) e os
    croquis não se cruzam entre si."""
    doc = _doc()
    secoes = [o.primitiva.pontos for o in doc.objetos if o.nivel == md.N_SECAO and o.primitiva is not None
              and o.primitiva.tipo == "Polilinha"]
    n = len(secoes) // 2
    xs = [x for c in secoes[n:] for x, _y in c]
    ys = [y for c in secoes[n:] for _x, y in c]
    gabarito = (min(xs), min(ys), max(xs), max(ys))
    caixas = [(min(x for x, _ in o.ferro.pontos), min(y for _, y in o.ferro.pontos), max(x for x, _ in o.ferro.pontos),
               max(y for _, y in o.ferro.pontos)) for o in doc.objetos if o.ferro is not None and not o.ferro.so_relacao]
    assert len(caixas) >= 5
    for c in caixas:
        assert c[2] < gabarito[0] or c[3] < gabarito[1]
    for i, a in enumerate(caixas):
        for b in caixas[i + 1:]:
            assert a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1]
