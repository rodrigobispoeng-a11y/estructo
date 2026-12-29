"""PRE.23r (28/12/2026, D-3624 e D-4100): em «Ferros em 3D», a viga I pré-moldada com capa e a de barras emendadas saem sem choque entre os ferros.
Oráculos: contas à mão e o verificador de colisões."""
import math
from collections import Counter

import pytest
from test_viga_capa_negativa_pre11b import _engastada
from test_viga_peca_armadura_pre16c import DENTES, _edificio, _sem_forma

from estructo.aplicacoes import detalhar
from estructo.colisao import barra3d as b3
from estructo.colisao import colocacao as co
from estructo.colisao import propostas as pr


def _vigas(p, e):
    _sem_forma(p)
    docs = [d for d in detalhar.gerar(p, e, ("vigas",))[0] if d.aplicacao["tipo"] == "viga_peca"]
    assert docs
    return [(d.aplicacao["modelo_3d"], co.do_documento(d)) for d in docs]


def _com_capa(b, h, vao, engaste, q):
    p, e = _engastada(q=q, f=engaste, xs=(0.0, vao, 2 * vao), secao_peca="I")
    for v in e.pavimentos[1].vigas:
        v.b, v.h = b, h
    return _vigas(p, e)


def _sem_capa(b, h, vao):
    p, e = _edificio((0.0, vao), b, h, secao_peca="I", **{k: 0.0 for k in DENTES})
    return _vigas(p, e)


def _graves(c):
    itens = [i[0] if isinstance(i, tuple) else i.ocorrencia for i in pr.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos)).itens]
    return [i.mensagem for i in itens if i.severidade == "grave"]


def _confere(d, c):
    assert not _graves(c)
    assert Counter(b.marca for b in c.barras if not b.id.startswith("ALÇA")) == dict(d["quantidades"])


@pytest.mark.parametrize("engaste,q", [(0.0, 15.0), (1.0, 30.0)])
def test_caudas_das_duas_mesas_lado_a_lado(engaste, q):
    """Peça de 30 × 50: a alma reta tem 50 − 2·15 = 20 cm e cada estribo de mesa entra 10 nela. As caudas de cima e de baixo acabam as duas a 25 cm do
    fundo; no mesmo plano, bateriam de ponta. Ficam um diâmetro ao lado, 5 mm × 1,15 = 5,75 mm. São 29 em cada mesa: 5,56 − 2·0,025 = 5,51 m a cada 19 cm."""
    for d, c in _com_capa(0.30, 0.50, 6.0, engaste, q):
        _confere(d, c)
        cima, baixo = ([b.pontos[0] for b in c.barras if b.marca == m["marca"]] for m in d["mesas"])
        assert len(cima) == len(baixo) == 29 and {round(p[2], 6) for p in cima + baixo} == {0.25}
        perto = [min(abs(p[0] - q[0]) for q in cima) for p in baixo]
        assert min(perto) >= 0.00575 - 2e-6 and sorted(perto)[len(perto) // 2] <= 0.00575 + 2e-4


def test_estribos_das_mesas_que_nao_se_encontram_ficam_no_mesmo_plano():
    """30 × 60: 30 cm de alma reta e 10 de cada cauda; sobram 10 entre elas."""
    (d, c), *_ = _com_capa(0.30, 0.60, 6.0, 0.0, 15.0)
    _confere(d, c)
    cima, baixo = ([b.pontos[0] for b in c.barras if b.marca == m["marca"]] for m in d["mesas"])
    assert min(p[2] for p in cima) - max(p[2] for p in baixo) == pytest.approx(0.10)
    assert [p[0] for p in cima] == pytest.approx([p[0] for p in baixo])


@pytest.mark.parametrize("h,vao", [(0.90, 12.5), (1.00, 14.0)])
def test_barra_emendada_nao_entra_na_diagonal_da_mesa(h, vao):
    """50 × 90 acima de 12 m: a barra de pele ø6,3 da ponta da mesa de baixo, a 6,75 cm do fundo, subia 6,3 mm no traspasse; a diagonal do estribo ø5 passa ali a
    menos que os (6,3 + 5)·1,15/2 = 6,5 mm entre os eixos. Vai para o meio da peça, na mesma altura e encostada na outra."""
    (d, c), = _sem_capa(0.50, h, vao)
    _confere(d, c)
    pele = [b for b in c.barras if b.papel == "longitudinal" and b.bitola == 6.3 and len(b.pontos) == 4 and min(p[2] for p in b.pontos) < 0.08]
    assert len(pele) == 2
    for b in pele:
        a, z = b.pontos[0], b.pontos[-1]
        assert a[2] == z[2] and abs(z[1] - 0.25) - abs(a[1] - 0.25) == pytest.approx(0.0063)


def test_barra_emendada_da_alma_segue_subindo():
    """35 × 70 de 12,5 m: a barra de pele ø6,3 mais alta da alma, a 45 cm, não tem vizinha em cima nem diagonal junto: sobe rente ao ramo do estribo e, no
    traspasse, fica 6,3 mm acima da outra, na mesma largura. Para o meio da alma, ela fecharia o vão do vibrador (C4)."""
    (d, c), = _sem_capa(0.35, 0.70, 12.5)
    _confere(d, c)
    pele = [b for b in c.barras if b.papel == "longitudinal" and b.bitola == 6.3 and len(b.pontos) == 4 and 0.40 < b.pontos[-1][2] < 0.50]
    assert len(pele) == 2
    for b in pele:
        a, z = b.pontos[0], b.pontos[-1]
        assert a[1] == z[1] and a[2] - z[2] == pytest.approx(0.0063)


@pytest.mark.parametrize("b,h,vao,engaste,q", [(0.30, 0.50, 6.0, 0.0, 30.0), (0.30, 0.60, 9.0, 0.0, 20.0)])
def test_lacos_da_ponta_com_lugar(b, h, vao, engaste, q):
    """Tirante de dois laços ø12,5: entre eles, ao menos os 14,375 mm com as nervuras e a flecha das cordas das duas dobras (0,5 mm de cada)."""
    for d, c in _com_capa(b, h, vao, engaste, q):
        _confere(d, c)
        zs = sorted({round(x.pontos[0][2], 6) for x in c.barras if x.papel == "laco" and x.bitola == 12.5})
        assert len(zs) == 2 and zs[1] - zs[0] >= 0.014375 + 2 * b3.ERRO_CORDA - 2e-6


def test_alca_desce_o_que_falta_para_passar_sob_a_diagonal():
    """30 × 60 de 9 m com estribos ø6,3 a cada 7 cm: nem a alça nem o estribo da mesa têm para onde ir. A perna deitada ø16 desce poucos mm, no máximo 1 cm."""
    for d, c in _com_capa(0.30, 0.60, 9.0, 1.0, 20.0):
        _confere(d, c)
        fundos = [min(p[2] for p in x.pontos) for x in c.barras if x.id.startswith("ALÇA")]
        da_prancha = d["alca"]["altura"] - d["alca"]["desce"]
        assert len(fundos) == 2 and all(da_prancha - 0.010 - 1e-9 <= z < da_prancha and not math.isclose(z, da_prancha) for z in fundos)


def test_segunda_camada_sob_a_diagonal_da_mesa():
    """30 × 60 de 9 m, 30 kN/m: 6 ø16 embaixo e 2 na segunda camada, a 4,3 + 1,6 + 2,0 = 7,9 cm do fundo. No canto ela encontra a dobra em que o estribo ø5 da
    mesa vira para a alma, e subir não a livra: sai do lugar até 2 mm, só ela, e continua acima da primeira."""
    for d, c in _com_capa(0.30, 0.60, 9.0, 0.0, 30.0):
        assert not [m for m in _graves(c) if "Interpenetração" in m]
        retas = [b.pontos[1] for b in c.barras if b.papel == "longitudinal" and b.bitola == 16.0 and not b.id.startswith("ALÇA")]
        segunda = [p for p in retas if p[2] > 0.06]
        assert len(retas) == 8 and len(segunda) == 2
        for p in segunda:
            fora = math.dist((abs(p[1] - 0.15), p[2]), (0.107, 0.079))
            assert 0.0 < fora <= 0.002


def test_alca_entre_as_pernas_do_tirante_comprido():
    """35 × 70 com dente: as pernas do tirante ø12,5 vão até 2,5 + 110 = 112,5 cm, uma de cada lado do eixo, e a alça da prancha fica a 111,2. Entre elas não cabe a
    alça ao lado da barra do meio: ela passa para depois da ponta do tirante, a no máximo 8 cm do lugar."""
    p, e = _engastada(q=10.0, f=0.0, xs=(0.0, 6.0, 12.0), secao_peca="I", **DENTES)
    for v in e.pavimentos[1].vigas:
        v.b, v.h = 0.35, 0.70
    for d, c in _vigas(p, e):
        _confere(d, c)
        alca = min((x for x in c.barras if x.id.startswith("ALÇA")), key=lambda x: x.pontos[4][0])
        assert alca.pontos[4][0] - 0.00625 >= 1.125
        assert 0.04 < (alca.pontos[4][0] + alca.pontos[5][0]) / 2 - d["alca"]["lugar"] <= 0.08 + 1e-9
