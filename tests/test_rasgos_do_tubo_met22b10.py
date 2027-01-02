"""MET.22b10: os rasgos do tubo no 3D, no IFC e no CNC."""
import math
from collections import Counter

import pytest

from estructo.geometria import tubo_rasgado as tr
from estructo.modelo.muros import volume_da_malha

QUADRADO, DENTRO = [(-50, -50), (50, -50), (50, 50), (-50, 50)], [(-45, -45), (45, -45), (45, 45), (-45, 45)]


def _fechada(triangulos) -> bool:
    """Cada lado de triângulo aparece uma vez em cada sentido."""
    c = Counter((t[k], t[(k + 1) % 3]) for t in triangulos for k in range(3))
    return all(v == 1 and c[b, a] == 1 for (a, b), v in c.items())


def _circulo(r, n=48):
    return [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def test_malha_do_tubo_quadrado():
    """100 × 100 × 5, 1000 mm: 1900·1000 = 1 900 000 mm³. O rasgo de ponta tira 12·100·5 = 6000 de cada parede; o passante, deslocado 40 mm de um lado
    para o outro, 12·130·5 = 7800 de cada uma."""
    ponta = [(0, 100, (0, y), (1, 0), 12) for y in (50, -50)]
    meio = [(400, 530, (0, 50), (1, 0), 12), (440, 570, (0, -50), (1, 0), 12)]
    v, t, a = tr.malha(QUADRADO, DENTRO, 1000, [])
    assert _fechada(t) and volume_da_malha(v, t) == pytest.approx(1_900_000)
    v, t, a = tr.malha(QUADRADO, DENTRO, 1000, ponta + meio)
    assert _fechada(t) and volume_da_malha(v, t) == pytest.approx(1_900_000 - 2 * 6000 - 2 * 7800)
    assert ((max(p[0] for p in v), min(p[0] for p in v)) == (1000, 0)) and a


@pytest.mark.parametrize("giro", [0.0, 0.03, 0.7, 1.9])
def test_malha_do_tubo_redondo(giro):
    """O rasgo de 12,5 mm tira da parede de 3 mm a faixa entre os dois círculos: ∫ (√(R² − x²) − √(r² − x²)) dx de −6,25 a 6,25."""
    R, r, x = 44.45, 41.45, 6.25
    def faixa(raio): return x * math.sqrt(raio ** 2 - x ** 2) + raio ** 2 * math.asin(x / raio)
    tira = faixa(R) - faixa(r)
    n = (-math.sin(giro), math.cos(giro))
    lados = [(k * R * math.cos(giro), k * R * math.sin(giro)) for k in (1, -1)]
    ponta = [(865, 1000, p, n, 2 * x) for p in lados]
    v, t, _a = tr.malha(_circulo(R, 192), _circulo(r, 192), 1000, ponta)
    assert _fechada(t) and volume_da_malha(v, t) == pytest.approx(math.pi * (R ** 2 - r ** 2) * 1000 - 2 * tira * 135, rel=4e-4)               # o polígono de 192 lados tem 0,02 % menos área
    metros = [(a / 1000, b / 1000, (p[0] / 1000, p[1] / 1000), n, 0.0125) for a, b, p in
              ((865, 1000, lados[0]), (865, 1000, lados[1]), (400, 530, lados[0]), (440, 570, lados[1]))]
    v, t, _a = tr.malha(_circulo(R / 1000), _circulo(r / 1000), 1.0, metros)
    assert _fechada(t)


def _lancado(perfil=None):
    """O galpão com a chapa de nó soldada lançada no pé e no alto da B14, que o outro tubo do X não atravessa nela."""
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lm
    from estructo.modelo import pecas_soldadas as ps
    from tools.bench.capturar_met21b import galpao
    p, e = galpao()
    tubo = next(b for b in e.barras_metalicas if b.nome == "B14")
    tubo.perfil = perfil or tubo.perfil
    pilar = next(x for x in e.pilares if (x.x, x.y) == (6.0, 0.0))
    dados = {"prender": lm.SOLDADA, "onde": ps.OBRA, "cobre": 200.0}
    cm.aplicar(e, lm.lancar(e, [lm.LigacaoMetalica(tipo=lm.NO, pecas=[pilar.id, tubo.id], parametros=dados)]))
    return p, e, tubo


@pytest.mark.parametrize("perfil", [None, "TQ 90 × 2,65"])
def test_o_3d_e_o_ifc_trazem_o_rasgo_da_ligacao_lancada(perfil, tmp_path):
    """Rasgos de 200 mm com a chapa de 9,5 mm e a folga de 3 mm. No quadrado, 2·12,5·2,65·200 = 13 250 mm³ por ponta, com a parede de pé."""
    from estructo.bim.exportar_ifc import exportar_edificio
    from estructo.geometria.solidos_metalicos import da_barra
    from estructo.modelo.perfis_metalicos import contorno, vazio
    from estructo.modelo.perfis_metalicos import perfil as do_catalogo
    p, e, tubo = _lancado(perfil)
    x, = e.ligacoes_metalicas
    assert {r[0] for r in x.rasgos} == {tubo.id} and len(x.rasgos) in (2, 4) and {r[4] for r in x.rasgos} == {12.5}
    assert all(math.dist(a, b) == pytest.approx(0.2, abs=1e-6) for _i, a, b, _n, _w in x.rasgos)
    s, = da_barra(e, tubo)
    assert _fechada(s.triangulos) and s.volume_exato > 0
    q = do_catalogo(tubo.perfil)
    from estructo.geometria import poligonos as pg
    (a, b), = [(t.a, t.b) for t in _trechos(e, tubo)]
    inteiro = (pg.area(contorno(q)) - pg.area(vazio(q))) * math.dist(a, b)
    if perfil:
        assert (inteiro - s.volume_exato) * 1e9 == pytest.approx(13_250 * len(x.rasgos) / 2, rel=1e-3)
    else:
        assert (inteiro - s.volume_exato) * 1e9 == pytest.approx(2 * 12.55 * 3 * 200 * len(x.rasgos) / 2, rel=0.02)
    ifcopenshell = pytest.importorskip("ifcopenshell")
    exportar_edificio(e, tmp_path / "x.ifc", p)
    arq = ifcopenshell.open(str(tmp_path / "x.ifc"))
    malhas = [len(m.CoordIndex) for m in arq.by_type("IfcTriangulatedFaceSet")]
    assert len(s.triangulos) in malhas


def _trechos(e, barra):
    from estructo.geometria.solidos_metalicos import trechos_da_barra
    from estructo.modelo.ligacoes_modelo import dos_perfis
    return trechos_da_barra(barra, dos_perfis(e).get(barra.id))


def test_mover_e_guardar_levam_o_rasgo():
    from estructo.modelo import ligacoes_modelo as lm
    _p, e, _tubo = _lancado()
    x, = e.ligacoes_metalicas
    a = x.rasgos[0][1]
    lm.transladar(x, 1.0, 2.0, 3.0)
    assert x.rasgos[0][1] == pytest.approx((a[0] + 1, a[1] + 2, a[2] + 3))


# --- o arquivo de corte ---------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def do_galpao():
    from estructo.aplicacoes import exportar_cnc as ec
    from tools.bench.capturar_met21b import galpao
    p, e = galpao()
    return {x.marca: x for x in ec.linhas(e, p.criterios)}


def test_cnc_do_tubo_redondo(do_galpao):
    """Volta de π·88,9 = 279,29 mm; os dois rasgos ficam a 1/4 e a 3/4 dela, com o arco de 2·44,45·asen(6,25/44,45) = 12,54 mm de largura.
    A CV.1 vai do pé (rasgo de 100) ao cruzamento (90): contas em `test_tubo_na_folha_dos_conjuntos_met22b9`."""
    x = do_galpao["CV.1"]
    assert x.quantidade == 2 and any("zero da volta" in a for a in x.avisos)
    fora, = x.peca.contornos
    volta, arco = math.pi * 88.9, 2 * 44.45 * math.asin(6.25 / 44.45)
    ys = sorted({q.y for q in fora.pontos})
    esperado = [0, *(volta * k + s * arco / 2 for k in (0.25, 0.75) for s in (-1, 1)), volta]
    assert ys == pytest.approx(esperado, abs=0.02)
    L = x.peca.comprimento
    assert sorted({q.x for q in fora.pontos}) == pytest.approx([0, 100, L - 90, L], abs=0.02)


def test_cnc_do_tubo_que_a_chapa_atravessa(do_galpao):
    """Um contorno interno em cada parede, com 140,3 mm e 45,4 mm de um para o outro (contas em `test_tubo_na_folha_dos_conjuntos_met22b9`)."""
    x, = (x for x in do_galpao.values() if x.conjuntos == ["CV.4"] and not x.chapa)
    _fora, *dentro = x.peca.contornos
    assert [c.bloco for c in dentro] == ["IK", "IK"]
    caixas = [(min(q.x for q in c.pontos), max(q.x for q in c.pontos)) for c in dentro]
    assert [b - a for a, b in caixas] == pytest.approx([140.32] * 2, abs=0.1) and caixas[1][0] - caixas[0][0] == pytest.approx(45.4, abs=0.1)


def test_cnc_do_tubo_quadrado():
    """A chapa chega de frente a duas faces opostas: 12,5 mm no meio de cada uma, de 90, e as outras duas faces inteiras."""
    from estructo.aco import cnc_pecas as cp
    from estructo.aco import conjuntos_soldados as cs
    from estructo.aplicacoes.metalica_desenho import montar
    p, e, tubo = _lancado("TQ 90 × 2,65")
    f = montar(e, p.criterios).o.f
    c = next(m.peca for m in f.barras if tubo.id in m.elementos and hasattr(m.peca, "rasgos") and m.peca.rasgos)
    peca, avisos = cp.do_perfil("X", c.perfil, c.aco, cs.faces_do_perfil(c), rasgos=c.rasgos)
    assert not avisos and peca.angulos == (0, 0, 0, 0)
    recortadas = {k.face for k in peca.contornos if len(k.pontos) > 6}
    assert recortadas in ({"v", "h"}, {"o", "u"})
    for k in peca.contornos:
        ys = {round(q.y, 1) for q in k.pontos}
        assert {0.0, 90.0} <= ys and ({38.8, 51.2} <= ys or {38.7, 51.3} <= ys or {38.75, 51.25} <= {q.y for q in k.pontos}) == (k.face in recortadas)


def test_cnc_recusa_a_ligacao_sem_o_rasgo():
    """A ligação guardada antes desta versão não diz o rasgo: o tubo não sai, com o motivo."""
    from estructo.aplicacoes import exportar_cnc as ec
    p, e, tubo = _lancado()
    x, = e.ligacoes_metalicas
    x.rasgos = []
    lidas = [k for k in ec.linhas(e, p.criterios) if ec.SEM_RASGO in k.avisos]
    assert lidas and all(k.peca is None for k in lidas)
    from estructo.modelo import ligacoes_modelo as lm
    assert lm.sem_os_rasgos(e, x) == [tubo.id]


def test_a_chapa_torta_no_tubo_retangular_nao_sai():
    from estructo.aco import cnc_pecas as cp
    from estructo.aco import conjuntos_soldados as cs
    from estructo.aco import fabricacao as fb
    c = fb.Conjunto(fb.BARRA, "a", "A", "TQ 90 × 2,65", "ASTM A500 Gr. B", 0.0, 1000.0)
    faces = cs.faces_do_perfil(c)
    r = math.sqrt(0.5)
    with pytest.raises(cp.SemNC, match="de frente"):
        cp.do_perfil("X", c.perfil, c.aco, faces, rasgos=[((0, 0, 45), (100, 0, 45), (0, r, r), 12.5)])
