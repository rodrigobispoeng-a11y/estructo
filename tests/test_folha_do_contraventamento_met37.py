"""MET.37: no corte da cantoneira estreita, só a distância do canto ao furo, com o número por fora. Oráculo, na mão: furo no meio da aba, 50,8/2 = 25,4 mm
e 63,5/2 = 31,75, que se escreve 31,8; na escala 1:5 as metades têm 5,1 e 6,4 mm de papel e os dois números não cabem lado a lado."""
import pytest

from estructo.aplicacoes import metalica_desenho as md
from estructo.desenho import cotas_metalica as ctm
from tests.test_macros_metalicas_met20d import _completo


@pytest.mark.parametrize("marca, gabarito, aba", [("CC.1", "25,4", "50,8"), ("CV.1", "31,8", "63,5")])
def test_gabarito_no_corte(marca, gabarito, aba):
    p, e, *_ = _completo()
    doc = next(d for d in md.documentos(e, p.criterios)[0] if d.aplicacao.get("marca") == marca)
    textos = [ctm.texto_da_cota(doc, o.anotacao) for o in doc.objetos if o.anotacao is not None]
    assert (textos.count(gabarito), textos.count(aba)) == (1, 2) and "31,7" not in textos
