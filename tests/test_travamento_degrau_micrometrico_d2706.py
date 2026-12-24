"""D-2706 (CAL.19, 24/12/2026): blocos da treliçada desalinhados por milésimos de milímetro (laje de obra real, contorno
com 3 a 25 µm de diferença entre as fileiras) não são degraus da faixa de travamento.

Antes, cada diferença virava uma nervura de travamento de alguns µm de largura; duas a menos da precisão dos nós da grelha
(2 mm) caíam nos mesmos nós e as barras saíam com o mesmo id: o equilíbrio do nó falhava (S3-RESIDUO) e a grelha da planta
inteira ficava fora do pórtico.

Oráculos à mão:
- regra pura: as quatro colunas da D-2334 com as faces deslocadas de 0 a 20 µm dão as mesmas três nervuras do desenho exato
  (c = 0,0875 e b = 0,025 duas vezes; c = 0,2125 e b = 0,225), a menos de 0,05 mm;
- estática: a soma das reações da grelha é a carga aplicada, e em todo nó só de laje a soma das forças das barras é zero,
  sejam quantas forem as barras entre os mesmos dois nós.
"""
import dataclasses

import pytest

from estructo.analitico import cargas, grelha
from estructo.lajes import trelicada as tl
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from tests.test_grelha_bordas_s5d5 import FILEIRAS, _trelicada
from tests.test_grelha_pavimento import _de_tipo, _direcao, _gerar, _pontos
from tests.test_travamento_degraus_d2334 import VIGOTAS, _bloco

DESVIOS = (0.0, 4e-6, 11e-6, 20e-6)
CUBETAS = [_bloco(x0 + d, 1.275 - d, y0, y1) for d, (x0, y0, y1) in zip(DESVIOS, (
    (0.325, 0.235, 0.565), (0.075, 0.655, 0.985), (0.10, 4.015, 4.345), (0.10, 4.435, 4.765)))]


@pytest.mark.parametrize("pontas", [False, True])
def test_desvio_de_micrometros_nao_e_degrau(pontas):
    saida = tl.travamentos_dos_enchimentos(CUBETAS, "x", VIGOTAS, 0.05, degraus=True, pontas=pontas)
    esperado = [(0.0875, 0.025, (0.235, 0.61)), (0.0875, 0.025, (3.97, 4.81)), (0.2125, 0.225, (0.235, 0.61))]
    assert len(saida) == len(esperado)
    for (c, b, lim), (c0, b0, lim0) in zip(saida, esperado):
        assert c == pytest.approx(c0, abs=5e-5) and b == pytest.approx(b0, abs=5e-5)
        assert lim == pytest.approx(lim0, abs=5e-5)


def _com_desvios():
    """Blocos de 1,10 (faixa de 0,10 em x = 1,30) com as fileiras deslocadas de 0 a 20 µm."""
    proj, ed, cob, laje = _trelicada()
    n = laje.nervura
    vazios = [el.VazioLaje((x + d, round((a + b) / 2, 6))) for d, (a, b) in zip(DESVIOS, FILEIRAS) for x in (0.70, 1.90)]
    laje.nervura = dataclasses.replace(n, forma=dataclasses.replace(n.forma, comprimento=1.10), vazios=vazios)
    for chave in ("grelha_trelicada_travamento_degraus", "grelha_trelicada_travamento_degrau_ponta"):
        proj.criterios.append(Criterio(chave, 1.0, "edifício", ed.id))
    return proj, ed, cob


def _carregada(modelo):
    proj, ed, cob = modelo
    s = cargas.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
    assert s.erros == []
    return s


def _equilibrio(s):
    ids = [b.id for b in s.barras]
    assert len(ids) == len(set(ids))
    r = grelha.resolvido(s, "PP")
    soma = {}
    for b in s.barras:
        for no, fz in ((b.no_i, r.esforcos[b.id][2]), (b.no_j, r.esforcos[b.id][8])):
            soma[no] = soma.get(no, 0.0) + fz                                    # laje horizontal: z local = z global
    de_viga = {n for b in s.barras if b.tipo != "grelha_laje" for n in (b.no_i, b.no_j)}
    apoiados = {v.no for v in s.vinculos}
    livres = set(soma) - de_viga - apoiados
    assert livres and max(abs(soma[n]) for n in livres) < 1e-6


def test_grelha_com_blocos_desalinhados_tem_um_travamento_so():
    s = _carregada(_com_desvios())
    linhas = {round(_pontos(s, b)[0][0], 3) for b in _de_tipo(s, "grelha_laje") if _direcao(s, b) == "y"
              and 1.2 < _pontos(s, b)[0][0] < 1.4}
    assert linhas == {1.3}
    larguras = [dict(x.dimensoes)["b"] for x in s.secoes if x.forma == "Retangular"]
    assert min(larguras) > 2e-3
    _equilibrio(s)


def test_duas_barras_entre_os_mesmos_nos_guardam_os_esforcos_das_duas(monkeypatch):
    """Defesa: linhas a menos da precisão dos nós, de qualquer origem, dão duas barras com ids próprios."""
    monkeypatch.setattr(tl, "travamentos_dos_enchimentos",
                        lambda *a, **k: [(1.30, 0.06, None), (1.3005, 0.04, None)])
    s = _carregada(_com_desvios())
    pares = [tuple(sorted((b.no_i, b.no_j))) for b in s.barras]
    assert len(pares) > len(set(pares))
    _equilibrio(s)
