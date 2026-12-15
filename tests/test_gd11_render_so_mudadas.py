"""GD.11 (meta do Eng. Rodrigo, 14/12/2026: no «Gerar detalhamento», render só das perspectivas que mudaram, 0 se nada
mudou). Medido na OBRA-3: 1ª geração 4 renders (117 s); 2ª na mesma sessão 0; gravada e reaberta 0
(`test_gerar_detalhamento_render_gd4`, `test_em4_perspectivas_gravadas`). Aqui, a mudança num pavimento só.

Oráculo por contagem: a folha da referência G.10 com o pavimento isolado tem 5 figuras, as 4 quinas (o edifício
inteiro) e o Térreo isolado (`test_perspectivas_folha`). A viga V1 mora no pavimento Tipo: mudar a altura dela muda as
4 quinas e não o Térreo → 4 renders; voltar a altura de antes → 0 (as imagens do modelo anterior continuam guardadas).
"""
from estructo.desenho import etapas_detalhamento as ed_
from estructo.desenho import perspectivas_folha as pf
from tests.test_gerar_detalhamento_render_gd4 import _criterios
from tests.test_perspectivas_folha import _gerar, _projeto, renderizador_falso  # noqa: F401


def test_so_as_figuras_do_pavimento_mudado(renderizador_falso, monkeypatch):  # noqa: F811
    monkeypatch.setattr(pf, "_IMAGENS", {})
    monkeypatch.setattr(pf, "_GUARDADAS", {})
    monkeypatch.setattr(pf, "_LIDAS", {})
    projeto, ed = _projeto()
    c = _criterios()
    _gerar(projeto, ed, c)
    assert ed_.renderizar_perspectivas(ed, c) == 5 and len(renderizador_falso) == 5
    assert ed_.renderizar_perspectivas(ed, c) == 5 and len(renderizador_falso) == 5     # nada mudou: 0 render
    v1 = next(v for p in ed.pavimentos for v in p.vigas if v.nome == "V1")
    v1.h = 0.60
    assert ed_.renderizar_perspectivas(ed, c) == 5 and len(renderizador_falso) == 9     # só as 4 quinas
    v1.h = 0.50
    assert ed_.renderizar_perspectivas(ed, c) == 5 and len(renderizador_falso) == 9     # o modelo de antes: guardadas
