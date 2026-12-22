"""PG.33 (11/12/2026): cópia dos campos do ferro nas opções de texto da planta de lajes sem `copy.deepcopy`."""
import copy

from estructo.aplicacoes import laje_desenho as ld


def test_copia_estado_igual_ao_deepcopy_e_independente():
    # oráculo: o próprio `copy.deepcopy` (a cópia tem de ser igual e não compartilhar listas com o original)
    v = [[0.0, 1.5], (2.0, [3.0, 4.0]), None, "C/20", True, 7]
    c = ld._copia_estado(v)
    assert c == copy.deepcopy(v)
    assert c is not v and c[0] is not v[0] and c[1][1] is not v[1][1]
    c[0][0] = 9.0
    c[1][1].append(5.0)
    assert v[0][0] == 0.0 and v[1][1] == [3.0, 4.0]


def test_copia_estado_outros_tipos_pelo_deepcopy():
    class Ponto:
        def __init__(self):
            self.xy = [1.0, 2.0]
    p = Ponto()
    c = ld._copia_estado([p])
    assert c[0] is not p and c[0].xy == [1.0, 2.0] and c[0].xy is not p.xy
    assert ld._copia_estado(None) is None and ld._copia_estado(0.25) == 0.25
