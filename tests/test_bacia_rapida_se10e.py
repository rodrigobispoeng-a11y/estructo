"""SE.10e (25/12/2026): a bacia de recalques mais rápida, com o mesmo resultado. Oráculos: as contas de referência em Python (`_forma`, `mindlin`,
`_canto_vetor`), bit a bit. A tela está em `test_bacia_rapida_tela_se10e.py`."""
import os

import numpy as np
import pytest

from estructo.fundacoes.interacao import bacia as ba
from estructo.fundacoes.interacao import bases
from estructo.fundacoes.sapatas.sapatacalc import settlement as st
from estructo.geometria import nucleo
from tests.test_bacia_edificio_se10 import com_sapatas

CARGAS = [300.0, 600.0, 200.0]
TEM = hasattr(nucleo.modulo(), "steinbrenner_formas")
if not TEM and os.environ.get("ESTRUCTO_EXIGIR_NUCLEO") == "1":
    raise AssertionError("núcleo compilado sem steinbrenner_formas")
com_nucleo = pytest.mark.skipif(not TEM, reason="núcleo compilado sem as somas da bacia")


def _iguais(a, b) -> bool:
    return np.array_equal(np.asarray(a, dtype=float).view(np.uint64), np.asarray(b, dtype=float).view(np.uint64))


def _camadas(rng, n=8):
    z = np.concatenate([[0.0], np.cumsum(rng.uniform(0.5, 2.0, n))])
    return tuple(st.CamadaSolo(float(a), float(b), float(rng.uniform(5.0, 60.0)), float(rng.choice([0.3, 0.35, 0.5]))) for a, b in zip(z, z[1:]))


def test_retangulo_igual_ao_canto_de_sempre():
    """A divisa entre camadas feita uma vez: bit a bit a soma dos quatro cantos feita camada a camada."""
    rng = np.random.default_rng(1)
    pontos = np.vstack([rng.uniform(-30.0, 30.0, (700, 2)), [(0.0, 0.0), (1.0, 0.75), (1.0, 0.0), (5.0, 0.75)]])
    camadas, x1, x2, y1, y2 = _camadas(rng), -1.0, 1.0, -0.75, 0.75
    esperado = np.zeros(len(pontos))
    for c in camadas:
        z0, z1 = max(c.topo, 1.3) - 1.3, min(c.base, 7.0) - 1.3
        if z1 <= z0 + 1e-9:
            continue
        soma = np.zeros(len(pontos))
        for xx, sx in ((x2, 1.0), (x1, -1.0)):
            for yy, sy in ((y2, 1.0), (y1, -1.0)):
                u, v = xx - pontos[:, 0], yy - pontos[:, 1]
                soma += sx * sy * (st._canto_vetor(u, v, z1, c.nu) - st._canto_vetor(u, v, z0, c.nu))
        esperado += 1.0 * soma / (c.es * 1000.0)
    assert esperado.max() > 0.0
    assert _iguais(st.recalque_retangulo(pontos, x1, x2, y1, y2, 1.0, camadas, 1.3, 7.0), esperado)


@com_nucleo
@pytest.mark.parametrize("cota", (None, -1.5, -4.0, -30.0))
def test_formas_no_nucleo(cota):
    """Bases giradas ou não, uma e duas sondagens, na rocha, e pontos no centro, no canto e na borda das bases."""
    rng = np.random.default_rng(2)

    def meio(peso):
        prof, camadas = float(rng.uniform(0.5, 3.0)), _camadas(rng)
        return bases._Meio(peso, camadas, prof, min(prof + 6.0, camadas[-1].base), float(rng.uniform(1e-5, 1e-3)))
    lista = [bases.Base(f"B{i}", *rng.uniform(0.0, 40.0, 2), float(-rng.uniform(1.0, 3.0)), *rng.uniform(1.0, 3.0, 2), float(rng.choice([0.0, 30.0, 90.0])))
             for i in range(20)]
    rocha = (bases._Meio(1.0, (), 1.0, 1.0, 0.0),)
    solos = [bases.SoloDaBase(float(rng.uniform(1e4, 1e5)), 1.0, "", (), (), rocha if i % 7 == 0 else (meio(0.4), meio(0.6)) if i % 2 else (meio(1.0),))
             for i in range(20)]
    pontos = np.vstack([rng.uniform(-20.0, 60.0, (1500, 2)), lista[1].malha(), [(b.x, b.y) for b in lista],
                        [(b.x + b.bx / 2.0, b.y + b.by / 2.0) for b in lista], [(b.x + b.bx / 2.0, b.y) for b in lista]])
    assert nucleo.lacos_log_arctan() is not None
    esperado = np.array([bases._forma(b, s, pontos, cota) for b, s in zip(lista, solos)])
    assert (esperado.max() > 0.0) == (cota != -30.0)
    assert _iguais(bases._formas(lista, solos, pontos, cota), esperado)
    assert _iguais(bases._formas(lista, solos, pontos[:1], cota), esperado[:, :1])


@com_nucleo
def test_mindlin_no_nucleo(monkeypatch):
    """O recalque pelo atrito e pela ponta, na própria estaca (0) e ao longe, na ponta e acima dela."""
    _ed, _p, m = com_sapatas(CARGAS, bloco=True)
    fonte = m.lugares[m.elementos[0].id].fonte
    distancias = [0.0, 0.2, 0.75, 3.0, 40.0, 300.0]
    contas = {}
    for nome in ("núcleo", "python"):
        if nome == "python":
            monkeypatch.setattr(nucleo, "modulo", lambda: None)
        fonte._memoria.clear()
        contas[nome] = [fonte.recalques(distancias, c) for c in (None, fonte.cota_boca - 1.0)]
    assert min(contas["python"][0][0][:2]) > 0.0
    assert _iguais(contas["núcleo"], contas["python"])


def test_folga_nao_refaz_o_mapa_depois_dos_avisos(monkeypatch):
    """Quem perguntou o recalque das bases antes (avisos, sapata em malha) deixava a envoltória de fora do mapa preparado."""
    _ed, _p, m = com_sapatas(CARGAS, bloco=False)
    m._guardados.clear()
    antes = ba.recalques_das_bases(m)
    ba.preparar(m)
    monkeypatch.setattr(ba, "_no_terreno", lambda *_a: pytest.fail("refez o mapa"))
    for margem in (0.0, 3.0, 14.0):
        assert ba.calcular(m, margem=margem).w.max() > 0.0
    assert ba.recalques_das_bases(m) == pytest.approx(antes, rel=1e-12)
