"""PG.57 (23/12/2026): os resultados do solver em matriz (`solver.tabela.Tabela`) no lugar de dicionários de tuplas.
Oráculo: o próprio dicionário de antes (mesmas chaves, ordem, tuplas, tipos e bits)."""
import pickle
import struct

import numpy as np
import pytest

from estructo.analitico.solver import tabela as tb


def _dicionario(tipo, n=100, prefixo="B"):
    rnd = np.random.default_rng(57)
    d = {f"{prefixo}{k}": tuple(tipo(x) for x in rnd.normal(size=12)) for k in range(n)}
    d[f"{prefixo}3"] = tuple(tipo(x) for x in (0.0, -0.0, float("inf"), 5e-324, *range(8)))
    return d


def _bits(v):
    return [(type(x), struct.pack("<d", float(x))) for x in v]


def test_tabela_le_como_o_dicionario():
    for tipo in (float, np.float64):
        d = _dicionario(tipo)
        t = tb.compactar(d)
        assert type(t) is tb.Tabela
        assert list(t) == list(d) and len(t) == len(d) and t.keys() == d.keys()
        assert t == d and d == t and repr(t) == repr(d) and dict(t) == d and {**t} == d
        for k, v in d.items():
            assert type(t[k]) is tuple and _bits(t[k]) == _bits(v) == _bits(t.get(k))
        assert [_bits(v) for v in t.values()] == [_bits(v) for v in d.values()]
        assert "B3" in t and "X" not in t and t.get("X") is None and t.get("X", 7) == 7
        try:
            t["X"]
        except KeyError:
            pass
        else:
            raise AssertionError("chave que não existe tem de dar KeyError")
        # sum compensada (Python 3.12+) só com float exato: o tipo guardado mantém o mesmo resultado
        assert all(struct.pack("<d", sum(t[k][4:])) == struct.pack("<d", sum(d[k][4:])) for k in d)


def test_o_que_nao_e_uniforme_fica_como_esta():
    pequeno = _dicionario(float, 5)
    misto = {**_dicionario(np.float64), "B1": (1.0,) * 12}
    desigual = {**_dicionario(float), "B1": (1.0, 2.0)}
    for d in (pequeno, misto, desigual, {}):
        assert tb.compactar(d) is d
    t = tb.compactar(_dicionario(float))
    assert tb.compactar(t) is t


def test_indice_partilhado_entre_casos_e_no_pickle():
    a, b = tb.compactar(_dicionario(float)), tb.compactar(_dicionario(np.float64))
    assert a._i is b._i
    outra_ordem = tb.compactar(dict(sorted(_dicionario(float).items(), reverse=True)))
    assert outra_ordem._i is not a._i
    dados = pickle.dumps((a, b), pickle.HIGHEST_PROTOCOL)
    x, y = pickle.loads(dados)
    assert x == a and y == b and x._i is y._i
    assert pickle.dumps(pickle.loads(dados), pickle.HIGHEST_PROTOCOL) == dados       # estável (memória do global)


def test_memoria_dos_textos_do_hash_limitada_em_bytes(monkeypatch):
    """Os pedaços de texto guardados não passam do limite em bytes, e o que não cabe sozinho não fica guardado."""
    from estructo.analitico import contrato as ct
    monkeypatch.setattr(ct, "_PEDACOS", {})
    monkeypatch.setattr(ct, "_PEDACOS_BYTES", 100)
    tuplas = [tuple(range(k)) for k in (10, 11, 12)]
    for i, t in enumerate(tuplas):
        ct._guardar_pedaco(("nos", i), t, b"x" * 45)
    assert [c[1] for c in ct._PEDACOS] == [1, 2]            # o mais antigo saiu
    ct._guardar_pedaco(("nos", 9), tuplas[0], b"x" * 101)
    assert [c[1] for c in ct._PEDACOS] == [1, 2]


@pytest.mark.usefixtures("viga_apoiada_rotula_antes_d2302", "ponta_equivalente_antes_d2303")
def test_grelhas_esperam_a_segunda_volta_no_arquivo_e_dao_o_mesmo_portico(monkeypatch, tmp_path):
    """D-2335 em duas voltas com as grelhas gravadas durante a 1ª. Oráculo: o pórtico com elas na memória."""
    from tests.test_grelha_cobertura_obra2_vi10b3l import _transicao

    from estructo.analitico import grelha
    from estructo.analitico.solver import nucleo
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed, *_ = _transicao()
    assert pm._normal_na_transferencia(proj, ed)
    idas = []
    original = grelha.grelhas_no_arquivo
    monkeypatch.setattr(grelha, "grelhas_no_arquivo", lambda *a: idas.append(original(*a)) or idas[-1])
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))

    def rodar():
        with grelha.mesas_guardadas():
            return pm.portico_resolvido(proj, ed, soltar_grelhas=True)
    na_memoria = rodar()
    assert idas == []                                        # pórtico pequeno: sem arquivo
    monkeypatch.setattr(nucleo, "FATOR_GRANDE", 1)
    no_arquivo = rodar()
    assert idas == [True] and not list(tmp_path.iterdir())
    assert no_arquivo[0].hash == na_memoria[0].hash
    assert no_arquivo[1] == na_memoria[1] and repr(no_arquivo[2:]) == repr(na_memoria[2:])


def test_grelhas_voltam_do_arquivo_sem_resolver_de_novo(tmp_path):
    from test_pilar_nascendo_normal_s13c import _caso

    from estructo.analitico import grelha
    proj, ed, piso, _p3 = _caso()
    with grelha.mesas_guardadas():
        s = grelha.carregada(proj, ed, piso.id)
        r = {c.id: grelha.resolvido(s, c.id) for c in s.casos}
        assert grelha.grelhas_no_arquivo(ed, str(tmp_path / "g.pk"))
        assert not [k for k in grelha._MESAS.guardados if grelha._da_grelha(k)]
        grelha.grelhas_do_arquivo(ed, str(tmp_path / "g.pk"))
        n = len(grelha._MESAS.guardados)
        s2 = grelha.carregada(proj, ed, piso.id)
        assert s2 is not s and s2.hash == s.hash
        assert {c.id: grelha.resolvido(s2, c.id) for c in s2.casos} == r
        assert len(grelha._MESAS.guardados) == n              # tudo veio do contexto


def test_grelha_pronta_abre_no_mesmo_par():
    import pickle

    from estructo.execucao_global import GrelhaPronta

    p = pickle.loads(pickle.dumps(GrelhaPronta(_Falso(), {"a": 1.5})))
    snap, res = p
    assert p.n_barras == 3 and snap.barras == (1, 2, 3) and res == {"a": 1.5}


class _Falso:
    barras = (1, 2, 3)


def test_casos_horizontais_varrem_as_cargas_uma_vez(monkeypatch):
    """Oráculo: a conta direta, caso a caso; snapshot novo não aproveita a resposta do outro."""
    from dataclasses import replace

    from test_pilar_nascendo_normal_s13c import _caso

    from estructo.analitico import desaprumo as dp
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed, _piso, _p3 = _caso()
    snap = pm.portico_resolvido(proj, ed, extras=False)[0]
    casos = [c.id for c in snap.casos]
    direto = dp._horizontais_do_snapshot(snap, casos)
    contas = []
    original = dp._horizontais_do_snapshot
    monkeypatch.setattr(dp, "_horizontais_do_snapshot", lambda s, c: contas.append(list(c)) or original(s, c))
    assert dp.horizontais(snap, casos[:1]) == direto & set(casos[:1])
    assert dp.horizontais(snap, casos) == direto == dp.horizontais(snap, casos)
    assert contas == [casos[:1], casos[1:]] or contas == [casos[:1]]
    deitado = replace(snap, cargas=tuple(replace(x, q=(1.0, 0.0, 0.0)) for x in snap.cargas), cargas_concentradas=(),
                      cargas_nodais=())
    assert dp.horizontais(deitado, casos) == original(deitado, casos) != direto
