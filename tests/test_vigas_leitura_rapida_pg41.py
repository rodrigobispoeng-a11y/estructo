"""PG.41 (11/12/2026, desempenho): leitura dos esforços das vigas sem conta repetida. Oráculo: as contas de antes,
escritas no próprio teste (soma em lista parcela a parcela, varredura de todas as barras, geradores aninhados),
comparadas bit a bit."""
import math

from test_estacoes_memo_iuf17 import _caso


def test_soma_dos_casos_igual_a_de_antes():
    from estructo.analitico import combinacoes as cm
    snap, resultados, combs = _caso()
    b = snap.barras[0]
    L = cm._comprimento(snap, b)
    for x in (0.0, -0.0, 0.41 * L, L):
        e = cm.Estacao(b.id, x, "dir")
        memo: dict = {}
        for c in combs:
            total = [0.0] * 6
            for caso, f in c.parcelas:
                total = [t + f * v for t, v in zip(total, cm.esforcos_na_estacao(snap, resultados[caso], e))]
            antes = tuple(v.hex() for v in total)
            assert tuple(v.hex() for v in cm.esforcos_combinados(snap, resultados, c, e)) == antes
            assert tuple(v.hex() for v in cm.esforcos_combinados(snap, resultados, c, e, memo, conferida=True)) == antes


def test_global_igual_aos_geradores():
    from estructo.vigas import leitura as lt
    eixos = ((0.6, 0.8, 1e-17), (-0.8, 0.6, -0.0), (1e-16, 0.0, 1.0))
    for v in ((1.0, 2.0, 3.0), (-0.0, 1e20, -1e20), (0.1, 0.2, 0.3)):
        antes = tuple(sum(v[k] * eixos[k][g] for k in range(3)) for g in range(3))
        assert [math.copysign(1.0, a) for a in antes] == [math.copysign(1.0, a) for a in lt._global(v, eixos)]
        assert [a.hex() for a in antes] == [a.hex() for a in lt._global(v, eixos)]


def test_barras_da_viga_pelo_indice_iguais_a_varredura():
    from estructo.vigas import leitura as lt
    snaps = [_caso()[0]]
    for s in snaps:
        for tipo in {b.tipo for b in s.barras}:
            ids = {o.elemento_id for b in s.barras for o in b.origem if o.papel == "barra"}
            for vid in ids:
                antes = [b for b in s.barras if b.tipo == tipo and
                         (o := next((o for o in b.origem if o.elemento_id == vid and o.papel == "barra"), None))
                         is not None and o.intervalo is not None]
                try:
                    agora = lt.barras_da_viga(s, vid, tipo)
                except lt.ErroLeitura:
                    continue
                assert agora == sorted(antes, key=lambda b: lt._origem(b, vid).intervalo[0])


def test_estadio2_guardado_igual_a_conta_direta():
    from estructo.vigas import els
    from estructo.vigas import flexao as fx
    for sec in (fx.Secao(15.0, 50.0, 15.0, 0.0), fx.Secao(15.0, 50.0, 80.0, 10.0)):
        for positivo in (True, False):
            for args in ((7.5, 3.2, 45.0), (7.5, 3.2, 45.0, 1.6, 4.0), (7.5, 3.2, 45.0, 0.0, -0.0)):
                assert els.estadio2(sec, positivo, *args) == els._estadio2(sec, positivo, *args)
                assert els.estadio2(sec, positivo, *args) is els.estadio2(sec, positivo, *args)
