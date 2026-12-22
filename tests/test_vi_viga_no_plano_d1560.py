"""D-1560: no Modelo VI o eixo da viga fica no plano do piso (sem excentricidade vertical), como no pórtico do TQS.

Caso: o da IP.2/VI.2a (`test_pilar_nasce_laje_ip2._caso`): quadrado 6 × 6 m, vigas de borda 20/50 e a laje L1 no Piso 1.

Oráculos:
1. Geometria do pórtico do TQS (medida, não o código): no FOR0001.POR da OBRA-10 (Modelo VI), das 329 barras com
   offset rígido nenhuma tem componente vertical nas pontas (oz = 0); as vigas ficam com os nós na cota do piso. Logo,
   no VI, nenhum offset de viga do Estructo tem componente vertical (o modelo_vi não precisa ligar a laje à viga por
   offset, «vi_laje_viga»), e a ligação ao pilar só tem a parte horizontal (trecho rígido até a face).
2. No Modelo IV nada muda: o eixo continua no centroide da seção, h/2 = 0,25 m abaixo do topo da viga 20/50 sem mesa
   (a mesa da L1 baixa o centroide; com `portico_secao_t` = 0 é a seção retangular).
3. Equilíbrio (Beer e Johnston, *Estática*, 9.ª ed., 4.1): com o eixo no plano, Σ reações = − Σ cargas no VI.
"""
import numpy as np
import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import modelo_vi, portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio
from test_pilar_nasce_laje_ip2 import _caso
from test_modelo_vi_montagem import _com_cargas, _no_em


def _offsets_das_vigas(s, piso):
    ids = {v.id for v in piso.vigas}
    off = {o.id: o for o in s.offsets}
    usados = []
    for b in s.barras:
        if b.tipo == "portico" and b.origem and b.origem[0].elemento_id in ids:
            usados += [off[i] for i in (b.offset_i, b.offset_j) if i]
    return usados


def test_vi_viga_no_plano_do_piso_sem_offset_vertical():
    proj, ed, piso, _cob, _p3 = _caso()
    ed.modelo_estrutural = "VI"
    s = portico.gerar(proj, ed)
    vi = modelo_vi.incorporar_lajes(proj, ed, s)
    assert vi.erros == []
    offs = _offsets_das_vigas(vi, piso)
    assert all(abs(o.vetor[2]) < 1e-9 for o in offs)
    assert not any(o.motivo == "vi_laje_viga" for o in vi.offsets)
    # as barras da viga têm os nós na cota do piso
    ids = {v.id for v in piso.vigas}
    for b in vi.barras:
        if b.tipo == "portico" and b.origem[0].elemento_id in ids:
            assert vi.no(b.no_i).z == pytest.approx(3.0) and vi.no(b.no_j).z == pytest.approx(3.0)


def test_iv_viga_continua_no_centroide():
    """Desde a D-1662 o Modelo IV também usa o plano do piso por padrão; o centroide fica no critério
    `portico_viga_no_plano_do_piso` = 0, que este teste confere."""
    proj, ed, piso, _cob, _p3 = _caso()
    proj.criterios.append(Criterio("portico_secao_t", 0.0, "edifício", ed.id))
    proj.criterios.append(Criterio("portico_viga_no_plano_do_piso", 0.0, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    offs = [o for o in _offsets_das_vigas(s, piso) if o.motivo == "ligacao_viga_pilar"]
    assert offs
    assert all(o.vetor[2] == pytest.approx(-0.25) for o in offs)


def test_vi_equilibrio_com_o_eixo_no_plano():
    proj, ed, _piso, _cob, _p3 = _caso()
    ed.modelo_estrutural = "VI"
    vi = modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed))
    meio = min((n for n in vi.nos if abs(n.y) < 1e-6 and abs(n.z - 3.0) < 1e-6 and 0.5 < n.x < 5.5),
               key=lambda n: abs(n.x - 3.0)).id                    # nó da laje sobre a viga V1, perto do meio
    canto = _no_em(vi, 0.0, 0.0, 3.0)
    r = ss.resolver_snapshot(_com_cargas(vi, [(meio, (0.0, 0.0, -50.0)), (canto, (4.0, 2.0, 0.0))]), "T")
    soma = np.sum([v[:3] for v in r.reacoes.values()], axis=0)
    assert soma == pytest.approx([-4.0, -2.0, 50.0], abs=1e-6)
    assert r.deslocamentos[meio][2] < 0.0
    assert isinstance(vi, ct.AnalysisSnapshot)
