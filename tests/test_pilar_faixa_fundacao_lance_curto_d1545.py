"""D-1545 (OBRA-1, 10/12/2026): no lance curto (50 cm, P1 do Térreo), o texto dos estribos do lance desce abaixo do
nível da base; o texto dos estribos dentro da fundação fica abaixo dele, sem encostar («C/15» da fundação sobre o
«4» do lance)."""
from __future__ import annotations

from types import SimpleNamespace

from estructo.aplicacoes import pilar_detalhe as pd


def _extensoes(d):
    """[(texto, y0, y1)] dos textos em pé, em cm de papel."""
    out = []
    for o in d.objetos:
        a = o.anotacao
        if a is not None and getattr(a, "texto", None):
            y = a.pontos[0][1] / d.m
            out.append((a.texto, y, y + pd.largura(a.texto, a.altura_texto / 10.0)))
    return out


def _fundacao(pe_do_lance):
    d = pd._Det(50, 25, pd.ESTILOS[pd.MODELO_PRUMADA])
    arm = SimpleNamespace(estribos_fundacao=3, embutimento_arranque=0.51, grampos_fundacao=False)
    p_est = SimpleNamespace(numero=3, aberto=False)
    la = SimpleNamespace(estribo_mm=6.3)
    pd._faixa_da_fundacao(d, arm, p_est, la, 0.0, 0.0, 50, 0.15, (), pe_do_lance)
    return _extensoes(d)


def test_texto_da_fundacao_abaixo_do_texto_do_lance_curto():
    yb, yt = 0.0, 1.0                                   # 50 cm a 1:50
    pe = pd.pe_do_texto_faixa(yb, yt, 4, 3, 6.3, "15", [])
    assert pe < yb                                      # o «4 ø 6.3» do lance curto desce abaixo da base
    topo = max(y1 for _t, _y0, y1 in _fundacao(pe))
    assert topo <= pe - pd.FOLGA_FAIXA_NIVEL + 1e-9


def test_lance_alto_nao_muda_o_texto_da_fundacao():
    pe = pd.pe_do_texto_faixa(0.0, 7.0, 24, 3, 6.3, "15", [])
    assert pe > 0.0
    assert _fundacao(pe) == _fundacao(None)
