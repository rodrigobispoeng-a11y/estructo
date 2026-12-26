"""Avisos PIL- da Central (P.13, contrato em docs/interface/CENTRAL-AVISOS.md) para os pilares.

Oráculos à mão:
- 13.2.3 (Tabela 13.1): b = 14 cm → γn = 1,95 − 0,05·14 = 1,25; b = 12 cm recusado (< 14 cm);
- classificação do contrato: só a consistência do modelo é erro grave; resultado que não serve é erro (PIL-01 a PIL-04,
  PIL-09; taxa acima da máxima cai no PIL-03); resultado que serve mas pede atenção é aviso (PIL-06 γn > 1).
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from estructo import avisos as av
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo.elementos import LancePilar, Pilar
from estructo.pilares.arranjos import ArranjoRetangular, SemArranjo
from estructo.pilares.avisos import avisos_de_pilares
from estructo.pilares.dimensoes import DimensaoInsuficiente, verificar_dimensoes
from estructo.pilares.secoes_lance import EsbeltezExcessiva


def _modelo(b=0.20, h=0.20):
    pav = Pavimento(nome="Tipo 1")
    p = Pilar(nome="P7", x=3.0, y=4.5, lances=[LancePilar(pav.id, b, h)])
    ed = Edificio(pavimentos=[pav], pilares=[p])
    return Projeto(), ed, p, pav


def _resultado(*, b=0.20, h=0.20, arranjo=None, biela_x=True, biela_y=True, trans_ok=True, pendencias=()):
    """Resultado do pilar com só os campos que a Central lê (a classificação é o que se testa aqui)."""
    arr = arranjo or ArranjoRetangular(2, 2, 10.0)
    ok = biela_x and biela_y and trans_ok and not pendencias
    return SimpleNamespace(
        escolha=SimpleNamespace(arranjo=arr), taxa=0.0, ok=ok, pendencias=list(pendencias),
        cortante_x=SimpleNamespace(ok_biela=biela_x), cortante_y=SimpleNamespace(ok_biela=biela_y),
        transversal=SimpleNamespace(ok=trans_ok), dimensoes=verificar_dimensoes(min(b, h), b * h))


def _cod(avisos):
    return sorted((a.codigo, a.gravidade) for a in avisos)


def test_sem_resultados_nao_ha_aviso():
    projeto, ed, _p, _pav = _modelo()
    assert avisos_de_pilares(projeto, ed, None) == [] and avisos_de_pilares(projeto, ed, {}) == []


def test_resultado_que_atende_sem_aviso():
    projeto, ed, p, pav = _modelo()
    assert avisos_de_pilares(projeto, ed, {(p.id, pav.id): _resultado()}) == []


def test_excecoes_do_dimensionamento_viram_erro():
    projeto, ed, p, pav = _modelo()
    k = (p.id, pav.id)
    casos = {DimensaoInsuficiente("menor dimensão 12,0 cm < 14 cm (13.2.3)"): "PIL-01",
             EsbeltezExcessiva("L1: λ = 210 > 200 com Nd ≥ 0,10·fcd·Ac (15.8.1)"): "PIL-02",
             SemArranjo("nenhum dos 40 arranjos passa"): "PIL-03",
             ValueError("a seção não comporta o cobrimento, o estribo e a barra"): "PIL-09"}
    for exc, codigo in casos.items():
        (a,) = avisos_de_pilares(projeto, ed, {k: exc})
        assert (a.codigo, a.gravidade, a.origem) == (codigo, av.ERRO, av.PILARES)
        assert a.mensagem.startswith("P7 (Tipo 1): ") and str(exc) in a.mensagem
        assert (a.elemento_id, a.pavimento_id, a.ponto) == (p.id, pav.id, (3.0, 4.5))
        assert not av.bloqueia_processamento([a])          # erro de pilar não é erro grave


def test_resultado_que_nao_atende_lista_os_motivos():
    projeto, ed, p, pav = _modelo()
    r = _resultado(biela_x=False, trans_ok=False, pendencias=("Asl de torção maior que a descontada (D-239)",))
    (a,) = avisos_de_pilares(projeto, ed, {(p.id, pav.id): r})
    assert (a.codigo, a.gravidade) == ("PIL-04", av.ERRO)
    assert "biela da cortante em x (17.4.2.2)" in a.mensagem and "em y" not in a.mensagem
    assert "estribo do lance" in a.mensagem and "D-239" in a.mensagem


def test_gama_n_vira_aviso():
    """14 × 40: γn = 1,95 − 0,05·14 = 1,25 (PIL-06, aviso); 20 × 20: γn = 1, sem linha."""
    projeto, ed, p, pav = _modelo(0.14, 0.40)
    (a,) = avisos_de_pilares(projeto, ed, {(p.id, pav.id): _resultado(b=0.14, h=0.40)})
    assert (a.codigo, a.gravidade) == ("PIL-06", av.AVISO)
    assert "14 cm" in a.mensagem and "γn = 1,25" in a.mensagem and "13.2.3" in a.mensagem
    projeto, ed, p, pav = _modelo()
    assert avisos_de_pilares(projeto, ed, {(p.id, pav.id): _resultado()}) == []


def test_lance_e_pilar_desconhecidos_sao_ignorados():
    """A chave é (pilar, planta do lance); resultado de pilar apagado ou de planta sem lance não gera linha."""
    projeto, ed, p, pav = _modelo()
    assert avisos_de_pilares(projeto, ed, {("outro", pav.id): SemArranjo("x"), (p.id, "outra"): SemArranjo("x")}) == []


def test_calculadora_real_14_cm_gera_pil_06():
    """Integração com a calculadora: pilar 14 × 40, N = 300 kN, sem momentos de 1ª ordem; sai com γn = 1,25."""
    from estructo.pilares.calculadora import DadosPilar, calcular
    projeto, ed, p, pav = _modelo(0.14, 0.40)
    r = calcular(DadosPilar(b=0.14, h=0.40, n=300.0, le_x=2.8, le_y=2.8, comprimento=2.8))
    assert r.ok and r.dimensoes.gama_n == pytest.approx(1.25)
    assert [a.codigo for a in avisos_de_pilares(projeto, ed, {(p.id, pav.id): r})] == ["PIL-06"]
