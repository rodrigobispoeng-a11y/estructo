"""IU.F163 (22/12/2026, recorte do 3D por comando sem a trava do Python): o recorte da edição contado no núcleo em
Rust (`estructo_nucleo.recortar_edicao`, chamado por `encontros._recortar_edicao_no_nucleo`) dá o mesmo resultado que a
referência em Python (`encontros._recortar_encontros` com `RECORTE_NO_NUCLEO` desligado), prisma a prisma e bit a bit.

Oráculo: a própria referência em Python, que continua no código e é a resposta oficial. Casos: um edifício pequeno
feito à mão com todos os ramos (canto em L e trechos da mesma viga, T e cruzamento de vigas da mesma faixa, viga mais
alta só em parte (`_sob_e_sobre`), laje com furo, estaca sob o bloco, lances do pilar empilhados (emendas), escada que
a laje e a viga cortam em 3D, volumetria) com cada elemento editado sozinho e em pares, e plantas sorteadas com semente
fixa. Também: `sum` e `round` do Python portados (o núcleo os usa) e as recusas (o polígono que o Clipper recusa sai
pela referência, com a mesma exceção).

Sem a biblioteca compilada estes testes são pulados, salvo com ESTRUCTO_EXIGIR_NUCLEO=1 (job «núcleo Rust» do CI)."""
from __future__ import annotations

import itertools
import math
import os
import random

import pytest

from estructo.geometria import encontros as enc, nucleo
from estructo.geometria.solidos import Prisma

rs = nucleo.modulo()
if rs is None and os.environ.get("ESTRUCTO_EXIGIR_NUCLEO") == "1":
    raise RuntimeError("ESTRUCTO_EXIGIR_NUCLEO=1 e a biblioteca estructo_nucleo não foi encontrada")
pytestmark = pytest.mark.skipif(rs is None or not hasattr(rs, "recortar_edicao"),
                                reason="estructo_nucleo (Rust) sem recortar_edicao neste ambiente: vale a referência")


def _ret(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _p(ident, tipo, pav, contorno, z0, z1, ocorrencia=1, furos=(), nome=""):
    return Prisma(ident, ident.split(":")[0], tipo, pav, ocorrencia, contorno, furos, z0, z1, nome=nome)


def _edificio():
    s = [_p("E1:0", "Estaca", "fund", _ret(-0.15, -0.15, 0.15, 0.15), -8.0, -0.5),
         _p("B1:0", "Bloco", "fund", _ret(-0.4, -0.4, 0.4, 0.4), -1.0, 0.0),
         _p("VOL:0", "Volumetria", "fund", _ret(-1.0, -1.0, 1.0, 1.0), -1.0, 9.0)]
    for k, (pav, z) in enumerate((("pav1", 3.0), ("pav2", 6.0))):
        s += [_p(f"P1:{k}", "Pilar", pav, _ret(-0.1, -0.1, 0.1, 0.1), z - 3.0, z),         # lances empilhados
              _p(f"P2:{k}", "Pilar", pav, _ret(3.9, 2.9, 4.1, 3.1), z - 3.0, z),
              # V horizontal com ponta no pilar e L com a VB em x = 4
              _p(f"VA{k}:0", "Viga", pav, _ret(0.0, -0.075, 4.0, 0.075), z - 0.5, z, nome=f"V{k}01"),
              _p(f"VB{k}:0", "Viga", pav, _ret(3.925, 0.0, 4.075, 3.0), z - 0.5, z, nome=f"V{k}02"),
              # dois trechos da mesma viga em L (vértice da polilinha) e uma em T na VA
              _p(f"VD{k}:0", "Viga", pav, _ret(0.0, 2.925, 2.0, 3.075), z - 0.5, z, nome=f"V{k}03"),
              _p(f"VD{k}:1", "Viga", pav, _ret(1.925, 3.0, 2.075, 5.0), z - 0.5, z, nome=f"V{k}03"),
              _p(f"VE{k}:0", "Viga", pav, _ret(1.925, -1.5, 2.075, 0.0), z - 0.5, z, nome=f"V{k}04"),
              # cruzamento em X com a VA (mesma faixa) e uma viga baixa que a VB pega só em parte
              _p(f"VF{k}:0", "Viga", pav, _ret(1.0, -1.0, 1.15, 1.0), z - 0.5, z, nome=f"V{k}05"),
              _p(f"VG{k}:0", "Viga", pav, _ret(3.5, 1.0, 5.0, 1.15), z - 0.8, z - 0.2, nome=f"V{k}06"),
              _p(f"VC{k}:0", "Viga", pav, _ret(10.0, 5.0, 14.0, 5.15), z - 0.5, z, nome=f"V{k}07"),
              _p(f"L{k}:0", "Laje", pav, _ret(0.0, 0.0, 4.0, 3.0), z - 0.12, z,
                 furos=(_ret(0.5, 0.5, 0.9, 0.9),))]
    s.append(_p("C1:0", "Cubeta", "pav1", _ret(1.5, 1.5, 1.9, 1.9), 2.6, 2.88))
    # lance de escada que chega na laje e na viga do piso 1
    s.append(_p("ESC:0", "Escada", "pav1", _ret(2.5, 0.5, 3.5, 2.5), 2.0, 3.0))
    return s


def _bits(aneis):
    return tuple(tuple((float(x).hex(), float(y).hex()) for x, y in a) for a in aneis)


def _igual(a, b):
    assert a == b
    assert list(a) == list(b)
    for k in a:
        assert [p.id for p in a[k]] == [p.id for p in b[k]], k
        for p, q in zip(a[k], b[k]):
            assert type(p) is type(q)
            assert _bits([p.contorno]) == _bits([q.contorno]) and _bits(p.furos) == _bits(q.furos), p.id
            assert (float(p.z0).hex(), float(p.z1).hex()) == (float(q.z0).hex(), float(q.z1).hex()), p.id
            assert p.emendas == q.emendas, p.id


def _comparar(monkeypatch, prismas, somente):
    usou = []
    original = enc._recortar_edicao_no_nucleo

    def contar(*a):
        r = original(*a)
        usou.append(r is not None)
        return r

    with monkeypatch.context() as m:
        m.setattr(enc, "RECORTE_NO_NUCLEO", False)
        referencia = enc._recortar_encontros(tuple(prismas), frozenset(somente))
    with monkeypatch.context() as m:
        m.setattr(enc, "_recortar_edicao_no_nucleo", contar)
        nucleo_ = enc._recortar_encontros(tuple(prismas), frozenset(somente))
    assert usou == [True], "o núcleo recusou um caso que ele cobre"
    _igual(nucleo_, referencia)
    return nucleo_


def test_edificio_a_mao_cada_elemento_e_pares(monkeypatch):
    prismas = _edificio()
    elementos = sorted({p.elemento_id for p in prismas})
    for somente in [{e} for e in elementos] + [set(par) for par in itertools.combinations(elementos, 2)]:
        _comparar(monkeypatch, prismas, somente)
    # os ramos foram exercitados: canto em L fechado, sob e sobre, estaca aparada, emendas, escada cortada em 3D
    r = _comparar(monkeypatch, prismas, {"VA1", "VB0", "E1", "P1", "ESC", "VD0"})
    assert max(x for p in r["VA1"] for x, _ in p.contorno) == 4.075
    assert [(p.z0, p.z1) for p in r["VB0"]][-1] == (2.8, 3.0)        # acima da VG0, mais alta, na planta dela
    assert r["E1"][0].z1 == -1.0
    assert any(p.emendas for p in r["P1"])
    assert getattr(r["ESC"][0], "vertices", ())
    assert any("^" in p.id for p in r["VD0"]) or len(r["VD0"]) >= 2


def test_plantas_sorteadas(monkeypatch):
    rnd = random.Random(1631)
    for _ in range(12):
        prismas = []
        for k in range(rnd.randint(4, 14)):
            x, y = rnd.uniform(0, 6), rnd.uniform(0, 6)
            tipo = rnd.choice(["Viga", "Viga", "Viga", "Pilar", "Laje"])
            if tipo == "Viga":
                comp, larg = rnd.uniform(1, 5), rnd.choice([0.12, 0.15, 0.2])
                c = _ret(x, y, x + comp, y + larg) if rnd.random() < 0.5 else _ret(x, y, x + larg, y + comp)
                topo = rnd.choice([3.0, 3.0, 2.8])
                z0 = topo - rnd.choice([0.4, 0.5, 0.6])
            elif tipo == "Pilar":
                c, z0, topo = _ret(x, y, x + 0.2, y + rnd.choice([0.2, 0.4])), 0.0, 3.0
            else:
                c, z0, topo = _ret(x, y, x + rnd.uniform(1, 4), y + rnd.uniform(1, 4)), 2.88, 3.0
            ang = rnd.choice([0.0, 0.0, 0.3])
            if ang:
                cx, cy = c[0]
                c = tuple((cx + (a - cx) * math.cos(ang) - (b - cy) * math.sin(ang),
                           cy + (a - cx) * math.sin(ang) + (b - cy) * math.cos(ang)) for a, b in c)
            prismas.append(_p(f"{tipo[0]}{k}:0", tipo, "pav", c, z0, topo, nome=f"V{rnd.randint(1, 4)}"))
        elementos = sorted({p.elemento_id for p in prismas})
        for e in elementos:
            _comparar(monkeypatch, prismas, {e})
        _comparar(monkeypatch, prismas, set(rnd.sample(elementos, min(3, len(elementos)))))


def test_polígono_recusado_sai_pela_referencia(monkeypatch):
    """Contorno que o Clipper recusa (laje de dois vértices que a viga corta): o núcleo devolve None e a referência
    levanta, como sempre."""
    prismas = [_p("V1:0", "Viga", "pav", _ret(0, 0, 4, 0.15), 2.5, 3.0),
               _p("L1:0", "Laje", "pav", ((1.0, 0.0), (1.2, 0.1)), 2.88, 3.0)]
    assert rs.recortar_edicao(tuple(prismas), {"L1"}) is None
    with monkeypatch.context() as m:
        m.setattr(enc, "RECORTE_NO_NUCLEO", False)
        with pytest.raises(Exception) as ref:
            enc._recortar_encontros(tuple(prismas), frozenset({"L1"}))
    with pytest.raises(type(ref.value)):
        enc._recortar_encontros(tuple(prismas), frozenset({"L1"}))


def test_ids_repetidos_saem_pela_referencia():
    prismas = [_p("V1:0", "Viga", "pav", _ret(0, 0, 4, 0.15), 2.5, 3.0),
               _p("V1:0", "Viga", "pav", _ret(0, 1, 4, 1.15), 2.5, 3.0)]
    assert rs.recortar_edicao(tuple(prismas), {"V1"}) is None


def test_soma_e_arredondamento_do_python():
    rnd = random.Random(163)
    for _ in range(3000):
        v = [rnd.choice([rnd.uniform(-1e3, 1e3), rnd.uniform(-1, 1) * 10 ** rnd.randint(-12, 12), 0.0, -0.0, 1e16, 1.0])
             for _ in range(rnd.randint(0, 9))]
        assert float(rs.soma_python(v)).hex() == float(sum(v)).hex(), v
        x = rnd.choice([rnd.uniform(-100, 100), rnd.randint(-10 ** 6, 10 ** 6) / 2 ** rnd.randint(0, 24)])
        n = rnd.choice([6, 9])
        assert float(rs.arredondar_python(x, n)).hex() == float(round(x, n)).hex(), (x, n)


def test_laje_nervurada_grande_reparte_entre_linhas(monkeypatch):
    """Acima de 20 mil vértices os alvos e as emendas são repartidos entre os núcleos do processador: a laje com 5.400
    furos (cubetas) cortada pelas vigas, repetida em dois pisos e com um prisma do mesmo elemento logo abaixo (emendas)."""
    furos = tuple(_ret(0.2 + 0.1 * i, 0.2 + 0.1 * j, 0.27 + 0.1 * i, 0.27 + 0.1 * j) for i in range(60) for j in range(90))
    prismas = []
    for k, z in enumerate((3.0, 6.0)):
        prismas += [_p(f"L{k}:0", "Laje", "pav", _ret(0.0, 0.0, 6.4, 9.4), z - 0.05, z, ocorrencia=k + 1, furos=furos),
                    _p(f"L{k}:1", "Laje", "pav", _ret(0.0, 0.0, 6.4, 9.4), z - 0.3, z - 0.05, ocorrencia=k + 1, furos=furos),
                    _p(f"V{k}:0", "Viga", "pav", _ret(3.0, -0.1, 3.15, 9.5), z - 0.5, z, ocorrencia=k + 1),
                    _p(f"W{k}:0", "Viga", "pav", _ret(-0.1, 4.0, 6.5, 4.15), z - 0.5, z, ocorrencia=k + 1)]
    r = _comparar(monkeypatch, prismas, {"L0", "L1", "V0", "W1"})
    assert len(r["L0"]) >= 4 and any(p.emendas for p in r["L0"])
