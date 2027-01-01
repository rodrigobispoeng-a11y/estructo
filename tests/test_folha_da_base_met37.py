"""MET.37: no detalhe da base, o número da cota curta da ponta vai por fora, sobre a linha estendida, e a arruela sai com o tamanho e a marca da lista.

Oráculo, na mão: chumbador ø1" (25,4 mm), arruela de 3 × 25,4 = 76,2, de 5 em 5 para cima: 80 mm. Chapa de 480 com furos a 55 mm da borda: na escala 1:20
são 2,75 mm de papel, menos que o número «55»."""
import pytest

from estructo.aplicacoes import metalica_desenho as md
from tests.test_macros_metalicas_met20d import _completo


@pytest.fixture(scope="module")
def obra():
    p, e, *_ = _completo()
    return md.montar(e, p.criterios), md.documentos(e, p.criterios)[0]


def test_arruela_do_tamanho_da_lista(obra):
    o, docs = obra
    for c, *_ in o.bases[0].arruelas:
        assert max(x for x, _y in c) - min(x for x, _y in c) == pytest.approx(80.0)
    assert [c.largura for c, m in o.o.f.chapas.items() if m == "ar1"] == [80.0]
    [doc] = [d for d in docs if d.nome == "Base 01"]
    assert {"ar1", "(TÍP.)"} <= {a.texto for a in _textos(doc)}


def _textos(doc):
    return [o.anotacao for o in doc.objetos if o.anotacao is not None]


def test_numero_curto_por_fora(obra):
    [doc] = [d for d in obra[1] if d.nome == "Base 01"]
    (a, b), (meio,) = ([x.pontos[0] for x in _textos(doc) if x.texto == t] for t in ("55", "370"))
    assert a[1] == pytest.approx(b[1]) == pytest.approx(meio[1])                     # os três na mesma linha, sem outra fila
    # AS.2z5: nos quadrantes a origem do desenho é o canto dele; o meio da chapa é o da cota de 370
    meio_x = 0.5 * sum(x.pontos[0][0] for x in _textos(doc) if x.texto == "185")
    assert min(a[0], b[0]) < meio_x - 0.240 and max(a[0], b[0]) > meio_x + 0.240                      # além das bordas da chapa, a 240 mm do meio
