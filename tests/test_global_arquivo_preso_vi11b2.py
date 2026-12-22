"""VI.11b2: o arquivo das grelhas preso por instantes (antivírus do Windows) não derruba o pórtico do global."""
import builtins

import pytest

from estructo import execucao_global as eg


def _abrir_preso(monkeypatch, vezes):
    original, falhas = builtins.open, []

    def abrir(nome, modo="r", *a, **k):
        if str(nome).endswith("grelhas.pk") and "r" in modo and len(falhas) < vezes:
            falhas.append(1)
            raise PermissionError(13, "Permission denied", str(nome))
        return original(nome, modo, *a, **k)
    monkeypatch.setattr(builtins, "open", abrir)
    return falhas


def test_arquivo_preso_por_instantes_e_lido(tmp_path, monkeypatch):
    caminho = str(tmp_path / "grelhas.pk")
    eg._entregar_grelhas(caminho, [("Tipo", 1.5)])
    monkeypatch.setattr(eg, "ESPERA_DAS_GRELHAS", 0.001)
    falhas = _abrir_preso(monkeypatch, 3)
    assert eg._esperar_grelhas(caminho) == [("Tipo", 1.5)] and len(falhas) == 3


def test_arquivo_preso_para_sempre_sobe_o_erro(tmp_path, monkeypatch):
    caminho = str(tmp_path / "grelhas.pk")
    eg._entregar_grelhas(caminho, [1])
    monkeypatch.setattr(eg, "ESPERA_DAS_GRELHAS", 0.001)
    monkeypatch.setattr(eg, "ESPERA_DO_ARQUIVO_PRESO", 0.02)
    _abrir_preso(monkeypatch, 10**9)
    with pytest.raises(PermissionError):
        eg._esperar_grelhas(caminho)
