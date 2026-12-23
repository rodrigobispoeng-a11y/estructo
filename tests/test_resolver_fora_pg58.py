"""PG.58 (23/12/2026): o pórtico grande resolvido num processo só dele. Oráculo: a mesma conta no próprio processo."""
import multiprocessing
import os
import subprocess
import sys
import textwrap
import time

import pytest

from estructo.analitico.solver import nucleo, resolver_fora


def _igual(a, b):
    assert a[0].hash == b[0].hash and a[1] == b[1] and list(a[1]) == list(b[1])
    assert repr(a[1:]) == repr(b[1:])
    for nome in ("enrijecido", "vtn"):
        x, y = getattr(a, nome), getattr(b, nome)
        assert (x is None) == (y is None)
        if x is not None:
            assert x[0].hash == y[0].hash and repr(x[1]) == repr(y[1])


def test_portico_com_enrijecido_e_vtn_igual_ao_resolvido_aqui(monkeypatch, tmp_path):
    from tests.test_grelha_cobertura_obra2_vi10b3l import _transicao

    from estructo.analitico import grelha
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed, *_ = _transicao()
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    idas = []
    original = resolver_fora._num_processo
    monkeypatch.setattr(resolver_fora, "_num_processo", lambda s, c: idas.append(c) or original(s, c))

    def rodar():
        with grelha.mesas_guardadas():
            return pm.portico_resolvido(proj, ed, soltar_grelhas=True)
    aqui = rodar()
    with resolver_fora.ligado():
        rodar()
        assert idas == []                                    # pórtico pequeno: fica no processo
        monkeypatch.setattr(nucleo, "FATOR_GRANDE", 1)
        fora = rodar()
    assert idas[0] is None and aqui.enrijecido is not None
    assert len(idas) == 4 + (aqui.vtn is not None)           # duas voltas: casos e enrijecido em cada uma, e o VTN
    _igual(aqui, fora)
    assert not list(tmp_path.iterdir())
    assert multiprocessing.active_children() == []


def test_erro_do_solver_chega_igual(monkeypatch):
    from dataclasses import replace

    from test_pilar_nascendo_normal_s13c import _caso

    from estructo.analitico.solver import snapshot as ss
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.analitico import contrato as ct
    proj, ed, *_ = _caso()
    snap = pm.portico_resolvido(proj, ed, extras=False)[0]
    solto = ct.com_hash(replace(snap, vinculos=()))
    with pytest.raises((ss.Bloqueado, nucleo.Mecanismo)) as aqui:
        resolver_fora.casos_do_portico(solto)
    monkeypatch.setattr(nucleo, "FATOR_GRANDE", 1)
    with resolver_fora.ligado(), pytest.raises(type(aqui.value)) as fora:
        resolver_fora.casos_do_portico(solto)
    assert str(fora.value) == str(aqui.value)


def test_processo_sai_quando_o_pai_e_terminado(tmp_path):
    """O Cancelar termina o processo do pórtico sem aviso: o que ele abriu não pode ficar rodando sozinho."""
    pid = tmp_path / "pid"
    roteiro = tmp_path / "pai.py"
    roteiro.write_text(textwrap.dedent(f"""
        import multiprocessing, os, time
        from concurrent.futures import ProcessPoolExecutor
        from estructo.analitico.solver import resolver_fora
        if __name__ == "__main__":
            ex = ProcessPoolExecutor(1, mp_context=multiprocessing.get_context("spawn"),
                                     initializer=resolver_fora._iniciar)
            filho = ex.submit(os.getpid).result()
            ex.submit(time.sleep, 600)
            with open({str(pid)!r} + ".tmp", "w") as f:
                f.write(str(filho))
            os.replace({str(pid)!r} + ".tmp", {str(pid)!r})
            time.sleep(600)
        """), encoding="utf-8")
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    pai = subprocess.Popen([sys.executable, str(roteiro)], env={**os.environ, "PYTHONPATH": raiz})
    try:
        _esperar(pid.exists, 60)
        filho = int(pid.read_text())
        assert _vivo(filho)
    finally:
        pai.kill()
        pai.wait()
    _esperar(lambda: not _vivo(filho), 30)


def _esperar(condicao, limite):
    fim = time.monotonic() + limite
    while not condicao():
        assert time.monotonic() < fim
        time.sleep(0.1)


def _vivo(pid: int) -> bool:
    if sys.platform == "win32":
        import ctypes
        k32 = ctypes.windll.kernel32
        k32.OpenProcess.restype = ctypes.c_void_p
        k32.WaitForSingleObject.argtypes = k32.CloseHandle.argtypes = None
        h = k32.OpenProcess(0x100000, False, pid)           # SYNCHRONIZE
        if not h:
            return False
        try:
            return k32.WaitForSingleObject(ctypes.c_void_p(h), 0) == 0x102      # WAIT_TIMEOUT
        finally:
            k32.CloseHandle(ctypes.c_void_p(h))
    try:
        with open(f"/proc/{pid}/stat", encoding="ascii", errors="replace") as f:
            return f.read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False
