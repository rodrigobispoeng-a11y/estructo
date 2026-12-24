"""PG.84: na planta de cabos, quantas linhas e textos o texto de uma cota toca (`cabos_laje_desenho._Colocador`), no núcleo
compilado, igual à conta da referência em Python (o oráculo); e as grelhas que faltam na etapa Protensão feitas num bloco só."""
import math
import os
import random

import pytest

from estructo.aplicacoes import cabos_laje_desenho as cld
from estructo.geometria import nucleo

if nucleo.modulo() is None and os.environ.get("ESTRUCTO_EXIGIR_NUCLEO") == "1":
    raise RuntimeError("ESTRUCTO_EXIGIR_NUCLEO=1 e a biblioteca estructo_nucleo não foi encontrada")
precisa = pytest.mark.skipif(cld._LINHAS_RS is None, reason="estructo_nucleo (Rust) não compilado neste ambiente")


def _ret(rnd):
    return cld._retangulo((rnd.randint(0, 40) / 4, rnd.randint(0, 40) / 4), rnd.choice([0.0, 0.5, 1.0, rnd.uniform(0.1, 3)]),
                          rnd.choice([0.25, 0.5]), rnd.choice([0.0, 90.0, 45.0, rnd.uniform(-90, 90)]))


def _pt(rnd):
    return rnd.choice([(rnd.randint(0, 40) / 4, rnd.randint(0, 40) / 4), (rnd.uniform(0, 10), rnd.uniform(0, 10))])


@precisa
def test_linhas_e_textos_tocados_iguais():
    rnd = random.Random(84)
    linhas = textos = 0
    for _ in range(400):
        segs, rets, ret = [(_pt(rnd), _pt(rnd)) for _ in range(15)], [_ret(rnd) for _ in range(15)], _ret(rnd)
        for folga in (0.0, 0.025, 0.25):
            n = sum(cld._segmento_no_retangulo(a, b, ret, folga) for a, b in segs)
            m = sum(cld._retangulos_se_tocam(ret, r, folga) for r in rets)
            assert cld._LINHAS_RS(segs).tocados(ret, folga) == n and cld._TEXTOS_RS(rets).tocados(ret, folga) == m
            linhas, textos = linhas + n, textos + m
    assert linhas > 300 and textos > 300


def _colocar(rnd):
    col = cld._Colocador([(_pt(rnd), _pt(rnd)) for _ in range(20)], 0.05)
    col.fundo_segmentos += [(_pt(rnd), _pt(rnd)) for _ in range(10)]
    col.fundo_textos.append(_ret(rnd))
    saida = []
    for k in range(12):
        saida.append(col.colocar(cld._candidatos_perpendiculares(_pt(rnd), rnd.uniform(-180, 180), "12.5", 2.0, 0.05)))
        if k % 3 == 0:                                       # a linha pontilhada da cota entra depois
            col.segmentos.append((_pt(rnd), _pt(rnd)))
    return saida


@precisa
def test_colocador_escolhe_os_mesmos_lugares(monkeypatch):
    com = [repr(_colocar(random.Random(s))) for s in range(30)]
    monkeypatch.setattr(cld, "_LINHAS_RS", None)
    monkeypatch.setattr(cld, "_TEXTOS_RS", None)
    assert com == [repr(_colocar(random.Random(s))) for s in range(30)]


@precisa
def test_ponto_que_nao_e_float_fica_na_referencia():
    r = cld._retangulo((0.0, 0.0), 1.0, 1.0, 0.0)
    assert cld._LINHAS_RS([((0, 0.5), (2.0, 0.5))]) is None and cld._LINHAS_RS([([0.0, 0.5], (2.0, 0.5))]) is None
    col = cld._Colocador([((0, 0.5), (2, 0.5))], 0.05)
    assert col.livre(r) == col.PESO                                           # contada em Python
    assert cld._LINHAS_RS([((0.0, 0.5), (2.0, 0.5))]).tocados([(math.nan, 0.0), *r[1:]], 0.0) is None


def test_as_grelhas_que_faltam_saem_num_bloco_so(monkeypatch):
    """A etapa Protensão resolve antes, dentro de um `mesas_guardadas`, só as grelhas que não vieram; a que não monta vira
    aviso, na ordem das plantas, e os cabos saem fora do bloco (o pavimento muda durante eles)."""
    from types import SimpleNamespace as NS

    from estructo.analitico import grelha
    from estructo.modelo import comandos as cm
    from estructo.lajes import hiperestatico as hp
    from estructo.protensao import gerar_cabos as gc
    from estructo.vigas import processamento as vpr
    rpu = NS(pontos=[(0.0, 0.0), (1.0, 0.0)])
    pavs = [NS(id=i, nome=f"P{i}", rpus=[rpu] if i != "c" else [], vigas=[]) for i in "abcde"]
    blocos, feitos = [], []

    def resolver(_p, _e, pid):
        blocos.append((pid, id(grelha._MESAS.guardados)))
        if pid == "d":
            raise ValueError("sem apoio")
        return NS(id=pid)

    def cabos(_p, _e, pav, g, _central, _preservar):
        assert getattr(grelha._MESAS, "guardados", None) is None
        feitos.append((pav.id, g and g.id))
        return NS(diferenca=cm.Diferenca(), avisos=[f"cabos {pav.id}"])
    monkeypatch.setattr(vpr, "resolver_grelha", resolver)
    monkeypatch.setattr(gc, "do_pavimento", cabos)
    monkeypatch.setattr(gc, "grelha_coerente", lambda g: True)
    monkeypatch.setattr(hp, "central", lambda *a: {})
    avisos, grelhas = [], {"b": NS(id="pronta")}
    gc.do_edificio(None, NS(id="E", pavimentos=pavs), pavimentos={"a", "b", "c", "d"}, grelhas=grelhas, aviso=avisos.append)
    assert [p for p, _b in blocos] == ["a", "d"] and blocos[0][1] == blocos[1][1]
    assert feitos == [("a", "a"), ("b", "pronta"), ("d", None)] and set(grelhas) == {"a", "b"}
    assert avisos == ["Pa: cabos a", "Pb: cabos b", "Pd: grelha não resolvida (sem apoio)", "Pd: cabos d"]
