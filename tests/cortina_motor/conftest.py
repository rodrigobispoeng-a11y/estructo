"""Fixtures compartilhadas dos testes.

`padroes_antes_837e` (item 8.37e, D-155): fixa os padrões da cortina ANTERIORES à decisão do engenheiro
de 2026-10-29 — Rankine no passivo, sobreescavação ligada, espaçamento livre 100 mm, δ = máx(a; b),
cobrimento da estaca 75 mm, cortina permanente, diagrama retangular com 0,9 na seção circular, N = 0 na
flexão e deslocamento no critério da busca do pré-dimensionamento (8.36a). Os testes cujos oráculos
(à mão, de livro ou valores registrados) foram feitos com essas hipóteses usam a fixture: o oráculo fica
intacto e a hipótese fica explícita no teste (mesma prática da D-151). Os padrões novos têm os seus
oráculos em `test_cortina_padroes_837e.py`.
"""

import pytest


from estructo.fundacoes.cortinas.motor import project as P      # noqa: E402
from estructo.fundacoes.cortinas.motor.cortina import predimensionamento as PD
from estructo.fundacoes.cortinas.motor.cortina import secao_circular as SC


@pytest.fixture
def k0_antes_875(monkeypatch):
    """Item 8.75 (D-207): o K0 do repouso em camada com c' > 0 passou a ser mín(Jaky; ν/(1 − ν)). Os testes cujos
    oráculos são do Jaky fixam o modelo de antes: oráculo intacto, hipótese explícita."""
    from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
    monkeypatch.setattr(PR, 'K0_COESIVO_875', False)
    yield


@pytest.fixture
def fases_coesao_antes_876(monkeypatch):
    """Item 8.76 (D-208): as fases passaram a usar c' inteiro na construção e o dos Critérios na final. Os testes cujos
    oráculos são da regra anterior (P2.4: 'fracao' 0,5 na construção e 'zero' na final) fixam o modelo de antes."""
    monkeypatch.setattr(P, 'FASES_COESAO_876', False)
    yield


@pytest.fixture(scope='module')
def padroes_antes_837e():
    with pytest.MonkeyPatch.context() as monkeypatch:
        yield from _antes(monkeypatch)


def _antes(monkeypatch):
    crit, cort = P.new_criteria_cortina, P.new_cortina

    def criterios():
        return dict(crit(), **P.CRITERIOS_CORTINA_ANTES_837E)

    def cortina():
        c = cort()
        c['armadura']['cobrimento'] = P.CORTINA_COVER_PADRAO_ANTERIOR
        c['provisoria'] = False
        return c
    monkeypatch.setattr(P, 'new_criteria_cortina', criterios)
    monkeypatch.setattr(P, 'new_cortina', cortina)
    monkeypatch.setattr(P, 'CORTINA_COVER_PADRAO', P.CORTINA_COVER_PADRAO_ANTERIOR)
    monkeypatch.setattr(P, 'ESPACAMENTO_LIVRE_ESTACA_PADRAO', P.ESPACAMENTO_LIVRE_ESTACA_ANTERIOR)
    monkeypatch.setattr(SC, 'DIAGRAMA_PADRAO', 'retangular')
    monkeypatch.setattr(SC, 'N_PESO_PROPRIO', False)
    monkeypatch.setattr(PD, 'DESLOCAMENTO_NA_BUSCA', True)
    yield


@pytest.fixture(scope='module')
def cortante_eixo_antes_218_modulo():
    from estructo.fundacoes.cortinas.motor import bloco_estacas as BE
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(BE, 'CORTANTE_D2', False)
        yield


@pytest.fixture(scope='module')
def tracao_sem_padrao_219_modulo():
    from estructo.fundacoes.cortinas.motor import estacas as EST
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(EST, 'FRACAO_TRACAO_PADRAO', None)
        yield


