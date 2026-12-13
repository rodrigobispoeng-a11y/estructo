"""M3b (13/12/2026, Eng. Rodrigo «aceito a diferença»): o X de cada vazio sai da união só das faces perto dele e fica
guardado por vazio. Oráculo: a conta antiga, com a união de todas as faces da planta (copiada aqui); o X tem de ser o
mesmo a menos de 0,001 mm (só a ordem das diagonais pode mudar). E um vazio longe do que mudou não é refeito."""
import math

import estructo.planta as pl


def _x_antigo(contornos, figuras):
    uniao = pl.uniao_das_faces(figuras)
    return [pl.diagonais_do_vazio(pl.vazio_nas_faces(c, figuras, uniao)) for c in contornos]


def _iguais(a, b, tol=1e-6):
    na = sorted(tuple(sorted(s)) for s in a)
    nb = sorted(tuple(sorted(s)) for s in b)
    return len(na) == len(nb) and all(
        max(math.dist(p, r), math.dist(q, s)) <= tol for (p, q), (r, s) in zip(na, nb))


def _faixa(nome, a, b, larg=0.2):
    (x0, y0), (x1, y1) = a, b
    if y0 == y1:
        c = ((x0, y0 - larg / 2), (x1, y0 - larg / 2), (x1, y0 + larg / 2), (x0, y0 + larg / 2))
    else:
        c = ((x0 - larg / 2, y0), (x0 + larg / 2, y0), (x0 + larg / 2, y1), (x0 - larg / 2, y1))
    return pl.Figura(nome, "Viga", nome, (c,), camada="ativo")


def _plantas():
    """Duas plantas sintéticas: painéis fechados por vigas (um com pilar no canto e viga no meio de um lado), sem
    laje, um longe do outro."""
    figuras, vazios = [], []
    for k, x0 in enumerate((0.0, 20.0, 40.3)):
        x1, y1 = x0 + 5.0 + k * 0.37, 4.0 + k * 0.21
        for n, (a, b) in enumerate((((x0, 0), (x1, 0)), ((x1, 0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, 0)))):
            figuras.append(_faixa(f"V{k}{n}", min(a, b), max(a, b)))
        vazios.append(((x0, 0.0), (x1, 0.0), (x1, y1), (x0, y1)))
    figuras.append(pl.Figura("P1", "Pilar", "P1", (((-0.2, -0.2), (0.25, -0.2), (0.25, 0.3), (-0.2, 0.3)),),
                             camada="ativo"))
    figuras.append(_faixa("V-meio", (22.0, 0.0), (22.0, 1.3), 0.15))
    yield figuras, vazios
    pequenos = [((x, 1.0), (x + 0.8, 1.0), (x + 0.8, 2.1), (x, 2.1)) for x in (1.0, 21.0)]
    yield figuras, vazios + pequenos


def test_x_pelas_faces_perto_igual_a_uniao_de_todas():
    n = 0
    for figuras, vazios in _plantas():
        for novo, antigo in zip(pl.diagonais_dos_vazios(vazios, figuras), _x_antigo(vazios, figuras)):
            assert _iguais(novo, antigo)
            n += 1
    assert n == 8


def test_vazio_longe_nao_e_refeito(monkeypatch):
    figuras, vazios = next(_plantas())
    pl._MEMO_X_DOS_VAZIOS.clear()
    pl.diagonais_dos_vazios(vazios, figuras)
    contas = []
    original = pl.vazio_nas_faces
    monkeypatch.setattr(pl, "vazio_nas_faces", lambda *a: contas.append(1) or original(*a))
    # uma face nova bem longe da planta: nenhum X é refeito
    from dataclasses import replace
    modelo = figuras[0]
    longe = replace(modelo, elemento_id="longe", contornos=(((1e4, 1e4), (1e4 + 1, 1e4), (1e4 + 1, 1e4 + 1)),))
    pl.diagonais_dos_vazios(vazios, [*figuras, longe])
    assert contas == []
    # a mesma face sobre parte do primeiro vazio: só ele é refeito
    perto = replace(modelo, elemento_id="perto", contornos=(((1.0, 1.0), (2.0, 1.0), (2.0, 1.5), (1.0, 1.5)),))
    antes = pl.diagonais_dos_vazios(vazios, figuras)
    depois = pl.diagonais_dos_vazios(vazios, [*figuras, perto])
    assert len(contas) == 1 and depois[1:] == antes[1:]
