"""IU.F161 (22/12/2026, recorte do 3D por comando): o recorte da edição olha só os prismas da vizinhança de cota dos
alvos (`encontros._vizinhanca_da_edicao`), não o edifício inteiro; as vigas entram com o grupo (pavimento, ocorrência)
inteiro, porque o canto em L (`fechar_cantos`) estica uma viga até a face da outra do mesmo grupo.

Oráculo: o mesmo `_recortar_encontros` com a vizinhança desligada (todos os prismas, como antes do IU.F161), prisma a
prisma, para cada elemento editado sozinho e em pares; e a lista da vizinhança conferida à mão no edifício de dois
pisos abaixo."""
from __future__ import annotations

import itertools

from estructo.geometria import encontros as enc
from estructo.geometria.solidos import Prisma


def _ret(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _p(ident, tipo, pav, contorno, z0, z1, ocorrencia=1):
    return Prisma(ident, ident.split(":")[0], tipo, pav, ocorrencia, contorno, (), z0, z1)


def _edificio():
    """Dois pisos de 3 m sobre um bloco com estaca. Em cada piso, duas vigas em L no canto do pilar (a ponta de cada
    uma cai dentro da outra: o canto fecha esticando as duas), uma viga solta longe delas e a laje; o piso 1 tem uma
    cubeta sob a laje."""
    s = [_p("E1:0", "Estaca", "fund", _ret(-0.15, -0.15, 0.15, 0.15), -8.0, -0.5),
         _p("B1:0", "Bloco", "fund", _ret(-0.4, -0.4, 0.4, 0.4), -1.0, 0.0)]
    for k, (pav, z) in enumerate((("pav1", 3.0), ("pav2", 6.0))):
        s += [_p(f"P1:{k}", "Pilar", pav, _ret(-0.1, -0.1, 0.1, 0.1), z - 3.0, z),
              _p(f"VA{k}:0", "Viga", pav, _ret(0.0, -0.075, 4.0, 0.075), z - 0.5, z),    # V horizontal, ponta no pilar
              _p(f"VB{k}:0", "Viga", pav, _ret(3.925, 0.0, 4.075, 3.0), z - 0.5, z),     # L com a VA em x = 4
              _p(f"VC{k}:0", "Viga", pav, _ret(10.0, 5.0, 14.0, 5.15), z - 0.5, z),      # longe, no mesmo grupo
              _p(f"L{k}:0", "Laje", pav, _ret(0.0, 0.0, 4.0, 3.0), z - 0.12, z)]
    s.append(_p("C1:0", "Cubeta", "pav1", _ret(1.0, 1.0, 1.6, 1.6), 2.6, 2.88))
    return s


def _inteiro(monkeypatch, prismas, somente):
    with monkeypatch.context() as m:
        m.setattr(enc, "_vizinhanca_da_edicao", lambda prismas, somente: list(prismas))
        return enc._recortar_encontros(tuple(prismas), frozenset(somente))


def test_vizinhanca_do_piso_de_cima_deixa_o_resto_de_fora():
    prismas = _edificio()
    ids = [p.id for p in enc._vizinhanca_da_edicao(prismas, {"VB1"})]
    # o grupo inteiro das vigas do piso 2 (VC1 longe em planta, mas é do grupo), o lance do pilar e a laje da faixa de
    # cota (5,5 a 6); o piso 1 (lance de baixo, vigas, laje, cubeta) e a fundação não
    assert ids == ["P1:1", "VA1:0", "VB1:0", "VC1:0", "L1:0"]
    # o lance de baixo do pilar (0 a 3) encosta na cota 0 do bloco (folga TOL_Z) e entra; a estaca e as vigas, não
    assert [p.id for p in enc._vizinhanca_da_edicao(prismas, {"B1"})] == ["B1:0", "P1:0"]
    assert [p.id for p in enc._vizinhanca_da_edicao(prismas, {"E1"})] == ["E1:0", "B1:0"]
    # a cubeta (não recorta ninguém) só entra quando é ela a editada
    assert "C1:0" in [p.id for p in enc._vizinhanca_da_edicao(prismas, {"C1"})]
    assert enc._vizinhanca_da_edicao(prismas, {"nada"}) == []


def test_ocorrencias_do_mesmo_pavimento_sao_grupos_separados():
    prismas = [_p("VA:1", "Viga", "tipo", _ret(0.0, -0.075, 4.0, 0.075), 2.5, 3.0, 1),
               _p("VA:2", "Viga", "tipo", _ret(0.0, -0.075, 4.0, 0.075), 5.5, 6.0, 2),
               _p("VB:2", "Viga", "tipo", _ret(3.925, 0.0, 4.075, 3.0), 5.5, 6.0, 2)]
    assert [p.id for p in enc._vizinhanca_da_edicao(prismas, {"VB"})] == ["VA:2", "VB:2"]


def test_recorte_da_edicao_igual_ao_do_edificio_inteiro(monkeypatch):
    prismas = _edificio()
    elementos = sorted({p.elemento_id for p in prismas})
    casos = [{e} for e in elementos] + [set(par) for par in itertools.combinations(elementos, 2)]
    for somente in casos:
        assert enc._recortar_encontros(tuple(prismas), frozenset(somente)) == _inteiro(monkeypatch, prismas, somente), \
            somente
    # o canto em L foi fechado na edição da VA1 só (a VB1 do grupo entrou e a VA1 foi até a face de fora dela, x = 4,075)
    va = enc._recortar_encontros(tuple(prismas), frozenset({"VA1"}))["VA1"]
    assert max(x for p in va for x, _ in p.contorno) == 4.075
