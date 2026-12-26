"""T.10e (D-1018): o estribo do TQS com 1 em 0x114 é fechado com o lado de cima sobreposto.

Oráculo: a tabela de ferros que o TQS emitiu para a OBRA-2 (03-ÁTICO, V202; nada do TQS no repositório), contas à mão:
- V202 N8 estribo ø8 de 19/30 com cobrimento 2: interno 15 × 26; ponta a 135° do Estructo (9.4.6.1) máx(5φ; 5) + 2,5φ =
  5 + 2 = 7 cm; estribo comum ⌈2·(15 + 26) + 2·7⌉ = 96; fechado (lado de cima sobreposto, `EstriboViga.fechado`)
  96 + 15 = 111; tabela do TQS: 115. Diferença 4 cm ≤ 2 × 5φ = 8 cm: confere com ressalva (D-1010).
  Como estribo comum (antes) davam 96 × 115: 19 cm, divergente.
- estribo com 0 em 0x114: continua o comum (96).
"""
from __future__ import annotations

import struct

from test_fatia_viga_grelha import caso
from test_tqs_armadura_vigas import DADOS, _f
from test_tqs_dwg_ferros import _dwg, _ferro

from estructo.tqs.dwg_ferros import ler_dwg_tqs
from estructo.tqs.tabela_ferros import c_do_estribo_aceito
from estructo.vigas import processamento as pr


def _fechado(bloco: bytes) -> bytes:
    b = bytearray(bloco)
    struct.pack_into("<i", b, 0x114, 1)
    return bytes(b)


def test_dwg_le_o_estribo_fechado():
    (n8,) = ler_dwg_tqs(_dwg([_fechado(_ferro(8, 2, 20, 1, 8.0, secao=(19.0, 30.0)))])).ferros
    assert n8.estribo_fechado
    (comum,) = ler_dwg_tqs(_dwg([_ferro(8, 2, 20, 1, 8.0, secao=(19.0, 30.0))])).ferros
    assert not comum.estribo_fechado
    (reto,) = ler_dwg_tqs(_dwg([_fechado(_ferro(1, 0, 2, 1, 10.0, reto=300.0))])).ferros
    assert not reto.estribo_fechado                     # o campo só vale no estribo


def _c_do_n8(fechado: bool) -> int:
    proj, edf, ter, v = caso(q=20.0)
    ferros = [f for f in DADOS["ferros"] if f["tipo"] != "estribo"]
    ferros.append(_f(8, "estribo", 20, 8.0, b=19.0, h=30.0, cobrimento=2.0, fechado=fechado,
                     faixas=[[10.0, 162.0, 8.0]]))
    v.armadura_tqs = {**DADOS, "ferros": ferros}
    vp = pr.processar_pavimento(proj, edf, ter.id, servico=False).vigas[v.id]
    assert vp.ok, vp.erro
    (e,) = [e for e in vp.armacao.estribos]
    assert e.fechado == fechado
    return {p.marca: p for p in vp.armacao.posicoes()}[8].comprimento_cm


def test_estribo_fechado_do_tqs_soma_o_lado_de_cima():
    assert _c_do_n8(False) == 96
    assert _c_do_n8(True) == 111
    assert c_do_estribo_aceito(8.0, 111, 115)
    assert not c_do_estribo_aceito(8.0, 96, 115)
