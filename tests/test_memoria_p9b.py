"""P.9b: estrutura comum da memória de cálculo e o primeiro corte de sapata, alavanca e muro.

Oráculos:
- massa nominal da barra pela NBR 7480: ρ·π·ø²/4 com ρ = 7850 kg/m³; ø12,5 → 7850 · π · 0,0125² / 4 = 0,96334 kg/m;
- sapata S1 2,0 × 3,0 × 0,60 m, c = 5 cm (o mesmo caso de `test_aplicacao_sapata`, comprimentos conferidos lá à mão):
  N1 23 ø12,5 C = 290 cm → 66,70 m → 64,25 kg; N2 15 ø12,5 C = 388 cm → 58,20 m → 56,07 kg; total 120,32 kg;
- situação: a pior entre ATENDE < RESSALVA < PENDENTE < NÃO VERIFICADO < NÃO ATENDE (padrão da família); sem
  verificação, NÃO VERIFICADO; razão = solicitante / resistente (12 / 16 = 0,75).
"""
from __future__ import annotations

import json

import pytest

from estructo import memoria as me
from estructo.aplicacoes import alavanca as av
from estructo.aplicacoes import memorias as mm
from estructo.aplicacoes import muro as am
from estructo.aplicacoes import sapata as sp
from tests.test_aplicacao_alavanca import _dados as _alavanca
from tests.test_aplicacao_sapata import _dados as _sapata
from tests.test_muro_p6c3 import _dados as _muro


def test_situacao_razao_e_resumo():
    v1 = me.Verificacao("Flexão", 12.0, 16.0, "tf·m", "NBR 6118, 17.2", me.ATENDE, "ELU 1")
    v2 = me.Verificacao("Punção", 30.0, 28.0, "tf", "NBR 6118, 19.5", me.NAO_ATENDE, "ELU 2")
    a = me.Memoria("e1", "Sapata S1", "Fundações", secoes=[me.Secao("Verificações", [v1, v2])])
    b = me.Memoria("e2", "Sapata S2", "Fundações")
    assert v1.razao == pytest.approx(0.75) and a.situacao == me.NAO_ATENDE and b.situacao == me.NAO_VERIFICADO
    assert me.pior([me.ATENDE, me.RESSALVA, me.PENDENTE]) == me.PENDENTE
    with pytest.raises(me.MemoriaInvalida):
        me.Verificacao("X", 1.0, 2.0, "tf", "", "OK")
    r = me.resumo([a, b])
    assert r.linhas == [["Sapata S1", "Flexão", "ELU 1", "12,00 tf·m", "16,00 tf·m", "0,75", "ATENDE"],
                        ["Sapata S1", "Punção", "ELU 2", "30,00 tf", "28,00 tf", "1,07", "NÃO ATENDE"],
                        ["Sapata S2", "—", "—", "—", "—", "—", "NÃO VERIFICADO"]]


def test_limpar_e_ida_e_volta():
    assert me.limpar("Hipótese conservadora (D-158): cantos em meia-esquadria ficam para depois.") == \
        "Hipótese conservadora: cantos em meia-esquadria ficam para depois."
    assert me.limpar("P.6c3: barra corrida sem emenda") == "barra corrida sem emenda"
    v = me.Verificacao("Flexão", 12.0, 16.0, "tf·m", "NBR 6118, 17.2", me.ATENDE)
    m = me.Memoria("e1", "Sapata S1", "Fundações", "pav", [me.Secao("A", [me.Paragrafo("x"), v,
                    me.Tabela(["a"], [["1"]])])], ["h"], ["p"])
    volta = me.Memoria.de_dict(json.loads(json.dumps(m.para_dict())))
    assert volta == m


def test_memoria_da_sapata():
    d = _sapata()
    m = mm.memoria_sapata(d, sp.detalhar(d))
    assert (m.elemento, m.categoria, m.situacao) == ("Sapata S1", "Fundações", me.NAO_VERIFICADO)
    assert m.pendencias == [mm.PENDENCIA_DIMENSIONAMENTO]
    aco = next(b for s in m.secoes for b in s.blocos if isinstance(b, me.Tabela))
    assert aco.linhas == [["N1", "12.5", "23", "290", "66,70", "64,25"], ["N2", "12.5", "15", "388", "58,20", "56,07"]]
    assert aco.total[-1] == "120,32"
    dados = dict(next(b for s in m.secoes for b in s.blocos if isinstance(b, me.ChaveValor)).pares)
    assert dados["B × L"] == "2,00 × 3,00 m" and dados["fck"] == me.NAO_INFORMADO      # dado ausente por extenso


def test_memoria_da_alavanca_e_do_muro():
    d = _alavanca()
    pos, avisos = av.detalhar(d)
    m = mm.memoria_alavanca(d, pos, avisos)
    aco = next(b for s in m.secoes for b in s.blocos if isinstance(b, me.Tabela))
    assert len(aco.linhas) == len(pos) and m.situacao == me.NAO_VERIFICADO
    dm = _muro()
    det = am.detalhar_trecho(dm, 10.0)
    m = mm.memoria_trecho_muro(dm, det)
    assert m.categoria == "Muros" and m.pendencias[0] == mm.PENDENCIA_DIMENSIONAMENTO
    aco = next(b for s in m.secoes for b in s.blocos if isinstance(b, me.Tabela))
    massa = sum(p.massa for p in det.posicoes)                     # a massa nominal do próprio motor
    assert float(aco.total[-1].replace(",", ".")) == pytest.approx(massa, abs=0.01)
