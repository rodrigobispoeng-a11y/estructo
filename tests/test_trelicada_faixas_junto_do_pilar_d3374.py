"""VI.11g2 (D-3373 e D-3374): treliçada com vigotas justapostas × TQS V26.8 (`python -m tools.obra_padrao_lajes_tqs --justapostas` e
`--justapostas-sonda`, processados do zero no TQS em 23/12/2026).

Oráculos: seções (alma e mesa, m), nós e cargas dos FOR0003M.GRE e FOR0004M.GRE. À mão: mesa de quatro vigotas de 12 cm no vão de 48,
(48 + 33)/4 = 20,25 cm."""
import math

import pytest

from estructo.vigas import processamento as vp
from tools.obra_padrao_lajes_tqs import projeto_lajes


def _grelha(piso, **modelo):
    proj = projeto_lajes(**modelo)
    ed = proj.edificios[0]
    s = vp.grelha_carregada(proj, ed, next(p for p in ed.pavimentos if p.nome == piso).id)
    assert s.erros == []
    return s


@pytest.fixture(scope="module")
def sonda():
    return {p: _grelha(p, sonda=True) for p in ("Piso 1", "Piso 2")}


@pytest.fixture(scope="module")
def jus2():
    return _grelha("Piso 1", justapostas=True)


def _vigotas(s, x=None, y=None):
    """Barras de laje ao longo da linha x (ou y), dentro da planta de cima ou de baixo dada pelo outro limite."""
    nos = {n.id: (n.x, n.y) for n in s.nos}
    k, c = (0, x[0]) if x else (1, y[0])
    lo, hi = (x or y)[1:]
    return [b for b in s.barras if b.tipo == "grelha_laje" and all(abs(nos[i][k] - c) < 1e-3 for i in (b.no_i, b.no_j))
            and lo <= (nos[b.no_i][1 - k] + nos[b.no_j][1 - k]) / 2 <= hi]


def _medidas(s, barras):
    secoes = {x.id: dict(x.dimensoes) for x in s.secoes}
    saida = set()
    for b in barras:
        d = secoes[b.secao_id]
        saida.add((round(d.get("bw", d.get("b", d.get("bw_inferior", 0.0))), 3), round(d.get("mesa", d.get("largura", 0.0)), 4)))
    return saida


def test_sobra_de_11_cm_junto_da_viga_e_vigota_corrente(sonda):
    """L2 do Piso 2: a sobra de 0,11 dos dois lados é a T de mesa 0,42; a de 0,10 da L3 e a de 0,13 da L5, retângulo."""
    s = sonda["Piso 2"]
    corrente = _medidas(s, _vigotas(s, x=(5.56, 0.3, 4.7)))
    assert len(corrente) == 1 and next(iter(corrente))[1] == pytest.approx(0.42)
    for x in (5.13, 9.87):
        assert _medidas(s, _vigotas(s, x=(x, 0.3, 4.7))) == corrente
    assert _medidas(s, _vigotas(s, y=(0.125, 10.3, 14.7))) == {(0.10, 0.0)}
    assert _medidas(s, _vigotas(s, y=(5.14, 5.3, 9.7))) == {(0.13, 0.0)}


def test_carga_da_sobra_de_11_cm(sonda):
    """No .GRE todas as vigotas em T da L2 levam a mesma carga por metro: 0,416/4,675 = 0,445/5,000 = 0,089 tf/m de permanente."""
    s = sonda["Piso 2"]

    def por_metro(x):
        ids = {b.id for b in _vigotas(s, x=(x, 0.3, 4.7))}
        return {round(-c.q[2], 6) for c in s.cargas if c.barra_id in ids and c.caso == "Permanente"}
    assert len(por_metro(5.56)) == 1 and por_metro(5.13) == por_metro(5.56)
    assert next(iter(por_metro(5.13))) / 9.80665 == pytest.approx(0.089, rel=0.01)


@pytest.mark.parametrize("piso, eixos, alma, mesa", [
    ("Piso 2", (3.465, 3.585, 3.705, 3.825), 0.12, 0.2025), ("Piso 1", (8.25, 8.37, 8.49), 0.12, 0.12), ("Piso 1", (11.015, 11.135), 0.12, 0.12)])
def test_vigotas_de_12_cm_exatos(sonda, piso, eixos, alma, mesa):
    """O vão de 48 cm em quatro é T; os de 36 em três e de 24 em duas, retângulo."""
    s = sonda[piso]
    y = (0.3, 4.7) if eixos[0] == 8.25 else (5.3, 9.7)
    for x in eixos:
        assert _medidas(s, _vigotas(s, x=(x, *y))) == {(alma, mesa)}


def test_faixa_que_passa_na_face_do_pilar_tem_o_no_da_face(sonda):
    """P11 (10, 10), 0,50 × 0,20: a faixa de borda x = 10,2513 passa a 1 mm da face 10,25. No .GRE o nó 293 (10,250; 9,900) é das duas
    linhas e da barra rígida ao pilar; a transversal segue com a ponta de 1 cm até 10,26."""
    s = sonda["Piso 2"]
    nos = {n.id: (n.x, n.y) for n in s.nos}
    (face,) = [i for i, q in nos.items() if math.dist(q, (10.25, 9.90)) < 0.002]
    outros = sorted(nos[b.no_j if b.no_i == face else b.no_i] for b in s.barras if face in (b.no_i, b.no_j))
    assert face in {v.no for v in s.vinculos}
    assert len([q for q in outros if abs(q[0] - 10.25) < 0.003]) == 2                    # a faixa, dos dois lados do nó
    assert [q for q in outros if q[0] == pytest.approx(10.26) and q[1] == pytest.approx(9.90)]
    assert all(math.dist(nos[b.no_i], nos[b.no_j]) > 1e-4 for b in s.barras if b.tipo == "grelha_laje")


def test_faixas_se_cruzam_sem_no_ate_5_cm_da_ponta(jus2):
    """P6 (5, 5), face em x = 5,20 e ponta de 1 cm até 5,21: a faixa x = 5,255 cruza a y = 4,90 a 4,5 cm da ponta e não há nó no .GRE; na
    ponta de fora, a transversal vai direto de 5,21 à vigota seguinte."""
    nos = {n.id: (n.x, n.y) for n in jus2.nos}
    assert [q for q in nos.values() if math.dist(q, (5.21, 4.90)) < 0.002]
    assert not [q for q in nos.values() if math.dist(q, (5.255, 4.90)) < 0.002]
