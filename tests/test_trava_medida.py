"""Trava de medida no notebook (tools/ci/trava_medida.py, 24/12/2026): os lentos esperam a medida terminar."""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "ci"))
import trava_medida as tm  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]


def test_sem_trava_roda_na_hora(tmp_path):
    dormiu = []
    assert tm.esperar("abc", tmp_path / "t.lock", main=lambda: "abc", dormir=dormiu.append, log=lambda s: None) == "rodar"
    assert dormiu == []


def test_espera_ate_a_medida_apagar_a_trava(tmp_path):
    arq = tm.criar("PG.70", tmp_path / "t.lock")
    voltas = []

    def dormir(s):
        voltas.append(s)
        if len(voltas) == 3:
            tm.apagar(arq)
    assert tm.esperar("abc", arq, main=lambda: "abc", dormir=dormir, log=lambda s: None) == "rodar"
    assert voltas == [tm.PAUSA_S] * 3


def test_main_que_andou_pula_estes_lentos(tmp_path):
    arq = tm.criar("PG.70", tmp_path / "t.lock")
    shas = iter(["abc", "def"])
    assert tm.esperar("abc", arq, main=lambda: next(shas), dormir=lambda s: None, log=lambda s: None) == "pular"
    assert arq.exists()                                       # a trava é da medida; o CI nunca apaga


def test_main_ilegivel_so_a_trava_decide(tmp_path):
    arq = tm.criar("", tmp_path / "t.lock")
    voltas = []

    def dormir(s):
        voltas.append(s)
        tm.apagar(arq)
    assert tm.esperar("abc", arq, main=lambda: None, dormir=dormir, log=lambda s: None) == "rodar"
    assert len(voltas) == 1


def test_trava_vencida_nao_prende_o_ci(tmp_path):
    arq = tm.criar("caiu sem apagar", tmp_path / "t.lock")
    velho = time.time() - tm.VALIDADE_S - 1
    os.utime(arq, (velho, velho))
    assert tm.esperar("abc", arq, main=lambda: "abc", dormir=lambda s: 1 / 0, log=lambda s: None) == "rodar"


def test_travar_apaga_mesmo_com_erro(tmp_path):
    arq = tmp_path / "t.lock"
    try:
        with tm.travar("x", arq):
            assert tm.valida(arq)
            raise RuntimeError
    except RuntimeError:
        pass
    assert not arq.exists()


def test_cli_grava_pular_no_github_output(tmp_path, monkeypatch):
    monkeypatch.setenv("ESTRUCTO_TRAVA_MEDIDA", str(tmp_path / "t.lock"))
    saida = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(saida))
    assert tm.principal(["--criar", "PG.70"]) == 0
    monkeypatch.setattr(tm.esperar, "__defaults__", (None, lambda: "def", lambda s: None, lambda s: None))
    assert tm.principal(["--esperar", "abc"]) == 0
    assert saida.read_text(encoding="utf-8") == "pular=1\n"
    assert tm.principal(["--apagar"]) == 0
    assert not (tmp_path / "t.lock").exists()


def test_job_dos_lentos_espera_a_trava_antes_dos_testes():
    texto = (RAIZ / ".github" / "workflows" / "testes.yml").read_text(encoding="utf-8")
    passo = texto.index("tools\\\\ci\\\\trava_medida.py --esperar")
    assert passo < texto.index("name: pytest (main, lentos)")
    for nome in ("name: pytest (main, lentos)", "name: pytest (main, lentos seriais)"):
        trecho = texto[texto.index(nome):texto.index(nome) + 200]
        assert "steps.trava.outputs.pular != '1'" in trecho
