"""VI.10b3h (D-1856, OBRA-8): laje que encosta na viga com o topo abaixo do topo dela não dá mesa no pórtico, como o TQS.

Oráculo: VIGAS/RELGER.LST do TQS da OBRA-8 (rodada de 11/11/2026; números só na pasta privada). As vigas cujas lajes
maciças ao lado têm o topo fora do topo da viga, com desnível menor que a espessura, saem com «BCs= 0.00 … Esp.LS= 0.00»
(sem mesa): V303, V307, V327 e V330 do 04-TIPO_02 (L301–L304 de 15 cm rebaixadas 10 cm, vigas sem DFS) e V230 a V233 do
03-TIPO_01 (lajes de 12 cm a 10 cm): 8 de 8. A V306, com DFS 10 igual ao rebaixo das mesmas lajes, sai com BCs 0,41 e
Esp.LS 0,15. No FOR0001.POR a V327 é retangular 14/50 (I2 = 0,4·0,14·0,5³/12 = 0,583·10⁻³ m⁴). O Estructo punha a mesa
de 15 cm no topo da viga, como se a laje fosse rente.

Caso: o da D-1056 (viga 15 × 50 de 5 m entre dois pilares, laje do lado +y até y = 3), com laje maciça de 12 cm.
- Laje rente (rebaixo 0): mesa de b3 = min(0,1·5,0; 2,925) = 0,50 × 0,12 (T).
- Laje rebaixada 0,05 (< 0,12): retangular 0,15 × 0,50, com o aviso D-1856; com o critério
  `portico_mesa_laje_com_desnivel` = 1, a mesa volta (T).
- Viga com DFS 0,05 e laje rebaixada 0,05 (topos iguais): T.
"""
from estructo.analitico import portico
from estructo.modelo import Criterio
from estructo.modelo import elementos as el

from test_portico_espacial import _portico_simples, _secao


def _gerar(rebaixo: float, dfs: float = 0.0, criterio: float | None = None):
    proj, ed, _p1, _p2, v1 = _portico_simples()
    v1.dfs = dfs
    ed.pavimentos[1].lajes.append(el.Laje("L1", tipo="Maciça", contorno=[(0.0, 0.0), (5.0, 0.0), (5.0, 3.0), (0.0, 3.0)],
                                          espessura=0.12, rebaixo=rebaixo))
    if criterio is not None:
        proj.criterios.append(Criterio("portico_mesa_laje_com_desnivel", criterio, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    assert s.erros == []
    (bv,) = s.barras_de(v1.id)
    return s, _secao(s, bv)


def test_laje_rente_da_mesa():
    _s, sec = _gerar(0.0)
    assert sec.forma == "T"
    assert max(dict(sec.dimensoes)["b_esq"], dict(sec.dimensoes)["b_dir"]) == 0.5


def test_laje_rebaixada_menos_que_a_espessura_fica_retangular_como_o_tqs():
    s, sec = _gerar(0.05)
    assert sec.forma != "T"
    assert abs(sec.iy - 0.15 * 0.5 ** 3 / 12) < 1e-12
    assert any(d.codigo == "K2-MESA-DESNIVEL" and "D-1856" in d.mensagem for d in s.diagnosticos)


def test_criterio_ligado_volta_a_mesa_no_topo():
    _s, sec = _gerar(0.05, criterio=1.0)
    assert sec.forma == "T"


def test_viga_e_laje_com_o_mesmo_desnivel_tem_mesa():
    _s, sec = _gerar(0.05, dfs=0.05)
    assert sec.forma == "T"
