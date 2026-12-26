"""D-1965 (VI.10d8f, OBRA-4, FOR0001.POR do TQS V26 em Modelo IV, bloco SECOES campos 11/12): ao lado da nervurada
PavPlus (intereixo 0,61; vazio embaixo 0,485 e em cima 0,455; capa 0,10) a mesa das vigas da torre é bw + 0,235 por lado
em todos os pisos, qualquer que seja o vão: 0,235 = 0,5·(0,485 + 0,455)/2, a regra b1 ≤ 0,5·b2 da NBR 6118:2023,
14.6.2.2, com b2 = vão livre entre as nervuras paralelas à viga. Critério `portico_mesa_nervura_meio_vazio`, padrão 1.

Conta à mão (viga 15 × 50 de 5 m do `test_mesa_nervurada_d1056`, a = 5,0, laje só do lado +y):
b3 = min(0,1·5,0; 0,5·(0,485 + 0,455)/2) = min(0,50; 0,235) = 0,235; capa 0,10.
- alma 0,15·0,50 = 0,075 m² (centro a 0,25 do topo); aba 0,235·0,10 = 0,0235 m² (centro a 0,05);
- A = 0,0985; zc = (0,075·0,25 + 0,0235·0,05)/0,0985 = 0,019925/0,0985 = 0,2022843;
- Iy = 0,15·0,5³/12 + 0,075·(0,25 − zc)² + 0,235·0,10³/12 + 0,0235·(zc − 0,05)².
Sem nervura paralela à viga (fôrma unidirecional girada 90°: as nervuras correm em y, perpendiculares à viga), sem o
limite: b3 = 0,50."""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura

from test_portico_espacial import _portico_simples, _secao

PAVPLUS = FormaNervura("Teste PavPlus", "teste", "bidirecional", 0.25, 0.61, 0.485, 0.455, 0.61, 0.485, 0.455)
UNI = FormaNervura("Teste uni", "teste", "unidirecional", 0.25, 0.61, 0.485, 0.455, 0.0, 0.0, 0.0)


def _caso(forma=PAVPLUS, angulo=0.0, criterio=None, sem_vao=None, flexao_sem_meio_vazio=None):
    proj, ed, _p1, _p2, v1 = _portico_simples()
    laje = el.Laje("L1", tipo="Nervurada", contorno=[(0.0, 0.0), (5.0, 0.0), (5.0, 3.0), (0.0, 3.0)],
                   espessura=0.35, nervura=el.NervuraLaje(forma, 0.10, angulo, 0.0))
    ed.pavimentos[1].lajes.append(laje)
    if criterio is not None:
        proj.criterios.append(Criterio("portico_mesa_nervura_meio_vazio", criterio, "edifício", ed.id))
    if sem_vao is not None:
        proj.criterios.append(Criterio("portico_mesa_nervurada_sem_vao", sem_vao, "edifício", ed.id))
    if flexao_sem_meio_vazio is not None:
        proj.criterios.append(Criterio("portico_mesa_flexao_sem_meio_vazio", flexao_sem_meio_vazio, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    return _secao(s, bv)


def test_mesa_ao_lado_da_pavplus_e_metade_do_vao_livre_entre_nervuras():
    sec = _caso()
    dims = dict(sec.dimensoes)
    assert sec.forma == "T"
    assert sorted((dims["b_esq"], dims["b_dir"])) == pytest.approx([0.0, 0.235])
    zc = (0.075 * 0.25 + 0.0235 * 0.05) / 0.0985
    assert zc == pytest.approx(0.2022843, abs=1e-7)
    iy = 0.15 * 0.5 ** 3 / 12 + 0.075 * (0.25 - zc) ** 2 + 0.235 * 0.10 ** 3 / 12 + 0.0235 * (zc - 0.05) ** 2
    assert sec.area == pytest.approx(0.0985, rel=1e-12)
    assert sec.iy == pytest.approx(iy, rel=1e-9)


def test_sem_nervura_paralela_a_viga_fica_o_decimo_do_vao():
    dims = dict(_caso(UNI, angulo=90.0).dimensoes)
    assert sorted((dims["b_esq"], dims["b_dir"])) == pytest.approx([0.0, 0.50])


def test_criterio_desligado_volta_ao_decimo_do_vao():
    dims = dict(_caso(criterio=0.0).dimensoes)
    assert sorted((dims["b_esq"], dims["b_dir"])) == pytest.approx([0.0, 0.50])


@pytest.mark.parametrize("sem_vao, b", [(None, 0.675), (0.0, 0.50)])
def test_mesa_da_nervurada_nao_se_reduz_no_vao_curto(sem_vao, b):
    """D-3910 (FOR0001.POR da OBRA-6, TQS V25: V107, V111, V112, V204, V207 e V209, vãos de 1,2 a 2,2 m, 0,1·a de 0,12 a 0,17 m e bf de
    0,235 por lado, o meio vazio). Aqui, meio vazio de 0,5·(1,40 + 1,30)/2 = 0,675 m contra 0,1·a = 0,50 m."""
    larga = FormaNervura("Teste larga", "teste", "bidirecional", 0.25, 1.60, 1.40, 1.30, 1.60, 1.40, 1.30)
    dims = dict(_caso(larga, sem_vao=sem_vao).dimensoes)
    assert sorted((dims["b_esq"], dims["b_dir"])) == pytest.approx([0.0, b])


@pytest.mark.parametrize("sem_vao", [1.0, 0.0])
def test_mesa_da_flexao_nao_passa_do_decimo_do_vao(sem_vao):
    """D-3910: a mesa maior é só da rigidez. No dimensionamento a aba não passa de 0,1·a = 0,50 m (NBR 6118, 14.6.2.2), nem de meio vazio
    = 0,675 m com `portico_mesa_flexao_sem_meio_vazio` em 0: vale a menor, 0,50 m."""
    larga = FormaNervura("Teste larga", "teste", "bidirecional", 0.25, 1.60, 1.40, 1.30, 1.60, 1.40, 1.30)
    dims = dict(_caso(larga, sem_vao=sem_vao, flexao_sem_meio_vazio=0.0).dimensoes)
    assert max(dims.get("b_esq_flexao", dims["b_esq"]), dims.get("b_dir_flexao", dims["b_dir"])) == pytest.approx(0.50)
