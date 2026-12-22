"""G3: o resultado de um lance guardado entre processamentos (`memoria_lances`) volta igual, e qualquer mudança de
entrada (esforço, fck, cobrimento, critério, dimensão, filtro da uniformização) ou de código dá outra chave: nenhum
acerto falso. Entrada sem pickle e arquivo estragado recalculam."""
from __future__ import annotations

import re
from dataclasses import replace

import pytest

from estructo.pilares import memoria_lances as ml
from estructo.pilares import uniformizacao as un
from estructo.pilares.calculadora import DadosPilar, dimensionar_lance, lance_e_esforcos
from estructo.pilares.opcoes import OpcoesPilar


@pytest.fixture
def memoria(tmp_path, monkeypatch):
    monkeypatch.setenv("ESTRUCTO_MEMORIA_LANCES", str(tmp_path))
    return tmp_path


def _dados(**kw):
    base = {"b": 0.20, "h": 0.50, "comprimento": 3.0, "le_x": 2.8, "le_y": 2.8, "n": 600.0, "mx_topo": -15.0,
            "my_topo": 8.0, "mx_base": 12.0, "my_base": 5.0, "vx": 10.0, "vy": 30.0}
    base.update(kw)
    return DadosPilar(**base)


def _rodar(d):
    lance, esf = lance_e_esforcos(d)
    try:
        return ml.guardado("dimensionar_lance", dimensionar_lance, d, lance, esf)
    except ValueError as exc:
        return exc


def _texto(r):
    return re.sub(r" at 0x[0-9a-f]+", "", repr(r))


def test_volta_igual_e_sem_recalcular(memoria, monkeypatch):
    d = _dados()
    a = _rodar(d)
    assert len(list(memoria.glob("*/*.pk"))) == 1
    chamadas = []
    monkeypatch.setattr("estructo.pilares.calculadora._calcular_retangular",
                        lambda *x: chamadas.append(1) or pytest.fail("recalculou"))
    b = _rodar(_dados())                       # outro objeto, mesmo conteúdo
    assert _texto(a) == _texto(b) and not chamadas


@pytest.mark.parametrize("mudanca", [
    {"mx_topo": -15.000000001}, {"n": 601.0}, {"fck": 35.0}, {"cobrimento": 0.035}, {"le_x": 2.9}, {"h": 0.55},
    {"opcoes": OpcoesPilar(bitolas=(12.5, 16.0))}, {"metodo": "kappa aproximado"}, {"estribo_mm": 6.3},
])
def test_qualquer_mudanca_de_entrada_muda_a_chave(memoria, mudanca):
    d0 = _dados()
    k0 = ml.chave("dimensionar_lance", d0, *lance_e_esforcos(d0))
    d1 = replace(d0, **mudanca)
    k1 = ml.chave("dimensionar_lance", d1, *lance_e_esforcos(d1))
    assert k0 and k1 and k0 != k1


def test_codigo_diferente_muda_a_chave(memoria, monkeypatch):
    d = _dados()
    k0 = ml.chave("dimensionar_lance", d, *lance_e_esforcos(d))
    monkeypatch.setattr(ml, "_IMPRESSAO", b"outra versao do programa")
    assert ml.chave("dimensionar_lance", d, *lance_e_esforcos(d)) != k0
    monkeypatch.setattr(ml, "_IMPRESSAO", None)          # sem os fontes: nada é guardado nem lido
    assert ml.chave("dimensionar_lance", d, *lance_e_esforcos(d)) is None


def test_filtros_da_uniformizacao_entram_na_chave(memoria):
    from estructo.pilares.arranjos import ArranjoRetangular
    s1, s2 = ArranjoRetangular(2, 3, 12.5), ArranjoRetangular(2, 4, 12.5)
    d = _dados()
    chaves = {ml.chave("dimensionar_lance", replace(d, restricao=f), *lance_e_esforcos(d))
              for f in (None, un._MesmaBitola(12.5), un._MesmaBitola(16.0), un._Regra(s1, False), un._Regra(s2, False),
                        un._Regra(s1, True), un._IgualA(s1), un._Suave(s1, un._Cond(s1, False)))}
    assert None not in chaves and len(chaves) == 8
    # função comum (sem pickle): não guarda
    assert ml.chave("dimensionar_lance", replace(d, restricao=lambda x: None), *lance_e_esforcos(d)) is None


def test_filtros_dao_os_mesmos_motivos():
    from estructo.pilares.arranjos import ArranjoRetangular
    s, x = ArranjoRetangular(2, 3, 16.0), ArranjoRetangular(2, 2, 12.5)
    assert un._MesmaBitola(16.0)(x) == "uniformização entre lances: bitola diferente de φ16 do lance de baixo"
    assert un._Cond(s, False)(x) == "uniformização entre lances: 4 barras < 6 do lance de cima"
    assert un._Suave(s, un._Cond(s, False))(ArranjoRetangular(2, 3, 12.5)) == \
        "uniformização entre lances: bitola diferente de φ16 do lance de cima"
    assert un._Regra(s, False)(x) == "uniformização entre lances: φ12,5–12,5 menor que φ16–16 do lance de cima"
    assert un._IgualA(s)(s) is None


def test_recusa_tambem_volta_igual(memoria):
    d = _dados(n=9000.0)                        # não cabe: SemArranjo
    a = _rodar(d)
    assert isinstance(a, ValueError)
    b = _rodar(_dados(n=9000.0))
    assert type(a) is type(b) and a.args == b.args


def test_arquivo_estragado_recalcula(memoria):
    d = _dados()
    a = _rodar(d)
    for arq in memoria.glob("*/*.pk"):
        arq.write_bytes(ml.FORMATO + b"lixo")
    assert _texto(_rodar(_dados())) == _texto(a)


def test_desligada_sem_pasta(monkeypatch):
    monkeypatch.setenv("ESTRUCTO_MEMORIA_LANCES", "")
    d = _dados()
    assert ml.chave("dimensionar_lance", d, *lance_e_esforcos(d)) is None
