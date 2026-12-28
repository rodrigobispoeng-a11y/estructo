"""AUD (D-4244): as macros apoiadas na tesoura acompanham os nós dela, e a cópia alinhada com o original não conta os pórticos dele.

Oráculos: o galpão lançado já com a mudança; as barras de antes da cópia e o reflexo ou a translação delas, à mão; a contagem de terças.
"""
from __future__ import annotations

import copy

import pytest

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from estructo.modelo.elementos import religar_elementos
from tests.test_macro_refeita_depois_do_espelho import _contornos, _iguais, _refazer, _tudo
from tests.test_macros_metalicas_met20d import PASSO, VAO, _das, _galpao, _por, _superiores, _tesoura

LONGE = 25.0                 # m: a cópia começa 10 m depois do último pórtico, a 15 m
COPIAR = (lambda q: (q[0], q[1] + LONGE, *q[2:]), lambda e, ids: cm.copiar(e, ids, 0.0, LONGE))
ESPELHAR = (lambda q: (q[0], 40.0 - q[1], *q[2:]), lambda e, ids: cm.espelhar(e, ids, (0.0, 20.0), (1.0, 20.0)))


def _completo(contraventamento_antes: bool = False, **tesoura):
    p, e = _galpao()
    t = _tesoura(e, **tesoura)
    banzos = _superiores(t)

    def cobertura():
        _por(e, cj.COBERTURA, base=banzos, escoras=True, paineis=2)
    if contraventamento_antes:
        cobertura()
    tercas = _por(e, cj.TERCAS, base=banzos)
    if not contraventamento_antes:
        cobertura()
    _por(e, cj.CORRENTES, base=tercas.barras.values())
    _por(e, cj.MAOS, base=banzos)
    return p, e, t


def _todos(e) -> dict:
    return {c.nome: _contornos(e, c) for c in e.conjuntos_metalicos}


def _a_macro(e, nome):
    return next(c for c in e.conjuntos_metalicos if c.nome == nome)


@pytest.mark.parametrize("antes", [False, True], ids=["terças antes", "contraventamento antes"])
@pytest.mark.parametrize("depois", [{"painel": 1.0}, {"painel": 2.0}, {"painel": 0.75}, {"trelicado": "Warren"}, {"painel": 1.0, "quantidade": 3}])
def test_mudar_os_nos_da_tesoura_refaz_o_que_se_apoia_nela(depois, antes):
    _p, e, t = _completo(antes)
    _p, lancado, _t = _completo(antes, **depois)
    velhos = {c.nome: set(c.barras.values()) for c in e.conjuntos_metalicos}
    _refazer(e, t, **depois)
    alvo, feito = _todos(lancado), _todos(e)
    assert alvo.keys() == feito.keys()
    for nome in alvo:
        _iguais(alvo[nome], feito[nome])
    assert velhos["TR1"] & set(_a_macro(e, "TR1").barras.values())                  # as que ficam são as mesmas barras


def test_terca_por_espacamento_nao_se_refaz_com_o_painel():
    """Ela não depende dos nós: o que se mudou à mão nela fica."""
    _p, e = _galpao()
    t = _tesoura(e)
    c = _por(e, cj.TERCAS, base=_superiores(t), posicao=cj.ESPACAMENTO)
    cm.aplicar(e, cm.apagar(e, [next(iter(c.barras.values()))]))
    antes = {b.id for b in e.barras_metalicas if b.funcao == "Terça"}
    _refazer(e, t, painel=1.0)
    assert {b.id for b in e.barras_metalicas if b.funcao == "Terça"} == antes


@pytest.mark.parametrize("como, comando", [COPIAR, ESPELHAR], ids=["cópia", "espelho"])
def test_refazer_o_original_e_a_copia_alinhados(como, comando):
    """Cada um continua com os próprios pórticos, seja qual for a macro que se refaz primeiro."""
    _p, e, _t = _completo()
    originais = _todos(e)
    reflexo = {n: _contornos(e, _a_macro(e, n), como) for n in originais}
    cm.aplicar(e, comando(e, _tudo(e)))
    for c in [*e.conjuntos_metalicos[::-1], *e.conjuntos_metalicos]:
        _refazer(e, c)
    feitos = _todos(e)
    assert len(feitos) == 2 * len(originais)
    for n in originais:
        _iguais(originais[n], feitos[n])
        _iguais(reflexo[n], feitos[f"{n}'"])


def _posicoes(e, nome) -> list[float]:
    """Onde as terças da macro começam e acabam ao longo do galpão."""
    return sorted({round(p[1], 3) for b in _das(e, _a_macro(e, nome)).values() for p in (b.inicio, b.fim)})


def _dois(comando=COPIAR[1]):
    p, e = _galpao()
    t = _tesoura(e)
    _por(e, cj.TERCAS, base=_superiores(t))
    cm.aplicar(e, comando(e, _tudo(e)))
    return p, e


def test_repeticao_nova_fica_no_galpao_dela():
    _p, e = _dois()
    _refazer(e, _a_macro(e, "TS1"), quantidade=5)                                  # o original cresce até 20 m, a 5 m da cópia
    assert _posicoes(e, "TR1") == [0.0, 5.0, 10.0, 15.0, 20.0] and _posicoes(e, "TR1'") == [25.0, 30.0, 35.0, 40.0]
    _refazer(e, _a_macro(e, "TS1'"), quantidade=6)
    _refazer(e, _a_macro(e, "TR1"))
    assert _posicoes(e, "TR1") == [0.0, 5.0, 10.0, 15.0, 20.0] and _posicoes(e, "TR1'") == [25.0, 30.0, 35.0, 40.0, 45.0, 50.0]


def test_portico_solto_lancado_depois_vai_para_o_galpao_mais_perto():
    _p, e = _dois()
    modelo = [b for k, b in _das(e, _a_macro(e, "TS1'")).items() if k.startswith("4|BS")]             # o último, a 40 m
    for k, b in enumerate(modelo):
        nova = copy.deepcopy(b)
        nova.id, nova.nome = f"solta{k}", f"solta{k}"
        bm.transladar(nova, 0.0, PASSO)
        e.barras_metalicas.append(nova)
    _refazer(e, _a_macro(e, "TR1"))
    _refazer(e, _a_macro(e, "TR1'"))
    assert _posicoes(e, "TR1")[-1] == 15.0 and _posicoes(e, "TR1'")[-1] == 45.0


def test_copias_de_copia_e_matriz():
    for comandos in ([lambda e, ids: cm.matriz(e, ids, 0.0, 0, LONGE, 2)],
                     [COPIAR[1], lambda e, _ids: cm.copiar(e, [i for n in ("TS1'", "TR1'") for i in _a_macro(e, n).barras.values()], 0.0, LONGE)]):
        _p, e = _dois(comandos[0])
        for comando in comandos[1:]:
            cm.aplicar(e, comando(e, None))
        tercas = [c.nome for c in e.conjuntos_metalicos if c.tipo == cj.TERCAS]
        assert len(tercas) == 3
        antes = {n: _posicoes(e, n) for n in tercas}
        for n in tercas:
            _refazer(e, _a_macro(e, n))
        assert {n: _posicoes(e, n) for n in tercas} == antes


def test_apagada_a_copia_do_meio_as_outras_continuam_separadas():
    _p, e = _dois()
    do_meio = [i for n in ("TS1'", "TR1'") for i in _a_macro(e, n).barras.values()]
    cm.aplicar(e, cm.copiar(e, do_meio, 0.0, LONGE))
    cm.aplicar(e, cm.apagar(e, do_meio))
    tercas = [c.nome for c in e.conjuntos_metalicos if c.tipo == cj.TERCAS]
    assert len(tercas) == 2
    for n in tercas:
        antes = _posicoes(e, n)
        _refazer(e, _a_macro(e, n))
        assert _posicoes(e, n) == antes and len(antes) == 4


def test_a_separacao_fica_no_arquivo_e_na_copia_do_edificio():
    p, e = _dois()
    lido = de_dicionario(para_dicionario(p)).edificios[0]
    assert lido.conjuntos_metalicos == e.conjuntos_metalicos
    religar_elementos(lido, {x.id: x.id for x in lido.pavimentos})
    for n in ("TR1", "TR1'"):
        antes = _posicoes(lido, n)
        _refazer(lido, _a_macro(lido, n))
        assert _posicoes(lido, n) == antes and len(antes) == 4


def test_copiar_so_a_tesoura_estende_o_galpao():
    """Sem as terças na cópia, ela é mais um pórtico do mesmo galpão, como antes."""
    _p, e = _galpao()
    t = _tesoura(e)
    c = _por(e, cj.TERCAS, base=_superiores(t))
    cm.aplicar(e, cm.copiar(e, list(t.barras.values()), 0.0, 4 * PASSO))
    _refazer(e, c)
    assert _posicoes(e, "TR1") == [PASSO * k for k in range(8)]


def test_copia_ao_lado_e_copia_das_tercas_sem_os_porticos():
    _p, e = _galpao()
    t = _tesoura(e)
    c = _por(e, cj.TERCAS, base=_superiores(t))
    cm.aplicar(e, cm.copiar(e, _tudo(e), 2 * VAO, 0.0))
    for n in ("TR1", "TR1'"):
        antes = _contornos(e, _a_macro(e, n))
        _refazer(e, _a_macro(e, n))
        _iguais(antes, _contornos(e, _a_macro(e, n)))
    dif = cm.copiar(e, list(c.barras.values()), 0.0, 1.0)
    assert next(x.objeto for x in dif.criados if x.tipo == "ConjuntoMetalico").copias == []


def _tercas_por_vao(e) -> dict[float, int]:
    """Quantas terças diferentes há em cada vão, pelo começo dele."""
    saida: dict[float, set] = {}
    for b in e.barras_metalicas:
        if b.funcao == "Terça":
            saida.setdefault(round(min(b.inicio[1], b.fim[1]), 2), set()).add((round(b.inicio[0], 2), round(b.inicio[2], 2)))
    return {k: len(v) for k, v in sorted(saida.items())}


@pytest.mark.parametrize("comando", [lambda e, ids: cm.copiar(e, ids, 0.0, 3 * PASSO), lambda e, ids: cm.espelhar(e, ids, (0.0, 3 * PASSO), (1.0, 3 * PASSO))],
                         ids=["cópia", "espelho"])
@pytest.mark.parametrize("macro, valores, do_original", [("TS1", {}, 9), ("TS1", {"painel": 1.0}, 13)])
def test_portico_comum_conta_para_os_dois(comando, macro, valores, do_original):
    """Cópia encostada: o pórtico a 15 m é o último de um e o primeiro do outro."""
    _p, e = _dois(comando)
    assert _tercas_por_vao(e) == {5.0 * k: 9 for k in range(6)}
    _refazer(e, _a_macro(e, macro), **valores)
    assert _tercas_por_vao(e) == {5.0 * k: do_original if k < 3 else 9 for k in range(6)}
    _refazer(e, _a_macro(e, "TR1"))
    _refazer(e, _a_macro(e, "TR1'"))
    assert _posicoes(e, "TR1") == [0.0, 5.0, 10.0, 15.0] and _posicoes(e, "TR1'") == [15.0, 20.0, 25.0, 30.0]


def test_apagar_o_portico_repetido_e_refazer_as_tercas():
    _p, e = _dois(lambda e, ids: cm.copiar(e, ids, 0.0, 3 * PASSO))
    cm.aplicar(e, cm.apagar(e, [i for k, i in _a_macro(e, "TS1").barras.items() if k.startswith("4|")]))
    _refazer(e, _a_macro(e, "TR1"))
    assert _posicoes(e, "TR1") == [0.0, 5.0, 10.0, 15.0]


def test_refazer_a_tesoura_espelhada_pelo_ultimo_portico():
    _p, e = _dois(lambda e, ids: cm.espelhar(e, ids, (0.0, 3 * PASSO), (1.0, 3 * PASSO)))
    _refazer(e, _a_macro(e, "TS1'"))
    _refazer(e, _a_macro(e, "TR1'"))
    assert _tercas_por_vao(e) == {5.0 * k: 9 for k in range(6)}


def test_o_original_cresce_ate_a_copia():
    _p, e = _dois()
    _refazer(e, _a_macro(e, "TS1"), quantidade=6)
    assert _tercas_por_vao(e) == {5.0 * k: 9 for k in range(8)}
    assert _posicoes(e, "TR1")[-1] == 25.0 and _posicoes(e, "TR1'")[0] == 25.0


def test_a_quantidade_que_entra_e_sai_da_copia_refaz_as_tercas_e_o_contraventamento():
    """As repetições a mais caem nas barras da cópia, e as da tesoura não mudam: valem os pórticos."""
    _p, e = _galpao()
    t = _tesoura(e)
    _por(e, cj.TERCAS, base=_superiores(t))
    _por(e, cj.COBERTURA, base=_superiores(t))
    cm.aplicar(e, cm.copiar(e, _tudo(e), 0.0, LONGE))
    for quantidade, fim in ((6, 25.0), (5, 20.0), (4, 15.0)):
        _refazer(e, _a_macro(e, "TS1"), quantidade=quantidade)
        assert _posicoes(e, "TR1") == [PASSO * k for k in range(quantidade)]
        assert _posicoes(e, "CC1") == [0.0, 5.0, fim - PASSO, fim]


@pytest.mark.parametrize("antes", [False, True], ids=["terças antes", "contraventamento antes"])
@pytest.mark.parametrize("de, para", [({"painel": 1.5}, {"painel": 1.0}), ({"painel": 1.0}, {"painel": 2.0})])
def test_uma_barra_so_em_cada_lugar_e_o_x_na_terca_de_cima(de, para, antes):
    """AS.9n com a D-4244: o contraventamento lançado antes das terças guarda o lugar das escoras e, depois delas, lê a terça de cima."""
    _p, e, t = _completo(antes, **de)
    _refazer(e, t, **para)
    lugares = [frozenset(tuple(round(x, 3) for x in p) for p in (b.inicio, b.fim)) for b in e.barras_metalicas]
    assert len(set(lugares)) == len(lugares)
    _p, lancado, _t = _completo(antes, **para)
    _iguais(_todos(lancado)["CC1"], _todos(e)["CC1"])
