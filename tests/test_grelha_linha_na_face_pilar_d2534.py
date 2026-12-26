"""D-2534 (VI.11b2b, 22/12/2026): a linha da malha da laje que corre exatamente sobre a face do pilar o atravessa.

Caso: Tipo 1 da obra-padrão de protendidas alta (`tools/obra_padrao_prot_tqs.py`, 19 tipos), P8 40 × 105 cm em (24; 8)
com a V4 pelo eixo; a linha x = 23,80 da malha de 35 cm coincide com a face do pilar.

Oráculos independentes:
1. TQS V25 (EST-OP-PROTENDIDAS-19, FOR0003M.GRE): RIGID 6527 e 6528 dos cantos (23,80; 7,475) e (23,80; 8,525) ao
   apoio da V4 em (24; 8). FOR0003M.RSX, caso PP: cortantes da laje 18,24 tf na linha x = 23,80 antes do canto (barra
   6524), 12,70 tf na barra da laje à V4 em y = 7,35 (1521) e 9,20 tf na V4 entre 7,35 e a face (6729), que levanta.
2. Equilíbrio do nó da laje: com o corpo rígido, o cortante da linha da face é maior que o que a laje levava com a mola.
"""
import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio

TF = 9.80665


def _grelha(ligado: bool):
    from estructo.vigas import processamento as vp
    from tools.obra_padrao_prot_tqs import projeto_protendidas
    p = projeto_protendidas(19)
    e = p.edificios[0]
    p.criterios.append(Criterio("grelha_linha_na_face_atravessa_pilar", 1.0 if ligado else 0.0, "edifício", e.id))
    pav = next(a for a in e.pavimentos if a.nome.startswith("Tipo"))
    g = vp.resolver_grelha(p, e, pav.id, hiperestatico=False)
    return g.snapshot, g.resultados["PP"].esforcos


def _barra(snap, a, b, tipo):
    nos = {n.id: (n.x, n.y) for n in snap.nos}

    def perto(q, r):
        return abs(q[0] - r[0]) < 2e-3 and abs(q[1] - r[1]) < 2e-3
    return next((x.id for x in snap.barras if x.tipo == tipo and
                 ((perto(nos[x.no_i], a) and perto(nos[x.no_j], b)) or
                  (perto(nos[x.no_i], b) and perto(nos[x.no_j], a)))), None)


@pytest.fixture(scope="module")
def ligada():
    return _grelha(True)


def test_os_dois_cantos_vao_ao_apoio_do_pilar(ligada):
    snap, _ = ligada
    for y in (7.475, 8.525):
        assert _barra(snap, (23.8, y), (24.0, 8.0), "elo_rigido"), y


def test_cortantes_junto_do_p8_como_o_tqs(ligada):
    snap, esf = ligada
    casos = [((23.8, 7.35), (23.8, 7.465), "grelha_laje", 18.24), ((23.8, 7.35), (23.9, 7.35), "grelha_laje", 12.70),
             ((24.0, 7.35), (24.0, 7.655), "grelha_viga", 9.20)]
    for a, b, tipo, tqs in casos:
        v = abs(float(esf[_barra(snap, a, b, tipo)][2])) / TF
        assert v == pytest.approx(tqs, rel=0.05), (a, b)


def test_desligado_volta_a_mola_em_cada_canto():
    snap, esf = _grelha(False)
    assert _barra(snap, (23.8, 7.475), (24.0, 8.0), "elo_rigido") is None
    assert abs(float(esf[_barra(snap, (23.8, 7.35), (23.8, 7.465), "grelha_laje")][2])) / TF < 10.0


def test_criterio_no_catalogo():
    d = cr.POR_CHAVE["grelha_linha_na_face_atravessa_pilar"]
    assert d.padrao == 1.0 and (d.minimo, d.maximo) == (0.0, 1.0)
