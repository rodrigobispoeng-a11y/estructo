"""Fixtures compartilhadas dos testes.

`padroes_antes_837e` (item 8.37e, D-155): fixa os padrões da cortina ANTERIORES à decisão do engenheiro
de 2026-10-29 — Rankine no passivo, sobreescavação ligada, espaçamento livre 100 mm, δ = máx(a; b),
cobrimento da estaca 75 mm, cortina permanente, diagrama retangular com 0,9 na seção circular, N = 0 na
flexão e deslocamento no critério da busca do pré-dimensionamento (8.36a). Os testes cujos oráculos
(à mão, de livro ou valores registrados) foram feitos com essas hipóteses usam a fixture: o oráculo fica
intacto e a hipótese fica explícita no teste (mesma prática da D-151). Os padrões novos têm os seus
oráculos em `test_cortina_padroes_837e.py`.
"""
import os

import pytest


from estructo.fundacoes.cortinas.motor import project as P      # noqa: E402
from estructo.fundacoes.cortinas.motor.cortina import predimensionamento as PD
from estructo.fundacoes.cortinas.motor.cortina import secao_circular as SC


@pytest.fixture
def padroes_antes_861(monkeypatch):
    """Item 8.61 (decisão do engenheiro em 2026-11-03): fixa os padrões de trecho novo ANTERIORES — cobrimento de 50 mm no
    contato com o solo e sem solo à frente — para os testes cujos oráculos à mão foram feitos com eles (mesma prática do
    `padroes_antes_837e`): o oráculo fica intacto e a hipótese, explícita."""
    novo = P.new_materials
    monkeypatch.setattr(P, 'new_materials', lambda: dict(novo(), cover_soil=0.05))
    monkeypatch.setattr(P, 'H_FRONT_PADRAO', 0.0)
    yield


def _secao_na_folha(monkeypatch):
    """Seção (8.62) e elevação/planta (8.62c) na escala da folha, com a largura de vista de antes do arranjo por zonas."""
    from estructo.fundacoes.cortinas.motor import dxf as X
    monkeypatch.setattr(X, 'escala_secao', lambda seg, det, L, escala, opt=None, x1_mm=None:
                        (escala, X._medir_secao(escala / 10., seg, det, L, opt, escala)))
    monkeypatch.setattr(X, 'escala_vistas', lambda L, escala, ld_max_mm: escala)
    monkeypatch.setitem(X.ZONAS, False, dict(X.ZONAS[False], ld_max=400.))


@pytest.fixture(scope='module')
def posicoes_antes_869():
    """Item 8.69 (D-201): barras iguais passaram a ter o mesmo N. Os testes cuja numeração é a de antes (uma posição por
    função) fixam a numeração anterior: oráculo intacto, hipótese explícita."""
    from estructo.fundacoes.cortinas.motor import detalhamento as DT
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(DT, 'UNIR_POSICOES', False)
        yield


@pytest.fixture(scope='module')
def contraforte_antes_868():
    """Item 8.68 (D-200): o contraforte passou a ter o tirante dobrado no fuste, estribos e verticais de C variável por faixa.
    Os testes cujos oráculos são do detalhe anterior (D-176) fixam o modelo de antes: oráculo intacto, hipótese explícita."""
    from estructo.fundacoes.cortinas.motor import detalhamento as DT
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(DT, 'CONTRAFORTE_868', False)
        yield


@pytest.fixture(scope='module')
def bloco_antes_867():
    """Item 8.67 (D-199): a base sobre estacas passou a bloco de coroamento (classificação literal, bielas na longitudinal,
    corridas e malha com espaçamento prático). Os testes cujos oráculos são das hipóteses anteriores (D-55, D-193) fixam o
    modelo de antes: oráculo intacto, hipótese explícita."""
    from estructo.fundacoes.cortinas.motor import bloco_estacas as BE
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(BE, 'MODELO_COROAMENTO', False)
        yield


@pytest.fixture
def estacas_antes_872(monkeypatch):
    """Item 8.72 (D-203): a envoltória das estacas ganhou a variante com o solo só da cunha do talão e sem q no talão. Os
    testes cujos oráculos à mão são só do solo sobre o talão inteiro fixam o modelo de antes: oráculo intacto, hipótese
    explícita."""
    from estructo.fundacoes.cortinas.motor import estacas as EST
    monkeypatch.setattr(EST, 'ENVOLTORIA_CUNHA', False)
    yield


@pytest.fixture
def capacidade_antes_873(monkeypatch):
    """Item 8.73 (D-205): a capacidade de carga da sapata do muro passou a ser a menor entre Meyerhof/Das e o EN 1997,
    Anexo D. Os testes cujos oráculos são do Das (Ex. 8.1 e os à mão do T1) fixam só o Das: oráculo intacto, hipótese
    explícita."""
    from estructo.fundacoes.cortinas.motor import estabilidade as S
    monkeypatch.setattr(S, 'CAPACIDADE_ENVOLTORIA_EN', False)
    yield


@pytest.fixture
def coesao_muro_antes_874(monkeypatch):
    """Item 8.74 (D-206): o muro em L passou a considerar c' no empuxo ativo por padrão (com a MEFP). Os testes cujos
    oráculos são do empuxo sem c' (o padrão de antes, D-28) fixam o modelo de antes: oráculo intacto, hipótese
    explícita."""
    from estructo.fundacoes.cortinas.motor import empuxo as E
    monkeypatch.setattr(E, 'COESAO_MURO_874', False)
    yield


@pytest.fixture(scope='module')
def coesao_muro_antes_874_modulo():
    from estructo.fundacoes.cortinas.motor import empuxo as E
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(E, 'COESAO_MURO_874', False)
        yield


@pytest.fixture
def unidades_kn_antes_878(monkeypatch):
    """Item 8.78: a tela passou a mostrar tf por padrão. Os testes cujos oráculos são textos em kN (rótulos, figuras,
    tabelas) fixam o padrão de antes: oráculo intacto, hipótese explícita."""
    from estructo.fundacoes.cortinas.motor import unidades as U
    monkeypatch.setattr(U, 'PADRAO', 'kN')
    yield


@pytest.fixture(scope='module')
def unidades_kn_antes_878_modulo():
    from estructo.fundacoes.cortinas.motor import unidades as U
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(U, 'PADRAO', 'kN')
        yield


@pytest.fixture
def arranjo_antes_877(monkeypatch):
    """Item 8.77: a armadura principal do muro em L passou a ficar por fora, com a distribuição por dentro, a base em dois U
    e o dente em estribo fechado. Os testes cujos oráculos são do arranjo anterior (distribuição por fora, D-34/D-41) fixam
    o modelo de antes: oráculo intacto, hipótese explícita."""
    from estructo.fundacoes.cortinas.motor import armadura as AR
    _limpa_caches()
    monkeypatch.setattr(AR, 'ARRANJO_877', False)
    yield
    _limpa_caches()


@pytest.fixture(scope='module')
def arranjo_antes_877_modulo():
    from estructo.fundacoes.cortinas.motor import armadura as AR
    _limpa_caches()
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(AR, 'ARRANJO_877', False)
        yield
    _limpa_caches()


@pytest.fixture
def arranjo_cf_antes_877b(monkeypatch):
    """Item 8.77b: o arranjo do 8.77 passou a valer também com contrafortes (verticais por fora, horizontais da haste por
    dentro, base em dois U). Os testes cujos oráculos são do arranjo anterior com contrafortes fixam o modelo de antes."""
    from estructo.fundacoes.cortinas.motor import armadura as AR
    _limpa_caches()
    monkeypatch.setattr(AR, 'ARRANJO_877_CF', False)
    yield
    _limpa_caches()


@pytest.fixture(scope='module')
def arranjo_cf_antes_877b_modulo():
    from estructo.fundacoes.cortinas.motor import armadura as AR
    _limpa_caches()
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(AR, 'ARRANJO_877_CF', False)
        yield
    _limpa_caches()


@pytest.fixture(scope='module')
def vertical_cf_antes_893_modulo():
    """Item 8.93: a armadura vertical do contraforte passou de U a duas barras retas com dobra no topo. Os testes cujos
    oráculos são do U fixam o arranjo de antes: oráculo intacto, hipótese explícita."""
    from estructo.fundacoes.cortinas.motor import detalhamento as DT
    _limpa_caches()
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(DT, 'VERTICAL_CF_RETA_893', False)
        yield
    _limpa_caches()


@pytest.fixture
def prancha_antes_882(monkeypatch):
    """Item 8.82: o DXF passou a sair sem prancha, carimbo, observações, elevação, planta e cortes repetidos. Os testes cujos
    oráculos são da prancha completa fixam o modelo de antes: oráculo intacto, hipótese explícita."""
    from estructo.fundacoes.cortinas.motor import dxf as X
    _limpa_caches()
    monkeypatch.setattr(X, 'DXF_882', False)
    yield
    _limpa_caches()


@pytest.fixture(scope='module')
def prancha_antes_882_modulo():
    from estructo.fundacoes.cortinas.motor import dxf as X
    _limpa_caches()
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(X, 'DXF_882', False)
        yield
    _limpa_caches()


def _limpa_caches():
    """A análise da tela (st.cache_data) e os arquivos gerados (comum._ARQUIVOS) são guardados pelo JSON do projeto, que não
    muda com a fixture: sem limpar, um teste com o modelo de antes leria o resultado do modelo novo (e vice-versa)."""
    import streamlit as st
    from interface import comum
    st.cache_data.clear()
    comum._ARQUIVOS.clear()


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


@pytest.fixture
def secao_na_escala_da_folha(monkeypatch):
    """Item 8.62: a seção da prancha passou a ter escala própria (a maior que cabe). Os testes cujos oráculos medem a seção
    em cm do modelo (áreas, cotas, posições) fixam a seção na escala da folha, como era: o oráculo fica intacto."""
    _secao_na_folha(monkeypatch)
    yield


@pytest.fixture(scope='module')
def secao_na_escala_da_folha_modulo():
    """Idem, para as fixtures de módulo que montam a prancha uma vez."""
    with pytest.MonkeyPatch.context() as mp:
        _secao_na_folha(mp)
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


@pytest.fixture
def padroes_antes_837e_teste():
    """Como `padroes_antes_837e`, mas só durante UM teste (uso pontual num arquivo com os padrões novos)."""
    with pytest.MonkeyPatch.context() as monkeypatch:
        yield from _antes(monkeypatch)


@pytest.fixture
def ifc_antes_cotas():
    """Pedido de 05/11/2026: o MuroCalc_Trecho do IFC ganhou as cotas absolutas do aterro e do solo à frente. Os testes cuja
    impressão do arquivo é a de antes fixam o IFC sem elas: oráculo intacto, hipótese explícita."""
    from estructo.fundacoes.cortinas.motor import ifc as I
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(I, 'COTAS_ABSOLUTAS', False)
        yield


@pytest.fixture
def cortante_eixo_antes_218():
    """D-218 (05/11/2026): o cortante da viga longitudinal do bloco passou a ser o da seção a d/2 da face da estaca (17.4.1.2.1).
    Os testes cujos oráculos usam o cortante no eixo da estaca fixam a regra de antes: oráculo intacto, hipótese explícita."""
    from estructo.fundacoes.cortinas.motor import bloco_estacas as BE
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(BE, 'CORTANTE_D2', False)
        yield


@pytest.fixture(scope='module')
def cortante_eixo_antes_218_modulo():
    from estructo.fundacoes.cortinas.motor import bloco_estacas as BE
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(BE, 'CORTANTE_D2', False)
        yield


@pytest.fixture
def tracao_sem_padrao_219():
    """D-219 (05/11/2026): tração não informada passou a 70 % da compressão. Os testes da regra de antes (D-12, sem valor
    padrão: "Não verificado") fixam a regra antiga: oráculo intacto, hipótese explícita."""
    from estructo.fundacoes.cortinas.motor import estacas as EST
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(EST, 'FRACAO_TRACAO_PADRAO', None)
        yield


@pytest.fixture(scope='module')
def tracao_sem_padrao_219_modulo():
    from estructo.fundacoes.cortinas.motor import estacas as EST
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(EST, 'FRACAO_TRACAO_PADRAO', None)
        yield


@pytest.fixture
def gancho_90_antes():
    """05/11/2026: o estribo do contraforte passou a aceitar o gancho a 45° interno (135°) quando o de 90° não cabe (9.4.6.1).
    Os testes do caso "não cabe" com o gancho de 90° fixam a regra de antes: oráculo intacto."""
    from estructo.fundacoes.cortinas.motor import ancoragem as A
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(A, 'GANCHO_45_ESTRIBO', False)
        yield
