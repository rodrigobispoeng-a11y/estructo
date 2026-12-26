"""IU.F116 (15/12/2026): as cubetas seguidas de uma laje somadas num bloco guardado (`planta._bloco_guardado`) nas
referências de snap. Oráculo: a conta inteira de antes do IU.F103 (`_referencias_de_snap_inteiras`) e as matrizes da
conta preguiçosa (`tests/test_matrizes_snap_iu_f111._iguais`), com pontos repetidos entre blocos (o caminho ponto a
ponto) e sem repetidos (o bloco de uma vez), blocos trocados, partidos e reaproveitados."""
import random

from estructo import planta as pl
from tests.test_matrizes_snap_iu_f111 import _iguais


def _cubeta(laje, k, x0, y0, rnd):
    a = (x0 + rnd.choice([0.0, 0.25]), y0)
    b = (a[0] + 0.5, y0)
    c = (a[0] + 0.5, y0 + 0.5)
    d = (a[0], y0 + 0.5)
    return pl.Figura(f"{laje}#cubeta:{k}", "Cubeta", f"C{k}", ((a, b, c, d),), camada="ativo")


def _outra(k, rnd):
    tipo = rnd.choice(["Pilar", "Viga", "Laje"])
    p = (float(rnd.choice([0, 1, 2])), float(rnd.choice([0, 1])))
    q = (p[0] + 0.5, p[1] + 0.5)
    return pl.Figura(f"E{k}", tipo, f"E{k}", ((p, (q[0], p[1]), q, (p[0], q[1])),), eixo=(p, q),
                     camada=rnd.choice(["ativo", "ativo", "vizinho"]))


def _planta(rnd, repetidos: bool):
    figs = []
    for laje in range(rnd.randint(1, 5)):
        if rnd.random() < 0.5:
            figs.append(_outra(laje, rnd))
        passo = 0.5 if repetidos else 7.0              # 7 m: nenhuma cubeta encosta em outra laje
        for k in range(rnd.randint(1, 12)):
            figs.append(_cubeta(f"L{laje}", k, laje * passo + (k % 4) * 0.5, (k // 4) * 0.5, rnd))
    return figs


def test_blocos_iguais_a_conta_inteira():
    rnd = random.Random(116)
    for volta in range(60):
        figs = _planta(rnd, repetidos=volta % 2 == 0)
        for _ in range(3):
            r = pl.referencias_de_snap(figs)
            assert r == pl._referencias_de_snap_inteiras(figs)
            _iguais(r)
            if len(figs) > 2:                          # outra figura no meio parte um bloco; uma cubeta trocada
                k = rnd.randrange(len(figs))
                figs = figs[:k] + [_outra(900 + volta, rnd)] + figs[k:]
                j = next((i for i, f in enumerate(figs) if f.tipo == "Cubeta"), None)
                if j is not None:
                    f = figs[j]
                    figs[j] = pl.Figura(f.elemento_id, "Cubeta", f.nome, f.contornos, camada="ativo")


def test_bloco_reaproveitado_so_com_as_mesmas_figuras():
    rnd = random.Random(7)
    figs = [_cubeta("LX", k, k * 0.5, 0.0, rnd) for k in range(6)]
    pl.referencias_de_snap(figs)
    bloco = pl._MEMO_BLOCOS_SNAP["LX"][1]
    pl.referencias_de_snap(list(figs))
    assert pl._MEMO_BLOCOS_SNAP["LX"][1] is bloco         # as mesmas figuras: o mesmo bloco
    outra = list(figs)
    outra[3] = _cubeta("LX", 3, 9.0, 9.0, rnd)
    r = pl.referencias_de_snap(outra)
    assert pl._MEMO_BLOCOS_SNAP["LX"][1] is not bloco
    assert r == pl._referencias_de_snap_inteiras(outra)
    _iguais(r)
