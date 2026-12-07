"""VI.10d7 (07/12/2026, desempenho dos pilares-parede da OBRA-4): a prévia das faixas da 15.9.3 (`FiltroFaixas.previa`)
e o teto de entradas da memória dividida das seções (`integracao._POR_CONTEUDO_ENTRADAS_MAX`).

Otimizações sem cálculo novo. Oráculos:
- a busca SEM a prévia (o caminho de antes, com `previa` desligada): a mesma armadura, o mesmo resultado inteiro e os
  mesmos arranjos recusados; só o motivo de alguns recusados troca para o da faixa (decisão do Eng. Rodrigo, cartão de
  07/12/2026, D-1267);
- `pilar_parede.verificar_faixas` aplicada a cada arranjo que a prévia recusou: a prévia nunca recusa um arranjo que as
  faixas aceitariam;
- a conta numa seção sem memória dividida, bit a bit (como no `test_secao_conteudo_iuf16`).
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.concreto.secao import elu
from estructo.concreto.secao import integracao as ig
from estructo.pilares import arranjos as ar
from estructo.pilares import dimensionamento as dm
from estructo.pilares import pilar_parede as pp
from tests.test_pilar_dimensionamento_modelo import _esforcos, _modelo


def _rodar(monkeypatch, com_previa: bool):
    """Pilar-parede 100 × 19 cm (o do `test_pilar_parede_do_modelo_verifica_as_faixas`) com Nd = 2500 e My = 300 kN·m:
    a faixa 2 (a mais comprimida) recusa dezenas de arranjos que passam nas seções do lance."""
    ar._AVALIADOS.clear()
    ig._POR_CONTEUDO.clear()
    pp._FALHAS.clear()
    chamadas = {"secoes": 0}
    original = ar._primeira_falha_de_secao

    def contar(*a, **k):
        chamadas["secoes"] += 1
        return original(*a, **k)
    monkeypatch.setattr(ar, "_primeira_falha_de_secao", contar)
    if not com_previa:
        monkeypatch.setattr(dm.FiltroFaixas, "previa", lambda self, secao: None)
    recusas_previa = []
    if com_previa:
        previa = dm.FiltroFaixas.previa

        def registrar(self, secao):
            m = previa(self, secao)
            if m is not None:
                recusas_previa.append((self, secao, m))
            return m
        monkeypatch.setattr(dm.FiltroFaixas, "previa", registrar)
    ed, p, fund = _modelo(b=1.00, h=0.19)
    p.cobrimento = 0.03
    r = dm.dimensionar_pilares(ed, _esforcos(p.id, fund.id, n=2500.0, my=300.0))[(p.id, fund.id)]
    monkeypatch.undo()
    return r, chamadas["secoes"], recusas_previa


def test_previa_da_faixa_mesma_armadura_e_menos_verificacoes(monkeypatch):
    antes, sec_antes, _ = _rodar(monkeypatch, com_previa=False)
    depois, sec_depois, recusas = _rodar(monkeypatch, com_previa=True)
    assert antes.ok and depois.ok
    # o resultado inteiro, tirando a lista de recusados, é o mesmo (armadura, seções verificadas, estribo, faixas)
    assert repr(replace(depois, escolha=replace(depois.escolha, recusados=()))) == \
        repr(replace(antes, escolha=replace(antes.escolha, recusados=())))
    # os mesmos arranjos recusados, na mesma ordem; o motivo só muda para o de uma faixa
    assert [a for a, _m in depois.escolha.recusados] == [a for a, _m in antes.escolha.recusados]
    trocados = [(ma, md) for (_a, ma), (_b, md) in zip(antes.escolha.recusados, depois.escolha.recusados) if ma != md]
    assert trocados and all(md.startswith("pilar-parede: faixa ") and md.endswith("; 15.9.3)") for _ma, md in trocados)
    assert len(recusas) >= 10
    assert sec_depois < sec_antes - 10           # cada recusa da prévia é uma verificação das seções a menos


def test_previa_nunca_recusa_o_que_as_faixas_aceitam(monkeypatch):
    _r, _n, recusas = _rodar(monkeypatch, com_previa=True)
    assert recusas
    for filtro, secao, motivo in recusas:
        assert pp.verificar_faixas(filtro.laminas, filtro._barras(secao), filtro.demandas, filtro.concreto) is not None
        assert "não resiste a Ni" in motivo


def test_previa_sem_recusa_anterior_nao_testa_nada():
    filtro = dm.FiltroFaixas([], (), None, 0.0)
    assert filtro.ultima is None and filtro.previa(object()) is None


def test_teto_de_entradas_da_memoria_dividida_mesmos_valores(monkeypatch):
    """Com o teto baixo a memória dividida esvazia ao montar a seção seguinte; os valores são os da seção sem memória
    dividida, bit a bit."""
    from estructo.concreto.secao.geometria import Barra, SecaoConcreto
    from estructo.concreto.secao.materiais import Aco, Concreto

    def secao(phi):
        return SecaoConcreto.retangular(Concreto(fck=30.0), 0.35, 0.60,
                                        [Barra(x, y, phi, Aco()) for x in (-0.13, 0.13) for y in (-0.23, 0.23)])
    pontos = [(float(th), t) for th in np.linspace(0.0, 2 * math.pi, 7) for t in (0.4, 1.7, 2.9)]
    ig._POR_CONTEUDO.clear()
    oraculo = {pt: elu._ruina(secao(16.0), *pt) for pt in pontos}
    ig._POR_CONTEUDO.clear()
    monkeypatch.setattr(ig, "_POR_CONTEUDO_ENTRADAS_MAX", 5)
    a = secao(16.0)
    for pt in pontos:
        elu._ruina(a, *pt)
    assert ig._entradas_guardadas() > 5
    ig.memoria(secao(20.0))                      # seção nova: passou do teto, a memória dividida recomeça
    assert len(ig._POR_CONTEUDO) == 1
    b = secao(16.0)
    assert ig.memoria(b) is not ig.memoria(a)
    for pt, v in oraculo.items():
        assert elu._ruina(b, *pt) == v
    ig._POR_CONTEUDO.clear()


@pytest.fixture(autouse=True)
def _limpo():
    yield
    ar._AVALIADOS.clear()
    ig._POR_CONTEUDO.clear()
    pp._FALHAS.clear()


def test_arranjo_que_passou_guarda_os_aproveitamentos(monkeypatch):
    """VI.10d7: a mesma busca outra vez (o lance refeito pela uniformização volta ao mesmo arranjo) não verifica de
    novo as seções do arranjo que passou: usa os aproveitamentos guardados. Oráculo: a busca sem nada guardado, com o
    mesmo resultado inteiro (repr) e os mesmos aproveitamentos, bit a bit."""
    from test_pilar_arranjos import esf, lance

    from estructo.pilares.obliqua import METODO_CURVATURA
    e = esf("C1", 900.0, 30.0, 8.0, -20.0, 6.0) + esf("C2", 700.0, 10.0, 25.0, -8.0, -18.0)
    kw = dict(metodo=METODO_CURVATURA, n_pontos_envoltoria=8, envoltoria_circunscrita=True,
              torcao={"C1": (1.0e-4, (0.12, 0.42))})
    ar._AVALIADOS.clear()
    ig._POR_CONTEUDO.clear()
    oraculo = ar.menor_arranjo(lance(), e, 0.0, **kw)
    ig._POR_CONTEUDO.clear()
    contas = []
    original = ar._primeira_falha_de_secao
    monkeypatch.setattr(ar, "_primeira_falha_de_secao", lambda *a, **k: contas.append(1) or original(*a, **k))
    de_novo = ar.menor_arranjo(lance(), e, 0.0, **kw)
    assert contas == []
    assert repr(de_novo) == repr(oraculo)
    assert [v.aproveitamento for v in de_novo.resultado.verificadas] == \
        [v.aproveitamento for v in oraculo.resultado.verificadas]
