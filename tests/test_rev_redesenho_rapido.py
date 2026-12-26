"""REV (26/12/2026): a cor dos traços do contorno e o alinhamento da folha sem reler o desenho inteiro a cada traço ou a cada
movimento do mouse. O resultado é o mesmo da conta sem atalho."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPointF

from estructo.desenho import comandos_documento as cd
from estructo.desenho import cores_tela as ct
from estructo.desenho import folha as fl
from tests.test_colisao_textos_detalhes import modelo  # noqa: F401  (vigas do edifício-modelo)
from tests.test_folha_p7a import _doc
from tests.test_folha_p7c import aba  # noqa: F401


def _verde_pela_vizinhanca(vista, o) -> bool:
    """A conta sem atalho: cada traço contra todas as pontas de faixa e todas as linhas de cota do desenho."""
    doc, nome = vista.doc, vista._nome_do_nivel
    pontas = [q for x in doc.objetos if x.ferro is not None and x.ferro.faixa for q in x.ferro.faixa[:2]]
    cotas = [x.primitiva.pontos for x in doc.objetos if x.primitiva is not None and x.nivel != o.nivel
             and len(x.primitiva.pontos) >= 2 and "cota" in nome(x.nivel).lower()]
    tol = cd.LEADER_TOLERANCIA_MM * doc.escala / 1000
    return ct.traco_de_faixa(o.primitiva.pontos, pontas, tol) or ct.traco_de_cota(o.primitiva.pontos, cotas, tol)


def test_cor_dos_tracos_do_contorno_igual_a_conta_inteira(modelo, qapp):  # noqa: F811
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    verdes = brancos = 0
    for doc in modelo["vigas"][:4]:
        vista = VistaDocumento(doc)
        for o in doc.objetos:
            if o.primitiva is None or not o.primitiva.pontos or "contorno" not in vista._nome_do_nivel(o.nivel).lower():
                continue
            esperado = _verde_pela_vizinhanca(vista, o)
            with vista._cores_do_redesenho():
                assert vista._aci_na_tela(o) == vista._aci_na_tela(o)
                verde = vista._aci_na_tela(o) == ct.VERDE
            if esperado:
                assert verde
                verdes += 1
            elif cd.pontas_da_faixa_vazia(o) is None and not vista._seta_de_corte(o):
                assert not verde
                brancos += 1
        assert vista._refs_de_cor is None                       # a edição seguinte relê o documento
        vista.deleteLater()
    assert verdes > 20 and brancos > 20


def test_referencias_de_cor_juntadas_uma_vez_por_redesenho(modelo, qapp, monkeypatch):  # noqa: F811
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    vista = VistaDocumento(modelo["vigas"][0])
    vezes, original = [], vista._referencias_de_cor
    monkeypatch.setattr(vista, "_referencias_de_cor", lambda: vezes.append(1) or original())
    vista.redesenhar()
    assert len(vezes) == 1
    vista.deleteLater()


def test_arrasto_na_folha_mede_as_vistas_uma_vez_e_ignora_as_que_andam_juntas(aba, monkeypatch):  # noqa: F811
    """S1 e S2 (40 × 20 mm, em (35; 554) e (95; 554)) escolhidas e arrastadas: antes, S1 alinhava com a posição antiga da
    S2, que anda com ela, e o conjunto dava um salto. Sozinha, S1 alinha com a S2."""
    vista = aba.vista
    assert aba.inserir_documento()
    s2 = _doc("S2")
    aba.hist.executar(fl.documento_no_projeto(aba.ed, s2))
    aba.hist.executar(fl.inserir_vista(aba.ed, vista.folha_id, s2.id))
    vista.redesenhar()
    a, b = vista.vistas()
    assert a.posicao == pytest.approx((35.0, 554.0)) and b.posicao == pytest.approx((95.0, 554.0))
    vezes, original = [], fl.caixa_no_papel
    vista.selecionar_vistas([a.id, b.id])
    vista.pressionar(QPointF(45.0, 574.0), QPointF(100, 100))
    monkeypatch.setattr(fl, "caixa_no_papel", lambda *x: vezes.append(1) or original(*x))
    tol = 1.0 / vista.escala()                                    # 1 px: dentro da tolerância do alinhamento
    for k in range(5):
        vista.arrastar_vista(QPointF(45.0 + 60.0 + tol, 574.0 - 100.0 - k), QPointF(400, 400 + k))
    assert len(vezes) == 2 and vista._deslocamento[0] == pytest.approx(60.0 + tol)
    vista.redesenhar()
    vista._pressao = None
    vista.selecionar_vista(a.id)
    vista.pressionar(QPointF(45.0, 574.0), QPointF(100, 100))
    vista.arrastar_vista(QPointF(45.0 + 60.0 + tol, 574.0 - 100.0), QPointF(400, 400))
    assert vista._deslocamento[0] == pytest.approx(60.0)
