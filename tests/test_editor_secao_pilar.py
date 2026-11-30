"""Ferro em corte, barras em círculo e estribo circular no editor de armaduras do pilar (pedidos do Eng. Rodrigo,
22/11/2026). Oráculos à mão em cada teste."""
from __future__ import annotations

import math

import pytest

from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferramentas_documento as fd
from estructo.pilares import armacao as ar
from estructo.pilares import editor_secao as es


def test_pontos_polares_regulares():
    """Centro (0, 0), primeira barra em (1, 0), 4 barras: a cada 90°, (1, 0), (0, 1), (−1, 0), (0, −1)."""
    pts = es.pontos_polares((0.0, 0.0), (1.0, 0.0), 4)
    assert pts == [pytest.approx(p, abs=1e-12) for p in [(1, 0), (0, 1), (-1, 0), (0, -1)]]
    with pytest.raises(ValueError):
        es.pontos_polares((0, 0), (0, 0), 3)


def _doc():
    la = ar.LanceArmacao("TERREO", 0.0, 3.0, 0.40, 0.30, 10, 12.5, 6.3, 0.15, arranjo=(4, 3))
    arm = ar.armar_pilar([la], fck=30.0, cobrimento=0.025, prolongamento_topo=0.0, embutimento_arranque=0.60,
                         aco_estribo="CA-50")
    return pdt.documentos("P9", [la], arm, nivel_base="FUND", cobrimento=0.025, modelo=pdt.MODELO_LANCE,
                          aco_estribo="CA-50")[0]


def _centro_da_secao(doc):
    pts = [dd.geometria(o).pontos[0] for o in doc.objetos if o.id in doc.aplicacao["barras_secao"]]
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))


def _n1(doc):
    return [o for o in doc.objetos if o.ferro is not None and o.ferro.tipo not in ("estribo", "grampo")
            and o.ferro.uso != "estribo"]


def test_ferro_em_corte_gera_o_croqui_vencendo_o_lance():
    """Um clique no meio da seção: o símbolo ali e a cópia do N1 (mesmas cotas, 0 a 3,6 m com o arranque) afastada
    0,7 cm de papel (× E/100 = 0,35 m em 1:50... aqui E = 35: 0,245 m) à direita, com 1 barra e a chamada."""
    doc = _doc()
    antes = _n1(doc)
    ref = max(antes, key=lambda o: max(p[0] for p in o.ferro.pontos))
    c = _centro_da_secao(doc)
    f = fd.nova("Ferro em corte")
    dif = f.clicar(doc, [], c)
    novos = [e.objeto for e in dif.criados]
    simb = [o for o in novos if o.primitiva is not None]
    assert len(simb) == 1 and simb[0].primitiva.pontos[0] == pytest.approx(c) and simb[0].nivel == pdt.N_BARRA_CORTE
    fe = next(o.ferro for o in novos if o.ferro is not None)
    passo = pdt.PASSO_BARRAS * doc.escala / 100.0
    assert [p[1] for p in fe.pontos] == pytest.approx([p[1] for p in ref.ferro.pontos])
    assert [p[0] for p in fe.pontos] == pytest.approx([p[0] + passo for p in ref.ferro.pontos])
    assert fe.quantidade == 1 and fe.bitola == 12.5
    assert any(o.anotacao is not None and o.anotacao.texto.startswith("1 N") for o in novos)
    with pytest.raises(cd.ComandoRecusado):
        fd.nova("Ferro em corte").clicar(dd.DocumentoDesenho(objetos=[]), [], (0, 0))


def test_barras_em_circulo_uma_chamada_com_n_barras():
    doc = _doc()
    c = _centro_da_secao(doc)
    f = fd.nova("Barras em círculo", ao_concluir=lambda: 6)
    f.clicar(doc, [], c)
    dif = f.clicar(doc, [], (c[0] + 0.05, c[1]))
    novos = [e.objeto for e in dif.criados]
    simb = [o.primitiva.pontos[0] for o in novos if o.primitiva is not None]
    assert len(simb) == 6
    assert all(math.dist(p, c) == pytest.approx(0.05) for p in simb)        # todas no círculo, a cada 60°
    assert math.dist(simb[0], simb[1]) == pytest.approx(0.05)               # corda de 60° = raio
    assert next(o.ferro for o in novos if o.ferro is not None).quantidade == 6


def test_estribo_circular_pela_face_externa():
    """Documento 1:35 com seção 1:25 (ampliação 35/25 = 1,4): raio clicado 0,21 → D = 2 · 0,21 / 1,4 = 0,30 m real; o
    comprimento é o da armação para D = 0,30 e φ6,3."""
    doc = _doc()
    k = doc.escala / doc.aplicacao["escala_secao"]
    assert k == pytest.approx(35 / 25)
    f = fd.nova("Estribo circular", nivel=pdt.N_FERRO, bitola=6.3, aco="50A")
    f.clicar(doc, [], (0.0, 0.0))
    dif = f.clicar(doc, [], (0.15 * k, 0.0))
    fe = dif.criados[0].objeto.ferro
    assert fe.uso == "estribo" and fe.comprimento_cm == ar._comprimento_estribo_circular_cm(0.30, 6.3, "50A")
    raios = [math.hypot(*p) for p in fe.pontos]
    assert max(raios) == pytest.approx(0.15 * k - 0.0063 / 2 * k, rel=1e-6)   # eixo no raio externo − φ/2


def test_ferramentas_de_secao_gravadas_e_refeitas_no_detalhamento():
    """Pedido de 22/11/2026 («sim, faça isso»): o ferro em corte, as barras em círculo e o estribo circular ficam no
    pilar e voltam ao desenho refeito. Oráculo: refeito num documento novo do mesmo lance, cada símbolo cai no mesmo
    ponto (mesmo detalhamento, mesma transformação) e o estribo tem o mesmo raio."""
    doc = _doc()
    c = _centro_da_secao(doc)
    regs = []
    reg = lambda lance, op, ids: regs.append((lance, op, ids))          # noqa: E731
    f = fd.nova("Ferro em corte", ao_registrar=reg)
    cd.aplicar(doc, f.clicar(doc, [], c))
    b = fd.nova("Barras em círculo", ao_concluir=lambda: 4, ao_registrar=reg)
    b.clicar(doc, [], c)
    cd.aplicar(doc, b.clicar(doc, [], (c[0] + 0.04, c[1])))
    e = fd.nova("Estribo circular", nivel=pdt.N_FERRO, ao_registrar=reg, bitola=6.3, aco="50A")
    e.clicar(doc, [], c)
    cd.aplicar(doc, e.clicar(doc, [], (c[0] + 0.08, c[1])))
    assert [op["tipo"] for _l, op, _i in regs] == ["barras", "barras", "estribo_circular"]
    assert all(ids for _l, _o, ids in regs)
    ops = {}
    for lance, op, _ids in regs:
        ops.setdefault(lance, []).append(op)
    def simbolos(d):
        return {tuple(round(v, 9) for v in dd.geometria(o).pontos[0]) for o in d.objetos
                if o.nivel == pdt.N_BARRA_CORTE and o.primitiva is not None and o.primitiva.tipo == "Círculo"}
    base = simbolos(_doc())
    antes = simbolos(doc) - base
    novo = _doc()
    assert es.reaplicar(novo, ops) == []
    depois = simbolos(novo) - base
    assert len(antes) == 5 and [v for q in sorted(depois) for v in q] == pytest.approx([v for q in sorted(antes) for v in q])
    est = [o.ferro for o in novo.objetos if o.ferro is not None and o.ferro.esquematico and o.ferro.uso == "estribo"
           and o.ferro.comprimento_cm == next(x.ferro for x in doc.objetos if x.ferro is not None
                                               and x.ferro.uso == "estribo" and x.id == regs[2][2][0]).comprimento_cm]
    assert est


def test_pilar_guarda_as_ferramentas_e_o_detalhamento_refaz():
    from estructo.modelo.elementos import Pilar
    assert Pilar.__dataclass_fields__["secao_editor"].default_factory() == {}
