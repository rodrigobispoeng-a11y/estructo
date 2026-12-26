"""MET.37: a planta da cobertura cota a distância entre as terças, como a planta de vigas do projeto de exemplo.

Oráculo, na mão: tesouras de 12 m com terças de 1,5 em 1,5 m: 12000 / 1500 = 8 vãos entre 9 terças."""
from collections import Counter

from estructo.aplicacoes import metalica_desenho as md
from tests.test_macros_metalicas_met20d import _completo


def test_cobertura_cota_entre_as_tercas():
    p, e, *_ = _completo()
    docs = md.documentos(e, p.criterios)[0]
    [doc] = [d for d in docs if d.nome == "Planta da cobertura"]
    textos = [o.anotacao for o in doc.objetos if o.anotacao is not None]
    entre = [a for a in textos if a.texto == "1500"]
    assert len(entre) == 8
    [y] = {round(a.pontos[0][1], 3) for a in entre}                                  # uma fila só, em cima
    assert y > max(a.pontos[0][1] for a in textos if a.texto.startswith("TR1"))
    assert Counter(a.texto for a in textos)["12000"] == 2                            # entre os eixos segue em cima e embaixo
