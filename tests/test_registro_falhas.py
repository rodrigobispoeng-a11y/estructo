"""Registro de falhas e marcador de sessão (estabilidade, 28/11/2026; `estructo_ui.registro_falhas`)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time

from estructo_ui import registro_falhas as rf


def _registro(tmp_path):
    return rf.RegistroDeFalhas(tmp_path / "registro")


def test_excecao_da_interface_vai_ao_arquivo_do_dia_e_avisa(tmp_path):
    r = _registro(tmp_path).instalar(qt=False)
    avisos = []
    r.ao_erro = lambda resumo, caminho: avisos.append((resumo, caminho))
    try:
        assert sys.excepthook == r._excepthook           # ligado (o pytest-qt tem o seu; não o chamamos aqui)
        try:
            raise ValueError("teste de falha")
        except ValueError:
            r.registrar_excecao(*sys.exc_info())
    finally:
        r.desinstalar()
    texto = r.arquivo_do_dia.read_text(encoding="utf-8")
    assert "Erro inesperado (linha da interface)" in texto
    assert "ValueError: teste de falha" in texto and "Traceback" in texto
    assert avisos == [("ValueError: teste de falha", str(r.arquivo_do_dia))]


def test_excecao_de_outra_linha_tambem(tmp_path):
    r = _registro(tmp_path).instalar(qt=False)
    try:
        t = threading.Thread(target=lambda: 1 / 0, name="calculo-teste")
        t.start()
        t.join()
    finally:
        r.desinstalar()
    texto = r.arquivo_do_dia.read_text(encoding="utf-8")
    assert "Erro inesperado (linha calculo-teste)" in texto and "ZeroDivisionError" in texto


def test_desinstalar_devolve_os_ganchos(tmp_path):
    antes = (sys.excepthook, threading.excepthook)
    r = _registro(tmp_path).instalar(qt=False)
    assert sys.excepthook != antes[0]
    r.desinstalar()
    assert (sys.excepthook, threading.excepthook) == antes


def test_aviso_que_falha_nao_derruba(tmp_path):
    r = _registro(tmp_path)

    def ruim(*_):
        raise RuntimeError("aviso quebrado")

    r.ao_erro = ruim
    try:
        raise KeyError("x")
    except KeyError:
        assert r.registrar_excecao(*sys.exc_info()) == r.arquivo_do_dia


def test_registros_antigos_sao_apagados(tmp_path):
    r = _registro(tmp_path)
    r.pasta.mkdir(parents=True)
    velho, novo = r.pasta / "estructo-2026-01-01.log", r.pasta / "estructo-2026-11-27.log"
    velho.write_text("x")
    novo.write_text("y")
    antigo = time.time() - 40 * 86400
    os.utime(velho, (antigo, antigo))
    assert r.apagar_antigos(30) == 1
    assert not velho.exists() and novo.exists()


def test_fechamento_normal_apaga_o_marcador(tmp_path):
    r = _registro(tmp_path)
    r.abrir_sessao()
    r.atualizar_sessao(projeto="C:/obra.estr", recuperacao="C:/rec/obra.estr")
    dados = json.loads(r.marcador.read_text(encoding="utf-8"))
    assert dados["pid"] == os.getpid() and dados["projeto"] == "C:/obra.estr"
    assert r.sessao_anterior_interrompida() is None           # o processo do marcador está vivo (este)
    r.fechar_sessao()
    assert not r.marcador.exists()
    assert rf.RegistroDeFalhas(r.pasta).sessao_anterior_interrompida() is None


def test_marcador_de_processo_que_morreu_e_sessao_interrompida(tmp_path):
    """Oráculo: um processo filho grava o marcador e termina sem o fechamento normal (`os._exit`, como uma queda)."""
    pasta = tmp_path / "registro"
    codigo = ("import os, sys; sys.path.insert(0, sys.argv[2]); from estructo_ui import registro_falhas as rf; "
              "r = rf.RegistroDeFalhas(sys.argv[1]); r.abrir_sessao(); "
              "r.atualizar_sessao(projeto='D:/obras/A.estr', recuperacao='R.estr'); os._exit(3)")
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    subprocess.run([sys.executable, "-c", codigo, str(pasta), raiz], check=False, timeout=120)
    s = rf.RegistroDeFalhas(pasta).sessao_anterior_interrompida()
    assert s is not None
    assert (s.projeto, s.recuperacao) == ("D:/obras/A.estr", "R.estr") and s.inicio and s.ultima_atividade


def test_faulthandler_escreve_no_arquivo_das_quedas_nativas(tmp_path):
    """Queda nativa de verdade num processo filho (`faulthandler._sigsegv`): o rastro fica no arquivo."""
    pasta = tmp_path / "registro"
    codigo = ("import sys; sys.path.insert(0, sys.argv[2]); from estructo_ui import registro_falhas as rf; "
              "rf.RegistroDeFalhas(sys.argv[1]).instalar(qt=False); import faulthandler; faulthandler._sigsegv()")
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    p = subprocess.run([sys.executable, "-c", codigo, str(pasta), raiz], check=False, timeout=120,
                       capture_output=True)
    assert p.returncode != 0
    texto = (pasta / rf.NATIVAS).read_text(encoding="utf-8")
    assert "sessão iniciada" in texto and ("Segmentation fault" in texto or "access violation" in texto.lower()
                                            or "Fatal Python error" in texto)


def test_garantir_saidas_sem_console(tmp_path, monkeypatch):
    """Queda de 01/12/2026: pelo atalho (pythonw.exe) sys.stdout/stderr valem None e o import do Dr.Jit derruba o
    programa ao escrever um aviso. O app.py dá um destino às saídas antes de tudo; o registro as passa ao arquivo."""
    import sys

    from estructo_ui import registro_falhas as rf
    monkeypatch.setattr(rf, "_SUBSTITUTAS", {})
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)
    assert rf.garantir_saidas() == ["stdout", "stderr"]
    assert sys.stdout is not None and sys.stderr is not None
    print("aviso", file=sys.stderr)                         # não falha
    destino = tmp_path / rf.SAIDA
    assert rf.garantir_saidas(destino) == ["stdout", "stderr"]
    print("jitc_llvm_init(): aviso do Dr.Jit", file=sys.stderr)
    sys.stderr.flush()
    assert "aviso do Dr.Jit" in destino.read_text(encoding="utf-8")
    sys.stdout.close()
    sys.stderr.close()


def test_garantir_saidas_respeita_console(monkeypatch):
    """Com console (python.exe), as saídas do processo não são trocadas."""
    import io
    import sys

    from estructo_ui import registro_falhas as rf
    monkeypatch.setattr(rf, "_SUBSTITUTAS", {})
    out, err = io.StringIO(), io.StringIO()
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(sys, "stderr", err)
    assert rf.garantir_saidas("qualquer.log") == []
    assert sys.stdout is out and sys.stderr is err
