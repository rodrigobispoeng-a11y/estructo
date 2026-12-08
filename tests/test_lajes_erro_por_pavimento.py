"""Plantas de lajes com erro num pavimento (08/12/2026, BOTANIQUE da emissão em lote): «faixa com comprimento precisa
de 2 barras ou mais» num ferro de uma barra derrubava as plantas de lajes da obra inteira. Agora o ferro de uma barra
desenha o ponto dela, e o erro de um pavimento fica só nele (aviso), como vigas (#1111) e pilares."""
from __future__ import annotations

import pytest

from estructo.aplicacoes import laje_desenho as ld
from estructo.desenho import ferro_desenho as fd

from test_fatia_laje_trelicada import _duas


def test_ferro_de_uma_barra_com_faixa_comprida_desenha_o_ponto():
    # BOTANIQUE 12-RESERVATÓRIO: 1 barra com faixa de 15 cm; na planta de lajes a faixa vira o ponto da barra
    from estructo.desenho import documento as dd
    f = fd.Ferro(pontos=[[0.0, 0.0], [1.0, 0.0]], bitola=8.0, faixa=[[0.5, 14.628], [0.5, 14.777], 0.15, 1])
    with pytest.raises(ValueError):           # fora da planta de lajes continua recusada (editor: «precisa de 2»)
        fd.faixa_de(f)
    ld._faixa_de_uma_barra_no_ponto([dd.ObjetoDesenho(220, ferro=f)])
    fx = fd.faixa_de(f)
    assert fx.quantidade == 1 and fx.inicio == fx.fim == (0.5, 14.628)


def test_erro_no_desenho_do_pavimento_vira_aviso(monkeypatch):
    # antes a exceção saía de `documentos` e o detalhador de lajes inteiro caía («detalhamento não gerado»)
    proj, ed, tipo = _duas()
    assert ld.documentos(proj, ed, {})[0]                        # sem a falha, o pavimento sai

    def falha(*a, **k):
        raise ValueError("faixa com comprimento precisa de 2 barras ou mais")
    monkeypatch.setattr(ld, "documento", falha)
    docs, avisos = ld.documentos(proj, ed, {})
    assert docs == []
    assert any(a.startswith("Tipo: plantas de lajes não geradas (faixa com comprimento") for a in avisos)


def test_contorno_com_ruido_de_decimo_de_milimetro_e_retangulo():
    # OBRA-2 02-COBERTURA L101 (treliçada importada do TQS): o lado x1 tem 21,1167 e 21,1168, mais vértices colineares
    # onde as vigas chegam; antes, «só a laje retangular alinhada aos eixos entra nesta versão»
    from estructo.lajes import painel as pn
    from test_grelha_trelicada_s5a import _caso
    proj, ed, cob, laje = _caso(lx=4.0, ly=3.0)
    laje.contorno = [(0.0, 0.0), (1.3, 0.0), (4.0, 0.0), (4.0, 1.9), (4.0001, 2.4), (4.0001, 3.0), (1.3, 3.0),
                     (0.0, 3.0), (0.0, 2.2)]
    p = pn.painel(ed, cob, laje, lambda v: 0.03)
    assert (p.x0, p.y0, p.y1) == (0.0, 0.0, 3.0) and p.x1 == pytest.approx(4.00005)
    assert {a.viga for a in p.apoios.values()} == {"V1", "V2", "V3", "V4"}
    # o degrau de verdade (5 cm) continua fora do escopo do retângulo
    laje.contorno = [(0.0, 0.0), (4.0, 0.0), (4.0, 1.5), (3.95, 1.5), (3.95, 3.0), (0.0, 3.0)]
    with pytest.raises(pn.ErroPainel):
        pn.painel(ed, cob, laje, lambda v: 0.03)
