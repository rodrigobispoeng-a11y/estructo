"""PG.58 (23/12/2026): o pórtico grande em etapas, cada uma num processo novo. Oráculo: o caminho de sempre, num processo
só (`pilares_do_modelo.portico_resolvido`)."""
import multiprocessing
import os
import pickle
import subprocess
import sys
import textwrap
import time

import pytest

from estructo.analitico import grelha
from estructo.analitico.solver import nucleo
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.aplicacoes import portico_em_etapas as pe


def _igual(a, b):
    assert a[0].hash == b[0].hash and list(a[1]) == list(b[1])
    assert repr(a[1:]) == repr(b[1:]) and a.com_extras == b.com_extras
    assert a.transferido[0].hash == b.transferido[0].hash and a.transferido[1] == b.transferido[1]
    for nome in ("enrijecido", "vtn"):
        x, y = getattr(a, nome), getattr(b, nome)
        assert (x is None) == (y is None), nome
        if x is not None:
            assert x[0].hash == y[0].hash and x[0] == y[0] and repr(x[1]) == repr(y[1])



@pytest.fixture
def temporarios(monkeypatch, tmp_path):
    pasta = tmp_path / "temporarios"
    pasta.mkdir()
    monkeypatch.setattr("tempfile.tempdir", str(pasta))
    yield pasta
    assert not list(pasta.iterdir())
    assert multiprocessing.active_children() == []


def _nos_dois_caminhos(proj, ed, extras, tmp_path, monkeypatch):
    with grelha.mesas_guardadas():
        inteiro = pm.portico_resolvido(proj, ed, extras=extras, soltar_grelhas=True)
    arquivo = str(tmp_path / "portico.pk")
    with grelha.mesas_guardadas():
        assert not pe.resolvido(proj, ed, "pilares", extras, None, arquivo)             # pequeno: neste processo
    _igual(inteiro, pe._ler(arquivo))
    monkeypatch.setattr(nucleo, "FATOR_GRANDE", 1)
    with grelha.mesas_guardadas():
        assert pe.resolvido(proj, ed, "pilares", extras, None, arquivo)
        assert not [k for k in grelha._MESAS.guardados if grelha._da_grelha(k)]
    em_etapas = pe._ler(arquivo)
    _igual(inteiro, em_etapas)
    return em_etapas


@pytest.mark.parametrize("juntos", (1, 3))
def test_duas_voltas_enrijecido_e_vtn(monkeypatch, tmp_path, temporarios, juntos):
    from tests.test_grelha_cobertura_obra2_vi10b3l import _transicao
    proj, ed, *_ = _transicao()
    assert pm._normal_na_transferencia(proj, ed)
    monkeypatch.setattr(pe, "quantos_juntos", lambda _volta, faltam: min(juntos, faltam))
    p = _nos_dois_caminhos(proj, ed, True, tmp_path, monkeypatch)
    assert p.enrijecido is not None and p.vtn is not None
    # os três pórticos continuam a dividir as cargas e os casos que não mudam, como no processo só
    assert p.vtn[0].cargas is p[0].cargas and p.enrijecido[0].cargas is p[0].cargas


def test_uma_volta_sem_extras(monkeypatch, tmp_path, temporarios):
    from test_pilar_nascendo_normal_s13c import _caso

    from estructo.modelo import Criterio
    proj, ed, *_ = _caso()
    proj.criterios.append(Criterio("grelha_transferencia_normal_portico", 0.0, "edifício", ed.id))
    assert not pm._normal_na_transferencia(proj, ed)
    p = _nos_dois_caminhos(proj, ed, False, tmp_path, monkeypatch)
    assert p.enrijecido is None and p.vtn is None


def test_sem_normal_a_primeira_volta_fica(monkeypatch, tmp_path, temporarios):
    """A 1ª volta serve de pórtico: o principal e o enrijecido dela não se resolvem de novo."""
    from tests.test_grelha_cobertura_obra2_vi10b3l import _transicao
    proj, ed, *_ = _transicao()
    monkeypatch.setattr(pe, "_montar_segunda", _sem_segunda)
    feitas = []
    original = pe._Etapas.partes
    monkeypatch.setattr(pe._Etapas, "partes", lambda self, volta, feitas_, nomes, prefixo: (
        feitas.append([n for n in nomes if n not in feitas_]), original(self, volta, feitas_, nomes, prefixo)))
    monkeypatch.setattr(nucleo, "FATOR_GRANDE", 1)
    arquivo = str(tmp_path / "p.pk")
    with grelha.mesas_guardadas():
        pe.resolvido(proj, ed, "pilares", True, None, arquivo)
    assert feitas == [["principal", "enrijecido"], ["vtn"]]
    with grelha.mesas_guardadas():
        volta1 = pm._portico_resolvido(proj, ed, "pilares", True, True, None)
    _igual(volta1, pe._ler(arquivo))


def _sem_segunda(*_a):
    return False


def test_segunda_volta_em_outro_processo_nao_refaz_a_primeira(monkeypatch, tmp_path):
    """O contexto lido do arquivo, para uma cópia do modelo (como a do outro processo), vale o mesmo que o da memória: a 2ª
    volta gera, carrega e resolve as mesmas grelhas que geraria aqui. Oráculo: a contagem no próprio processo."""
    from tests.test_grelha_cobertura_obra2_vi10b3l import _transicao

    from estructo.analitico import cargas, portico, transferencia
    from estructo.analitico.solver import snapshot as ss
    from estructo.modelo import revisoes
    contas = []
    for mod, nome in ((grelha, "gerar"), (cargas, "carregar_grelha"), (ss, "resolver_snapshot"), (portico, "gerar"),
                      (revisoes, "calcular_hash"), (transferencia, "_com_hiperestatico"), (transferencia, "_giros_da_laje"),
                      (transferencia, "_transferir_grelha")):
        monkeypatch.setattr(mod, nome, lambda *a, f=getattr(mod, nome), nome=nome, **k: contas.append(nome) or f(*a, **k))

    modelo = _transicao()

    def segunda(em_arquivo):
        proj, ed = modelo[:2]
        with grelha.mesas_guardadas():
            carregado = {}
            montado = pm.montar_volta(proj, ed, "pilares", False, None, None, carregado)
            normais = pm.normais_da_volta(proj, ed, pm.resolver_volta(proj, ed, montado, False))[0]
            if em_arquivo:
                grelha.contexto_no_arquivo(ed, str(tmp_path / "c"))
                assert grelha._MESAS.guardados == {}
                proj, carregado = pickle.loads(pickle.dumps((proj, carregado)))
                ed = proj.edificios[0]
                grelha._MESAS_DO_PROCESSO.clear()
                grelha.contexto_do_arquivo(ed, str(tmp_path / "c"))
            contas.clear()
            return pm.montar_volta(proj, ed, "pilares", True, normais, carregado=carregado)[0].hash, list(contas)
    aqui = segunda(False)
    assert "_transferir_grelha" in aqui[1] and "_giros_da_laje" not in aqui[1]
    assert segunda(True) == aqui


def test_erro_do_solver_chega_igual(monkeypatch, tmp_path, temporarios):
    from dataclasses import replace

    from test_pilar_nascendo_normal_s13c import _caso

    from estructo.analitico import contrato as ct
    from estructo.analitico.solver import snapshot as ss
    proj, ed, *_ = _caso()
    original = pm.montar_volta

    def solto(*a, **k):
        snap, *resto = original(*a, **k)
        return ct.com_hash(replace(snap, vinculos=())), *resto
    monkeypatch.setattr(pm, "montar_volta", solto)
    with grelha.mesas_guardadas(), pytest.raises((ss.Bloqueado, nucleo.Mecanismo)) as aqui:
        pm.portico_resolvido(proj, ed)
    monkeypatch.setattr(nucleo, "FATOR_GRANDE", 1)
    with grelha.mesas_guardadas(), pytest.raises(type(aqui.value)) as em_etapas:
        pe.resolvido(proj, ed, "pilares", True, None, str(tmp_path / "p.pk"))
    assert str(em_etapas.value) == str(aqui.value)


def test_quantos_juntos(monkeypatch, tmp_path):
    volta = tmp_path / "v"
    volta.write_bytes(b"")
    monkeypatch.setattr(os.path, "getsize", lambda _c: 200 * 2**20)               # pico de 5.000 MB
    for livre, n in ((None, 1), (4000.0, 1), (16000.0, 1), (17000.0, 2), (64000.0, 3)):      # 60 % da livre
        monkeypatch.setattr(pe.pt, "memoria_livre_mb", lambda livre=livre: livre)
        assert pe.quantos_juntos(str(volta), 3) == n


def test_global_igual_com_o_portico_em_etapas(monkeypatch):
    from test_global_rapido_pg23 import _vigas_iguais
    from test_pilar_nascendo_normal_s13c import _caso

    from estructo import execucao_global as eg
    proj, ed, *_ = _caso()
    normal = eg.executar(proj, ed, eg.DIMENSIONAR["vigas"], processos=3)
    monkeypatch.setattr(nucleo, "FATOR_GRANDE", 1)          # o processo do pórtico nasce deste por fork (Linux)
    etapas = eg.executar(proj, ed, eg.DIMENSIONAR["vigas"], processos=3)
    assert normal.ok and etapas.ok, (etapas.erros, etapas.erros_vigas)
    _vigas_iguais(normal, etapas)


def test_processo_sai_quando_o_pai_e_terminado(tmp_path):
    """O Cancelar termina o processo do pórtico sem aviso: o que ele abriu não pode ficar rodando sozinho."""
    pid = tmp_path / "pid"
    roteiro = tmp_path / "pai.py"
    roteiro.write_text(textwrap.dedent(f"""
        import os, time
        from estructo.aplicacoes import portico_em_etapas as pe
        if __name__ == "__main__":
            ex = pe._Etapas(None, "")._executor(1)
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


def test_portico_viaja_sem_os_indices_guardados():
    """PG.58: os índices e as contas guardados no snapshot ficam em quem os fez; quem o recebe tem os mesmos campos,
    refaz os índices e chega aos mesmos esforços e ao mesmo γz."""
    from estructo.analitico import combinacoes as cm
    from estructo.analitico import desaprumo as de

    from test_pilar_nascendo_normal_s13c import _caso
    proj, ed, *_ = _caso()
    p = pm.portico_resolvido(proj, ed, extras=False)
    snap, resultados, combinacoes = p[0], p[1], p[2]

    def contas(snap, resultados):
        c = combinacoes[0]
        r = next(iter(resultados.values()))
        estacoes = [cm.Estacao(b.id, x, "esq") for b in snap.barras for x in (0.0, 0.1)]
        return repr(([cm.esforcos_na_estacao(snap, r, e) for e in estacoes], de.gama_z(snap, resultados, c)))
    antes = contas(snap, resultados)
    assert {"_indice_nos", "_indice_combinacoes", "_geometria_gz"} <= set(snap.__dict__)
    s2, r2 = pickle.loads(pickle.dumps((snap, resultados), pickle.HIGHEST_PROTOCOL))
    assert set(s2.__dict__) == set(snap.__dataclass_fields__)
    assert s2 == snap and s2.hash == snap.hash
    assert contas(s2, r2) == antes
