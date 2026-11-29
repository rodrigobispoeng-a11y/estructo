"""Avisos ENC- da Central (P.13, contrato em docs/interface/CENTRAL-AVISOS.md) para os enchimentos.

Oráculo à mão: laje 5,0 × 4,0 com a T80 (pegada 0,70 × 0,70), afastamento 0,10: 24 cubetas nos centros x = 0,5 + 0,8·i
(i = 0…5) e y = 0,8 + 0,8·j (j = 0…3), como em `test_enchimentos_lajes.test_retangulo_centralizado`.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo import avisos as av
from estructo.modelo import comandos as cm
from estructo.modelo import enchimentos as en
from tests.test_enchimentos_lajes import ITEM, _projeto


def _laje():
    projeto, ed, laje = _projeto()
    cm.Historico(projeto).executar(en.distribuir_nas_lajes(ed, [laje.id], ITEM, 0.05, 0.0,
                                                           en.CriteriosDistribuicao(0.10)))
    return projeto, ed, laje


def _indice(laje, x, y):
    return next(k for k, v in enumerate(laje.nervura.vazios) if v.centro == pytest.approx((x, y)))


def _codigos(avisos):
    return sorted((a.codigo, a.elemento_id) for a in avisos)


def test_distribuicao_limpa_nao_tem_aviso():
    projeto, ed, laje = _laje()
    assert en.avisos_de_enchimentos(projeto, ed, None) == []


def test_fora_da_laje_sobreposta_e_corte_pequeno():
    projeto, ed, laje = _laje()
    vz = laje.nervura.vazios
    k0, k1, k2 = _indice(laje, 0.5, 0.8), _indice(laje, 1.3, 0.8), _indice(laje, 2.1, 0.8)
    vz[k0] = replace(vz[k0], centro=(0.2, 0.8))         # x de −0,15 a 0,55: 0,15 · 0,70 = 0,105 m² fora → ENC-02
    vz[k1] = replace(vz[k1], centro=(2.0, 0.8))         # x de 1,65 a 2,35 sobre a de 2,1 (1,75 a 2,45) → ENC-03 nas duas
    k3 = _indice(laje, 2.9, 1.6)
    vz[k3] = replace(vz[k3], medida_x=0.08)             # 8 cm < recorte mínimo de 10 cm → ENC-04 (aviso)
    avisos = en.avisos_de_enchimentos(projeto, ed, None)
    ids = [en.id_da_cubeta(laje.id, k) for k in (k0, k1, k2, k3)]
    assert _codigos(avisos) == sorted([("ENC-02", ids[0]), ("ENC-03", ids[1]), ("ENC-03", ids[2]),
                                       ("ENC-04", ids[3])])
    g = {a.codigo: a.gravidade for a in avisos}
    assert g == {"ENC-02": av.ERRO, "ENC-03": av.ERRO, "ENC-04": av.AVISO}
    a4 = next(a for a in avisos if a.codigo == "ENC-04")
    assert "8 cm" in a4.mensagem and "10 cm" in a4.mensagem and a4.origem == "enchimentos"
    assert a4.ponto == pytest.approx((2.9, 1.6)) and a4.pavimento_id
    assert not av.bloqueia_processamento(avisos)        # erro de enchimento não é erro grave


def test_faixa_da_abertura_e_laje_sem_enchimentos():
    # furo 2,0–2,2 × 2,0–2,1; faixa de 0,20 → x 1,8–2,4, y 1,8–2,3: pegam as cubetas de centro (2,1; 1,6) (y até
    # 1,95) e (2,1; 2,4) (y de 2,05). A segunda ainda entra 0,2 · 0,05 = 0,01 m² no furo → ENC-02 também
    projeto, ed, laje = _laje()
    laje.furos = [[(2.0, 2.0), (2.2, 2.0), (2.2, 2.1), (2.0, 2.1)]]
    avisos = en.avisos_de_enchimentos(projeto, ed, None)
    a, b = en.id_da_cubeta(laje.id, _indice(laje, 2.1, 1.6)), en.id_da_cubeta(laje.id, _indice(laje, 2.1, 2.4))
    assert _codigos(avisos) == sorted([("ENC-01", a), ("ENC-01", b), ("ENC-02", b)])
    assert "faixa maciça de 20 cm" in next(x for x in avisos if x.codigo == "ENC-01").mensagem
    laje.furos = []
    laje.nervura.vazios = []
    avisos = en.avisos_de_enchimentos(projeto, ed, None)
    assert _codigos(avisos) == [("ENC-05", laje.id)] and avisos[0].gravidade == av.AVISO
    assert all(av.Aviso.de_dicionario(x.para_dicionario()) == x for x in avisos)


def test_vazio_continuo_da_unidirecional_nao_e_peca():
    """T.1b (Guilherme-Anna importado do TQS): nervurada unidirecional com a fôrma sem comprimento de bloco tem o vazio
    contínuo entre as nervuras (D-521); ele não é peça para os ENC-02/03 (antes, o Clipper travava a Central)."""
    from estructo.modelo import elementos as el
    from estructo.modelo.formas_nervura import FormaNervura
    projeto, ed, laje = _projeto()
    forma = FormaNervura("LDF L1", "TQS (LDF)", "unidirecional", 0.12, 0.42, 0.30, 0.33)
    laje.tipo = "Nervurada"
    laje.nervura = el.NervuraLaje(forma, 0.04, 0.0, 0.0, [el.VazioLaje((1.0, 1.0), 0.0, 0.0),
                                                          el.VazioLaje((1.0, 1.42), 0.0, 0.0)])
    assert en.avisos_de_enchimentos(projeto, ed, None) == []
