"""VI.11z5 (obra-padrão, Piso 2, FOR0004M.GRE e FOR0001.POR do TQS V26).

D-2326: na grelha (mesa da capa ligada, `mesas_do_portico`) a viga ao lado de laje TRELIÇADA fica retangular dos dois
lados (V1, V2, V3, V5 e V6 do Piso 2 ao lado da treliçada de capa 0,04: seção sem mesa no .GRE). Critério
`grelha_mesa_trelicada_retangular`; 1 deixa a viga retangular na rigidez, com a mesa da capa na flexão (D-2326b, padrão
desde 16/12/2026); 0, a mesa da capa até 0,1·a (D-2318).

D-2327: uma aba só por vão, a menor dos lados com laje (V8 vão 1: maciça 0,1·a = 0,364 de um lado, nervurada com o
meio vazio 0,2245 do outro; bf = 0,599 = 0,15 + 2·0,2245 no .GRE e no .POR). Critério `portico_mesa_menor_aba`,
padrão 1.

Conta à mão (viga 15 × 50 de 5 m do `test_portico_espacial`, maciça de 0,12 do lado +y, nervurada PavPlus de capa 0,10
do lado −y, nervuras paralelas à viga, D-1965): aba da nervurada = 0,5·(0,485 + 0,455)/2 = 0,235; a da maciça,
0,1·a ≈ 0,49 > 0,235. Com a D-2327 as duas abas valem 0,235, e a espessura é a menor (Esp.LS, D-1557), a capa 0,10:
- alma 0,15·0,50 = 0,075 m² (centro a 0,25 do topo); abas 2·0,235·0,10 = 0,047 m² (centro a 0,05);
- A = 0,122; zc = (0,075·0,25 + 0,047·0,05)/0,122 = 0,02110/0,122 = 0,1729508;
- Iy = 0,15·0,5³/12 + 0,075·(0,25 − zc)² + 0,47·0,10³/12 + 0,047·(zc − 0,05)²."""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura

from test_portico_espacial import _portico_simples, _secao

VIGOTAS = FormaNervura("Teste treliçada", "teste", "unidirecional", 0.12, 0.42, 0.33, 0.33, 0.0, 0.0, 0.0)
PAVPLUS = FormaNervura("Teste PavPlus", "teste", "bidirecional", 0.25, 0.61, 0.485, 0.455, 0.61, 0.485, 0.455)


def _gerar(proj, ed, v1, criterios):
    proj.criterios.append(Criterio("portico_mesa_capa_nervurada", 1.0, "edifício", ed.id))   # como a grelha pede
    for chave, valor in criterios.items():
        proj.criterios.append(Criterio(chave, valor, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    return _secao(s, bv)


def _trelicada(**criterios):
    proj, ed, _p1, _p2, v1 = _portico_simples()
    ed.pavimentos[1].lajes.append(el.Laje("L1", tipo="Treliçada", contorno=[(0.0, 0.0), (5.0, 0.0), (5.0, 3.0),
                                                                            (0.0, 3.0)],
                                          espessura=0.16, nervura=el.NervuraLaje(VIGOTAS, 0.04, 0.0, 0.0)))
    return _gerar(proj, ed, v1, criterios)


def _macica_e_nervurada(**criterios):
    proj, ed, _p1, _p2, v1 = _portico_simples()
    cob = ed.pavimentos[1]
    cob.lajes.append(el.Laje("L1", tipo="Maciça", contorno=[(0.0, 0.0), (5.0, 0.0), (5.0, 3.0), (0.0, 3.0)],
                             espessura=0.12))
    cob.lajes.append(el.Laje("L2", tipo="Nervurada", contorno=[(0.0, -3.0), (5.0, -3.0), (5.0, 0.0), (0.0, 0.0)],
                             espessura=0.35, nervura=el.NervuraLaje(PAVPLUS, 0.10, 0.0, 0.0)))
    return _gerar(proj, ed, v1, criterios)


def test_trelicada_deixa_a_viga_retangular_na_grelha():
    """D-2326b (16/12/2026): retangular só na rigidez (A e I da alma 0,15 × 0,50, como o .GRE); a mesa da capa fica
    nas dimensões da seção, para a flexão da viga (o TQS dimensiona com o BCs do RELGER, com a capa)."""
    sec = _trelicada(grelha_mesa_trelicada_retangular=1.0)
    dims = dict(sec.dimensoes)
    assert max(dims["b_esq"], dims["b_dir"]) > 0.4 and max(dims["hf_esq"], dims["hf_dir"]) == pytest.approx(0.04)
    assert sec.area == pytest.approx(0.15 * 0.5, rel=1e-9)
    assert sec.iy == pytest.approx(0.15 * 0.5 ** 3 / 12, rel=1e-9)


def test_trelicada_no_padrao_com_a_mesa_da_capa():
    dims = dict(_trelicada().dimensoes)
    assert max(dims["b_esq"], dims["b_dir"]) > 0.4 and min(dims["b_esq"], dims["b_dir"]) == 0.0
    assert max(dims["hf_esq"], dims["hf_dir"]) == pytest.approx(0.04)


def test_uma_aba_so_por_vao_a_menor_dos_lados():
    sec = _macica_e_nervurada()
    dims = dict(sec.dimensoes)
    assert (dims["b_esq"], dims["b_dir"]) == pytest.approx((0.235, 0.235))
    assert (dims["hf_esq"], dims["hf_dir"]) == pytest.approx((0.10, 0.10))
    zc = (0.075 * 0.25 + 0.047 * 0.05) / 0.122
    assert zc == pytest.approx(0.1729508, abs=1e-7)
    iy = 0.15 * 0.5 ** 3 / 12 + 0.075 * (0.25 - zc) ** 2 + 0.47 * 0.10 ** 3 / 12 + 0.047 * (zc - 0.05) ** 2
    assert sec.area == pytest.approx(0.122, rel=1e-12)
    assert sec.iy == pytest.approx(iy, rel=1e-9)


def test_menor_aba_desligada_cada_lado_com_a_sua():
    dims = dict(_macica_e_nervurada(portico_mesa_menor_aba=0.0).dimensoes)
    abas = sorted((dims["b_esq"], dims["b_dir"]))
    assert abas[0] == pytest.approx(0.235) and abas[1] > 0.4
