"""PG.18 (29/11/2026, «reduzir o tempo de processamento»; medição da ponte no edifício de teste sem vento: pilares
1055 s de 1252 s): a busca do arranjo do pilar retangular para na primeira seção que não passa, sem calcular os
aproveitamentos seguintes do mesmo N. Oráculo: a conta de antes (a lista inteira de `aproveitamentos_n_constante` e a
primeira falha nela), escrita no próprio teste; nenhum valor muda."""
import math

from estructo.concreto.secao import elu
from estructo.concreto.secao.geometria import Barra, SecaoConcreto
from estructo.concreto.secao.materiais import Concreto
from estructo.pilares import arranjos as ar
from estructo.pilares.secoes_lance import SecaoLance


def _secao(phi=12.5):
    pts = [(-0.08, -0.21), (0.08, -0.21), (-0.08, 0.21), (0.08, 0.21), (-0.08, 0.0), (0.08, 0.0)]
    return SecaoConcreto.retangular(Concreto(30.0), 0.20, 0.50, [Barra(x, y, phi) for x, y in pts])


def _momentos():
    # envoltória mínima (direções de 15 em 15°) e alguns momentos maiores; zero e direções repetidas
    ms = [(0.0, 0.0)]
    for k in range(24):
        a = 2 * math.pi * k / 24
        ms.append((30.0 * math.sin(a), 15.0 * math.cos(a)))
    ms += [(60.0, 5.0), (-80.0, 20.0), (10.0, 70.0), (300.0, 0.0), (60.0, 5.0)]
    return ms


def test_aproveitamentos_em_ordem_iguais_aos_da_lista():
    for n in (-200.0, 300.0, 1200.0, 2600.0, 9000.0):            # dentro e fora dos limites de N
        sec = _secao()
        lista = elu.aproveitamentos_n_constante(sec, n, _momentos())
        assert list(elu.aproveitamentos_em_ordem(_secao(), n, _momentos())) == lista


def _primeira_falha_de_antes(secao, secoes):
    """A conta de antes do PG.18: todos os aproveitamentos de cada N e a primeira falha na ordem das seções."""
    grupos = {}
    for s in secoes:
        grupos.setdefault(s.n, []).append(s)
    for n, ss in grupos.items():
        for s, u in zip(ss, elu.aproveitamentos_n_constante(secao, n, [(s.mx, s.my) for s in ss])):
            if u > 1.0 + 1e-9:
                return s, u
    return None


def test_primeira_falha_igual_a_de_antes_e_para_nela(monkeypatch):
    todas = [SecaoLance("C1", "topo", n, mx, my, "teste") for n in (800.0, 1500.0) for mx, my in _momentos()]
    leves = [s for s in todas if math.hypot(s.mx, s.my) <= 35.0]       # só a envoltória mínima: passa
    for phi, secoes in ((10.0, todas), (16.0, todas), (25.0, todas), (16.0, leves)):
        oraculo = _primeira_falha_de_antes(_secao(phi), secoes)
        assert (oraculo is None) == (secoes is leves)                 # os dois ramos: passa e falha
        calculados = []
        em_ordem = elu.aproveitamentos_em_ordem

        def conta(*a, **k):
            for u in em_ordem(*a, **k):
                calculados.append(u)
                yield u
        monkeypatch.setattr(elu, "aproveitamentos_em_ordem", conta)
        memo = {}
        razao = ar._primeira_falha_de_secao(_secao(phi), secoes, memo)
        monkeypatch.setattr(elu, "aproveitamentos_em_ordem", em_ordem)
        if oraculo is None:
            assert razao is None and len(calculados) == len(secoes)
            assert [memo[id(s)] for s in secoes] == [
                u for n in (800.0, 1500.0) for u in elu.aproveitamentos_n_constante(
                    _secao(phi), n, [(s.mx, s.my) for s in secoes if s.n == n])]
        else:
            s, u = oraculo
            assert razao is not None and f"{u:.3f}".replace(".", ",") in razao
            assert len(calculados) == secoes.index(s) + 1          # parou na seção que falhou
