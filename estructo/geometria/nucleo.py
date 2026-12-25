"""Núcleo compilado das primitivas geométricas (ADR-0017), com o Python como reserva.

A biblioteca `estructo_nucleo` (Rust, PyO3, pasta `nucleo/`) repete operação por operação as funções de referência
em Python, que continuam no lugar e são a resposta oficial:

- `ponto_no_poligono` e `Regiao.dentro` = `poligonos.ponto_no_poligono` e `encontros._dentro`;
- `clip_positive`, `clip_convex`, `moments` e `momentos_recorte_convexo` = `sapatacalc.geometry.clip_positive`,
  `sapatacalc.design._clip_convex`, `sapatacalc.geometry.moments` e `_momentos(_clip_convex(...))`;
- `fora` = o laço de `recorte_malha._fora` depois da triagem das peças.
- `recortar_edicao` = `encontros._recortar_encontros(prismas, somente)` sem o recorte em 3D da escada e da viga
  alavanca (IU.F163: o recorte da edição da vista 3D, com o Clipper do pyclipper compilado no núcleo, sem a trava do
  Python; o Python monta os prismas e faz o corte em 3D).
- `grelha_dentro`, `grelha_intervalos` e `flexao_linha_neutra` (PG.76) = `grelha._dentro`, `grelha._intervalos` e a
  bissecção de `vigas/flexao.verificar`; `sapata_*` (PG.77) = as contas de `sapatacalc/forma.py` e `design.py`;
  `laje_picos` e `pilar_menor_livre` (PG.78) = `lajes.esforcos._ler_em_python` e `pilares.verificacao._menor_livre`;
  `trechos_das_vigas` (PG.79) = cada carga contra todas as barras de viga (`analitico/cargas.py`); `viga_janelas_decaladas` e
  `distancia_ao_poligono` (PG.81) = `vigas.dimensionamento.envoltoria_decalada` e `grelha._distancia_poligono`;
  `faixas_das_barras` e `intervalo_na_faixa` (PG.82) = o recorte dos vazios em `analitico/cargas.py` e o corte da RPU em
  `lajes/esforcos_rpu.py`; `obstaculos_do_texto` (PG.83), `linhas_do_texto` e `retangulos_do_texto` (PG.84) = o que o texto toca
  em `desenho/chamadas_tipicos.py` e na planta de cabos; `mindlin_somas` e `steinbrenner_formas` (SE.10e) = as somas da bacia de
  recalques em `fundacoes/interacao/fonte.py` e `bases.py`. Devolvem None
  quando a entrada não é float do Python (a referência faz a conta).

O resultado é igual bit a bit (tests/test_nucleo_rust.py compara as duas versões em milhares de casos). Sem a
biblioteca (não compilada, ou `ESTRUCTO_NUCLEO=python` no ambiente), tudo roda na referência em Python.

M12 (13/12/2026): as chamadas longas soltam a trava do Python (GIL) enquanto o núcleo conta (`soltar` em
nucleo/src/lib.rs): numa linha de fundo a partir de ~20 mil passos, na linha principal só em conta bem longa (a barra
do método geral e a verificação ELU inteiras sempre). Outras linhas do Python andam em paralelo durante a conta
(tests/test_nucleo_gil_m12.py).
"""
from __future__ import annotations

import os

_rs = None
if os.environ.get("ESTRUCTO_NUCLEO", "").strip().lower() != "python":
    try:
        import estructo_nucleo as _rs  # noqa: F401  (biblioteca compilada, opcional)
    except ImportError:          # sem a biblioteca: reserva em Python
        _rs = None

DISPONIVEL = _rs is not None
VERSAO = getattr(_rs, "VERSAO", None)


def modulo():
    """O módulo compilado, ou None quando a reserva em Python está em uso."""
    return _rs


# --- PG.R2 (11/12/2026): laços do numpy para a seção dos pilares ---------------------------------------------------
# A seção compilada (`SecaoNucleo`, integracao.esforcos) precisa de `v ** 3` e de `np.hypot` com o MESMO valor do numpy,
# que escolhe a rotina de potência conforme o processador (SVML com AVX-512 no Linux; a da biblioteca C nos demais).
# Por isso o núcleo chama o próprio laço `dd->d` do ufunc: o endereço sai da estrutura do ufunc (PyUFuncObject do
# numpy 2.x) e só é usado depois de conferido contra o próprio numpy em vetores de vários tamanhos.
_LACOS: object = ...


def _laco_do_ufunc(ufunc, nome: bytes, nin: int = 2):
    import ctypes as C

    import numpy as np
    base = id(ufunc)
    ints = [C.c_int.from_address(base + 16 + 4 * i).value for i in range(4)]
    if ints[:3] != [nin, 1, nin + 1]:
        return None
    funcoes = C.c_void_p.from_address(base + 32).value
    dados = C.c_void_p.from_address(base + 40).value
    ntipos = C.c_int.from_address(base + 48).value
    nome_c = C.c_void_p.from_address(base + 56).value
    tipos = C.c_void_p.from_address(base + 64).value
    if not (funcoes and tipos and nome_c and 0 < ntipos < 256) or C.string_at(nome_c) != nome:
        return None
    tab = C.string_at(tipos, (nin + 1) * ntipos)
    d = np.dtype("d").num
    for i in range(ntipos):
        if tab[(nin + 1) * i:(nin + 1) * (i + 1)] == bytes([d] * (nin + 1)):
            f = C.c_void_p.from_address(funcoes + 8 * i).value
            dd = C.c_void_p.from_address(dados + 8 * i).value if dados else None
            return (f, dd or 0) if f else None
    return None


def _confere(laco, ref, y: float) -> bool:
    import numpy as np
    rng = np.random.default_rng(20261211)
    for n in (1, 2, 3, 7, 8, 9, 15, 16, 17, 24, 31, 33, 72, 96, 127, 128, 129, 200, 777, 1000):
        for escala in (1e-6, 1e-2, 1.0, 1e3):
            x = rng.standard_normal(n) * escala
            r = np.asarray(_rs.laco_numpy(laco, x.tolist(), y), dtype=float)
            if not np.array_equal(r.view(np.uint64), ref(x, y).view(np.uint64)):
                return False
    return True


def lacos_numpy():
    """((potência), (hipotenusa)) do numpy para o núcleo da seção, ou None (seção fica no Python)."""
    global _LACOS
    if _LACOS is ...:
        _LACOS = None
        if _rs is not None and hasattr(_rs, "SecaoNucleo"):
            try:
                import numpy as np
                pot, hip = _laco_do_ufunc(np.power, b"power"), _laco_do_ufunc(np.hypot, b"hypot")
                if (pot and hip and _confere(pot, lambda x, y: x ** 3, 3.0)
                        and _confere(hip, lambda x, y: np.hypot(x, np.full_like(x, y)), 0.37)
                        and all(float(np.hypot(a, b)) == _rs.laco_numpy(hip, [a], b)[0]
                                for a, b in ((3.0, 4.0), (1e-300, 2e-300), (0.1, 0.7), (-2.5, 1e-9)))):
                    _LACOS = (pot, hip)
            except Exception:            # noqa: BLE001 (estrutura do numpy diferente: a seção fica no Python)
                _LACOS = None
    return _LACOS


# --- SE.10e (25/12/2026): logaritmo e arco tangente do numpy para a soma de Steinbrenner da bacia de recalques ---------
_LOG_ARCTAN: object = ...


def lacos_log_arctan():
    """(logaritmo, arco tangente) do numpy, os laços `d->d`, ou None (a bacia fica no Python)."""
    global _LOG_ARCTAN
    if _LOG_ARCTAN is ...:
        _LOG_ARCTAN = None
        if _rs is not None and hasattr(_rs, "steinbrenner_formas"):
            try:
                import numpy as np
                lacos = _laco_do_ufunc(np.log, b"log", 1), _laco_do_ufunc(np.arctan, b"arctan", 1)
                rng = np.random.default_rng(20261225)
                vetores = [10.0 ** rng.uniform(-9.0, 9.0, n) for n in (1, 2, 3, 7, 8, 9, 15, 16, 17, 31, 33, 127, 512, 1000)]
                if all(laco and np.array_equal(np.array(_rs.laco_numpy_1(laco, x.tolist())).view(np.uint64), f(x).view(np.uint64))
                       for laco, f in zip(lacos, (np.log, np.arctan)) for x in vetores):
                    _LOG_ARCTAN = lacos
            except Exception:            # noqa: BLE001 (estrutura do numpy diferente: a bacia fica no Python)
                _LOG_ARCTAN = None
    return _LOG_ARCTAN


# --- PG.46 (12/12/2026): Newton do equilíbrio dos pilares no núcleo -----------------------------------------------
# O Newton (`equilibrio._newton`) resolve o sistema 3×3 com `np.linalg.solve` e mede o resíduo com `x.dot(x)`. Para
# dar o mesmo número, o núcleo chama as MESMAS rotinas: o laço `dd->d` do gufunc `_umath_linalg.solve1` (LAPACK
# dgesv da OpenBLAS do numpy) e o `cblas_ddot` dessa OpenBLAS (o que o numpy chama num vetor float64 contíguo; a
# soma dele depende do processador). As duas são conferidas contra o próprio numpy antes do uso.
_LINALG: object = ...


def _ddot_da_openblas():
    import ctypes as C
    import glob

    import numpy as np
    pasta = os.path.join(os.path.dirname(os.path.dirname(np.__file__)), "numpy.libs")
    for arq in sorted(glob.glob(os.path.join(pasta, "*openblas64*"))):
        try:
            lib = C.CDLL(arq)
        except OSError:
            continue
        for nome in ("scipy_cblas_ddot64_", "cblas_ddot64_"):
            f = getattr(lib, nome, None)
            if f is not None:
                return C.cast(f, C.c_void_p).value
    return None


def _confere_linalg(solve, ddot) -> bool:
    import numpy as np
    rng = np.random.default_rng(20261212)
    for _ in range(3000):
        v = rng.standard_normal(3) * 10.0 ** rng.integers(-9, 9, 3)
        if _rs.ddot_numpy(ddot, v.tolist()) != float(v.dot(v)):
            return False
        a = rng.standard_normal((3, 3)) * 10.0 ** rng.integers(-6, 12, (3, 3))
        r = np.asarray(_rs.resolver_numpy(solve, a.ravel().tolist(), (-v).tolist()), dtype=float)
        if not np.array_equal(r.view(np.uint64), np.linalg.solve(a, -v).view(np.uint64)):
            return False
    return True


def lacos_linalg():
    """(solve, ddot) do numpy para o Newton no núcleo, ou None (o Newton fica no Python)."""
    global _LINALG
    if _LINALG is ...:
        _LINALG = None
        if _rs is not None and hasattr(_rs, "resolver_numpy") and lacos_numpy() is not None:
            try:
                import numpy.linalg._umath_linalg as u
                solve, ddot = _laco_do_ufunc(u.solve1, b"solve1"), _ddot_da_openblas()
                if solve and ddot and _confere_linalg(solve, ddot):
                    _LINALG = (solve, ddot)
            except Exception:            # noqa: BLE001 (numpy sem OpenBLAS própria ou estrutura diferente)
                _LINALG = None
    return _LINALG


# --- PG.47 (12/12/2026): curvatura da lei da seção dos pilares no núcleo -----------------------------------------
# `LeiSecao2D._curvatura` usa ainda `np.linalg.inv` (3×3) e `np.linalg.eigvalsh` (2×2, UPLO='L'): o núcleo chama os
# laços dos gufuncs `inv` e `eigvalsh_lo` do numpy (LAPACK da OpenBLAS do numpy), conferidos antes do uso.
_LEI: object = ...


def _confere_lei(inv, eigh) -> bool:
    import numpy as np
    rng = np.random.default_rng(20261213)
    for _ in range(3000):
        a = rng.standard_normal((3, 3)) * 10.0 ** rng.integers(-6, 12, (3, 3))
        r = np.asarray(_rs.inv_numpy(inv, a.ravel().tolist()), dtype=float)
        if not np.array_equal(r.view(np.uint64), np.linalg.inv(a).ravel().view(np.uint64)):
            return False
        f = rng.standard_normal((2, 2)) * 10.0 ** float(rng.integers(-9, 3))
        f = 0.5 * (f + f.T)
        e = np.asarray(_rs.eigvalsh_numpy(eigh, f.ravel().tolist()), dtype=float)
        if not np.array_equal(e.view(np.uint64), np.linalg.eigvalsh(f).view(np.uint64)):
            return False
    return True


def lacos_lei():
    """(solve, ddot, inv, eigvalsh) do numpy para a curvatura da lei no núcleo, ou None (fica no Python)."""
    global _LEI
    if _LEI is ...:
        _LEI = None
        base = lacos_linalg()
        if base is not None and hasattr(_rs, "LeiNucleo"):
            try:
                import numpy.linalg._umath_linalg as u
                inv, eigh = _laco_do_ufunc(u.inv, b"inv", 1), _laco_do_ufunc(u.eigvalsh_lo, b"eigvalsh_lo", 1)
                if inv and eigh and _confere_lei(inv, eigh):
                    _LEI = base + (inv, eigh)
            except Exception:            # noqa: BLE001
                _LEI = None
    return _LEI


# --- G1c (12/12/2026): a barra do método geral dos pilares no núcleo ---------------------------------------------
# `_BarraObliqua` usa `a @ z` e `b @ φ` (gufunc `matmul`, que chama a OpenBLAS do numpy), `np.linalg.solve` de m×m
# (gufunc `solve1`), `np.linalg.det` (gufunc `det`) e a norma `sqrt(x·x)` (cblas_ddot): o núcleo chama esses mesmos
# laços, conferidos aqui contra o numpy nos tamanhos da barra antes do uso.
_BARRA: object = ...


def _confere_barra(matmul, det, solve, ddot) -> bool:
    import numpy as np
    rng = np.random.default_rng(20261214)
    with np.errstate(all="ignore"):
        return _confere_barra_em(rng, matmul, det, solve, ddot)


def _confere_barra_em(rng, matmul, det, solve, ddot) -> bool:
    import numpy as np
    for m, k in ((62, 62), (31, 33), (30, 30), (15, 17), (14, 14), (7, 9), (3, 3), (1, 3), (2, 2), (94, 94)):
        for _ in range(40):
            a = rng.standard_normal((m, k)) * 10.0 ** float(rng.integers(-6, 6))
            x = rng.standard_normal(k) * 10.0 ** float(rng.integers(-6, 6))
            r = np.asarray(_rs.matvec_numpy(matmul, a.ravel().tolist(), m, k, x.tolist()), dtype=float)
            if not np.array_equal(r.view(np.uint64), (a @ x).view(np.uint64)):
                return False
            if _rs.ddot_numpy_n(ddot, x.tolist()) != float(x.dot(x)):
                return False
            if m == k:
                if _rs.det_numpy(det, a.ravel().tolist(), m) != float(np.linalg.det(a)):
                    return False
                s = np.asarray(_rs.solve_numpy(solve, a.ravel().tolist(), x.tolist(), m), dtype=float)
                if not np.array_equal(s.view(np.uint64), np.linalg.solve(a, x).view(np.uint64)):
                    return False
    return True


def lacos_barra():
    """(matmul, solve, det, ddot) do numpy para a barra do método geral no núcleo, ou None (fica no Python)."""
    global _BARRA
    if _BARRA is ...:
        _BARRA = None
        base = lacos_lei()
        if base is not None and hasattr(_rs, "BarraNucleo"):
            try:
                import numpy as np
                import numpy.linalg._umath_linalg as u
                mm, dt = _laco_do_ufunc(np.matmul, b"matmul"), _laco_do_ufunc(u.det, b"det", 1)
                if mm and dt and _confere_barra(mm, dt, base[0], base[1]):
                    _BARRA = (mm, base[0], dt, base[1])
            except Exception:            # noqa: BLE001
                _BARRA = None
    return _BARRA


# --- PG.77 (24/12/2026): produto escalar de vetores longos (a seção real da sapata, 2.001 pontos) -------------------
_DDOT: object = ...


def ddot_conferido():
    """O `cblas_ddot` da OpenBLAS do numpy, conferido contra o `@` de dois vetores também nos tamanhos longos (a rotina
    muda de laço conforme o tamanho), ou None (a conta fica no Python)."""
    global _DDOT
    if _DDOT is ...:
        _DDOT = None
        base = lacos_linalg()
        if base is not None and hasattr(_rs, "ddot_numpy_n"):
            import numpy as np
            rng = np.random.default_rng(20261224)
            xs = [rng.standard_normal(n) for n in (1, 5, 31, 33, 100, 401, 2000, 2001, 2001, 2001, 4001)]
            if all(_rs.ddot_numpy_n(base[1], x.tolist()) == float(x @ x.copy()) for x in xs):
                _DDOT = base[1]
    return _DDOT
