"""AS.6f (D-3747 e D-3748): encontros das peças do piso metálico. As contas de referência estão feitas à mão em cada teste."""
from __future__ import annotations

import itertools

import pytest
from shapely.geometry import LineString

from estructo.aco import nervuras as nv
from estructo.aco import pisos
from estructo.aco.escadas import CRITERIOS
from estructo.cargas import pisos_metalicos as pc
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import macros_piso as mp
from estructo.modelo.perfis_metalicos import catalogo
from tests.test_abertura_poligonal_as6e import _chapas, _com, _de_cima, _furo, _piso
from tests.test_macros_metalicas_met20d import _por
from tests.test_piso_metalico_as6 import COTA, PERFIL, _abertura, _mezanino, _pecas, _resolvido


def _nas_vigas(e) -> dict:
    """kN de sobrecarga em cada viga, pelo nome."""
    nomes = {v.id: v.nome for v in e.pavimentos[1].vigas}
    tem = dict.fromkeys(nomes.values(), 0.0)
    for x in pc.cargas(e):
        tem[nomes[x.id]] += x.total("Variável")
    return tem


# --- os grampos -----------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("pontos", [[(1.245, 2.224), (1.572, 2.096), (1.874, 2.252)], [(1.14, 2.223), (1.433, 2.092), (1.886, 2.266)]])
def test_grampos_de_pecas_vizinhas_nao_se_sobrepoem(pontos):
    """A abertura sobre a viga de x = 1,50 m divide a tira em duas peças, e os grampos das duas procuram lugar na mesma ponta da junta."""
    _p, e, c = _piso(pontos, divisao=cj.PECAS_IGUAIS)
    grampos = {k: _de_cima(q) for k, q in _chapas(e, c).items() if "G" in k and k.startswith("PL")}
    assert {"PL3.1", "PL3.2"} <= {k.split("G")[0] for k in grampos}
    assert all(a.intersection(b).area < 1e-7 for a, b in itertools.combinations(grampos.values(), 2))
    assert not any(a.intersection(_furo(c)).area > 1e-6 for a in grampos.values())


# --- a emenda sobre a última viga -----------------------------------------------------------------------------------------------------
def test_peca_nao_se_emenda_na_ultima_viga():
    """Piso de 6,50 × 1,00 m, vigas em x = 0, 3 e 6 m, peça de até 6,00 m e 3 kN/m². A peça da ponta vai de 3,00 a 6,50 m: na última viga,
    3 · (3,50²/2 / 3,00) = 6,125 kN; na primeira, meio vão, 4,50 kN; na do meio, o resto. A folga de 5 mm da emenda tira 0,015 kN."""
    _p, e = _mezanino((0.0, 3.0, 6.0))
    c = _por(e, cj.PISO, _abertura(0.0, 0.0, 6.5, 1.0), comprimento=6.0)
    s = _resolvido(e, c)
    assert [tuple(round(x, 4) for x in p.forma.bounds[::2]) for p in s.pecas] == [(0.0, 2.9975), (3.0025, 6.5)]
    assert not s.avisos
    tem = _nas_vigas(e)
    assert (tem["V1"], tem["V3"]) == pytest.approx((4.50, 6.125), abs=0.01)
    assert sum(tem.values()) == pytest.approx(3 * (6.5 - 0.005), abs=1e-3)
    # e o balanço de 0,50 m entra na verificação da peça
    v = cj.conferir(cj.PISO, c.parametros)
    casos = pisos.da_peca(s.pecas[1].faixas, v, v["permanente"], pisos.peso_do_piso(v), CRITERIOS)[1]
    assert any(x.combinacao.startswith("Balanço") for x in casos)


def test_emenda_que_ja_tinha_dois_apoios_nao_muda():
    """Com a viga na borda, a emenda continua na mais longe que a peça alcança."""
    _p, e = _mezanino((0.0, 1.5, 3.0, 4.5, 6.0))
    c = _por(e, cj.PISO, _abertura(0.0, 0.0, 6.0, 1.0), comprimento=4.6)
    assert [round(p.forma.bounds[0], 4) for p in _resolvido(e, c).pecas] == [0.0, 4.5025]


def test_sem_viga_para_recuar_a_macro_avisa():
    """Peça de até 3,20 m: a da ponta não chega da viga de 3,00 m à borda, e a que fica só na última viga sai no aviso."""
    _p, e = _mezanino((0.0, 3.0, 6.0))
    c = _por(e, cj.PISO, _abertura(0.0, 0.0, 6.5, 1.0), comprimento=3.2)
    assert any("sem dois apoios: PL1.3" in x for x in _resolvido(e, c).avisos)


@pytest.mark.parametrize("xs, S, maior, emenda", [((1.0, 4.0), 4.5, 4.0, 4.0), ((0.8, 6.0), 6.06, 6.0, 6.0), ((0.8, 3.0, 6.0), 6.5, 6.0, 3.0)])
def test_o_recuo_nao_solta_a_peca_do_comeco(xs, S, maior, emenda):
    """O piso começa antes da primeira viga: a emenda não recua para ela, que seria o único apoio da peça de trás."""
    _p, e = _mezanino(xs)
    s = _resolvido(e, _por(e, cj.PISO, _abertura(0.0, 0.0, S, 1.0), comprimento=maior))
    assert [round(p.forma.bounds[0], 4) for p in s.pecas] == [0.0, emenda + 0.0025]
    assert not any("PL1.1" in x for x in s.avisos if x.startswith("sem dois apoios"))


# --- a cantoneira na tira estreita -----------------------------------------------------------------------------------------------------
def _nervura(nome: str) -> nv.Nervura:
    p = catalogo()[nome]
    return nv.Nervura(p.h / 1000, p.tw / 1000, nome)


def test_caixa_da_cantoneira_no_meio_da_tira():
    """Tira de 10 cm entre a borda e a mesa: a caixa de 76,2 mm sobra 11,9 mm de cada lado. Na de 7 cm ela não cabe; a barra chata, sim."""
    n = _nervura('L 3" × 1/4"')
    (t,) = mp._posicoes(0.0, 1.0, 0.5, [(0.10, 1.0)], n)
    assert (t - n.t / 2, t - n.t / 2 + n.largura) == pytest.approx((0.0119, 0.0881), abs=1e-4)
    assert mp._posicoes(0.0, 1.0, 0.5, [(0.07, 1.0)], n) == []
    assert mp._posicoes(0.0, 1.0, 0.5, [(0.07, 1.0)], nv.Nervura(0.05, 0.00475)) == pytest.approx([0.035])


@pytest.mark.parametrize("nome, x0, y0, x1, y1", [
    ('L 3" × 1/4"', 0.562, 2.195, 1.437, 2.592), ('L 3" × 1/4"', 3.259, 3.186, 3.835, 3.95), ('L 2.1/2" × 3/16"', 3.018, 1.176, 4.204, 2.015)])
def test_cantoneira_nao_entra_no_requadro(nome, x0, y0, x1, y1):
    _p, e, c = _piso([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], piso=cj.DE_XADREZ, nervura=cj.CANTONEIRA, cantoneira=nome)
    barras = {x.id: x for x in e.barras_metalicas}
    planta = lambda b: LineString([b.inicio[:2], b.fim[:2]]).buffer(catalogo()[b.perfil].b / 2000, cap_style=2)
    nervuras = [planta(barras[i]) for i in c.barras.values() if barras[i].funcao == bm.NERVURA]
    requadro = [planta(b) for b in barras.values() if b.funcao == bm.REQUADRO]
    assert nervuras and requadro
    assert not any(a.intersection(b).area > 1e-6 for a in nervuras for b in requadro)


# --- o guarda-corpo com a abertura encostada na borda ------------------------------------------------------------------------------------
@pytest.mark.parametrize("largura, pontos", [(1.55, [(3.84, 1.335), (3.84, 1.55)]), (1.55, [(2.85, 1.12), (3.2587, 1.55), (3.44, 1.12)])])
def test_recorte_do_montante_que_chega_na_borda_da_peca(largura, pontos):
    """O recorte que termina exatamente na borda deixava um fio de largura zero, e o guarda-corpo era recusado."""
    _p, e = _mezanino()
    for k, y in enumerate((0.0, largura)):
        e.barras_metalicas.append(bm.BarraMetalica(f"BB{k}", inicio=(0.0, y, COTA - 0.10), fim=(6.0, y, COTA - 0.10), perfil=PERFIL, funcao="Barra"))
    c = _por(e, cj.PISO, _abertura(0.0, 0.0, 6.0, largura), divisao=cj.MEDIDA_E_SOBRA)
    c = _com(e, c, pontos)
    _por(e, cj.GUARDA_CORPO, base=[c.id])
    pecas = [_de_cima(q) for q in _pecas(e, c).values()]
    assert pecas and all(q.is_valid for q in pecas)
