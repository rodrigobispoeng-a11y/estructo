"""D-2318 (VI.11x, obra-padrão, Piso 2, RELGER e VGESFS do TQS V26): ao lado da laje TRELIÇADA (vigotas a 0,42, vazio
0,33, capa 0,04) a mesa da viga vai até 0,1·a, sem o limite de meio vazio entre as vigotas da D-1965 (V5 vão 1:
BCs 0,90 = 0,15 + 2·0,375, a = 0,75·5,0 = 3,75; com o limite, o lado da treliçada dava 0,5·0,33 = 0,165).
Critério `portico_mesa_trelicada_sem_vazio`, padrão 1. Vale para a mesa da grelha (o pórtico do TQS deixa a
viga ao lado da capa de 0,04 retangular, D-1557/D-2307).

Conta à mão (viga 15 × 50 de 5 m biapoiada do `test_mesa_nervurada_d1056`, a = 5,0, laje só do lado +y, vigotas
paralelas à viga): com o critério, b3 = 0,1·5,0 = 0,50; sem ele, min(0,50; 0,5·(0,33 + 0,33)/2) = 0,165."""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura

from test_portico_espacial import _portico_simples, _secao

VIGOTAS = FormaNervura("Teste treliçada", "teste", "unidirecional", 0.12, 0.42, 0.33, 0.33, 0.0, 0.0, 0.0)


# D-2326: a grelha do TQS deixa a viga ao lado da treliçada retangular; aqui, a regra da mesa da capa (D-2318)
pytestmark = pytest.mark.usefixtures("mesa_trelicada_com_capa_antes_d2326")


def _caso(criterio=None):
    proj, ed, _p1, _p2, v1 = _portico_simples()
    laje = el.Laje("L1", tipo="Treliçada", contorno=[(0.0, 0.0), (5.0, 0.0), (5.0, 3.0), (0.0, 3.0)],
                   espessura=0.16, nervura=el.NervuraLaje(VIGOTAS, 0.04, 0.0, 0.0))
    ed.pavimentos[1].lajes.append(laje)
    # a mesa ao lado da treliçada (capa) só existe com a capa ligada, como a grelha pede ao pórtico (`mesas_do_portico`)
    proj.criterios.append(Criterio("portico_mesa_capa_nervurada", 1.0, "edifício", ed.id))
    if criterio is not None:
        proj.criterios.append(Criterio("portico_mesa_trelicada_sem_vazio", criterio, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    return dict(_secao(s, bv).dimensoes)


def test_trelicada_mesa_ate_o_decimo_do_vao():
    dims = _caso()
    assert sorted((dims["b_esq"], dims["b_dir"])) == pytest.approx([0.0, 0.50])
    assert max(dims["hf_esq"], dims["hf_dir"]) == pytest.approx(0.04)


def test_criterio_desligado_meio_vazio_entre_vigotas():
    dims = _caso(criterio=0.0)
    assert sorted((dims["b_esq"], dims["b_dir"])) == pytest.approx([0.0, 0.165])
