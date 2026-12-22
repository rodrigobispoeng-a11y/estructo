"""PG.55 (13/12/2026): a etapa Protensão não usa a grelha do global com casos de outro snapshot (a elevação dos cabos
recusava o caso e os cabos saíam sem força nem alongamento); resolve a grelha de novo, como sem global."""
from types import SimpleNamespace as NS

from estructo.protensao import gerar_cabos as gc


def _grelha(*hashes):
    return NS(snapshot=NS(hash="a"), resultados={f"c{i}": NS(hash_snapshot=h) for i, h in enumerate(hashes)})


def test_grelha_coerente():
    assert gc.grelha_coerente(_grelha("a", "a"))
    assert not gc.grelha_coerente(_grelha("a", "b"))
    assert not gc.grelha_coerente(None)


def test_do_edificio_descarta_a_grelha_com_outro_snapshot():
    grelhas = {"p1": _grelha("a"), "p2": _grelha("a", "b")}
    ed = NS(pavimentos=[], id="e")
    gc.do_edificio(None, ed, grelhas=grelhas)
    assert list(grelhas) == ["p1"]
