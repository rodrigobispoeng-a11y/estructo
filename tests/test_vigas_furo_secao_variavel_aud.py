"""AUD (revisão do código, 24/12/2026): o furo da viga de seção variável (D-411, D-798) usa a seção do trecho em que cai.

Caso `_caso_portico(0,20)` da D-798: a V1 tem 20/50 no primeiro trecho e 20/30 no segundo, este com o topo 20 cm abaixo
(fundo alinhado). Furo de 10 × 10 cm no segundo trecho, pela Base, a 10 cm do fundo. À mão:
- topo do furo a 30 − 10 − 10 = 10 cm do topo do trecho (com a altura da viga, 50 cm, dava 30 cm: fora do concreto);
- banzos de cima e de baixo de 10 cm, e as mesmas contas de uma viga inteira de 20/30 com os mesmos esforços;
- na elevação (topo mais alto em y = 0,50), topo do trecho em 0,30 e furo de y = 0,10 a y = 0,20."""
from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

import pytest

from estructo.aplicacoes.viga_desenho import furo_do_retangulo, retangulo_do_furo
from estructo.modelo import elementos as el
from estructo.vigas import dimensionamento as dm
from estructo.vigas import entrada as en
from estructo.vigas.entrada import FuroNaViga
from estructo.vigas.esforcos import DIGITADO, EsforcoViga

from tests.test_d798_desnivel_por_trecho import _caso_portico
from tests.test_vigas_v6_armacao import _biapoiada, _par, _viga


def _com_furo(altura=0.10):
    _proj, ed, ter, v = _caso_portico(0.20)
    s = next(t[0] for t in el.trechos_ao_longo(v) if abs(t[2] - 0.30) < 1e-9) + 1.0
    f = el.FuroViga("F1", viga_id=v.id, posicao=s, largura=0.10, altura=altura, referencia="Base", distancia=0.10)
    ter.furos_viga.append(f)
    return ed, ter, v, f


def test_profundidade_pela_altura_do_trecho():
    ed, ter, v, _f = _com_furo()
    [furo] = en.entrada_da_viga(ed, ter.id, v.id).furos
    assert furo.topo == pytest.approx(0.10)


def test_verificacao_igual_a_da_viga_inteira_com_a_secao_do_trecho():
    esf = EsforcoViga("V1", DIGITADO, (_biapoiada(10.0, 5.0),))
    furo = (FuroNaViga("F1", 2.5, 0.20, 0.10, 0.10),)            # 20 cm de largura: não dispensa a verificação
    trecho = replace(_viga([0.0, 5.0]), furos=furo, secoes=((0.0, 0.20, 0.30),))
    inteira = replace(_viga([0.0, 5.0]), b=0.20, h=0.30, furos=furo)
    assert trecho.h == pytest.approx(0.50)
    [a], [b] = (dm.dimensionar_viga(e, esf, _par()).furos for e in (trecho, inteira))
    assert (a.h, a.borda) == pytest.approx((30.0, 10.0)) and not a.dispensa
    assert (a.armadura.hs, a.armadura.hi) == pytest.approx((10.0, 10.0))
    assert a == b


def test_validacao_pela_altura_do_trecho():
    """10 + 25 = 35 cm > 30 cm: sai do trecho, embora caiba nos 50 cm da viga."""
    _ed, _ter, v, f = _com_furo()
    assert not any("sai da altura" in p.mensagem for p in el.validar_furo_viga(f, v, "x"))
    _ed, _ter, v, f = _com_furo(altura=0.25)
    [p] = [p for p in el.validar_furo_viga(f, v, "x") if "sai da altura" in p.mensagem]
    assert "h = 30 cm" in p.mensagem


def test_furo_na_elevacao_do_trecho_rebaixado():
    _ed, _ter, v, f = _com_furo()
    doc = SimpleNamespace(aplicacao={"elevacao_topo": 0.50})
    ret = retangulo_do_furo(doc, v, f)
    assert ret == pytest.approx((f.posicao - 0.05, 0.10, f.posicao + 0.05, 0.20))
    lido = furo_do_retangulo(doc, v, [], ret[:2], ret[2:])
    assert (lido.posicao, lido.altura, lido.distancia) == pytest.approx((f.posicao, 0.10, 0.10))
    with pytest.raises(ValueError, match="altura da viga"):
        furo_do_retangulo(doc, v, [], (f.posicao, 0.35), (f.posicao + 0.1, 0.45))       # acima do topo do trecho
