"""VI.11b2: partes do roteiro do Editor de Lajes Protendidas do TQS que não dependem do Windows."""
import importlib.util
from pathlib import Path

import pytest

ARQ = Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte" / "editor_protendidas.py"
_esp = importlib.util.spec_from_file_location("editor_protendidas", ARQ)
ep = importlib.util.module_from_spec(_esp)
_esp.loader.exec_module(ep)


@pytest.mark.parametrize("pasta, pode", [
    (r"C:\TQS\EST-OP-PROTENDIDAS-5\Tipo", True),
    (r"c:\tqs\est-op-protendidas-5\Tipo", True),
    (r"C:\TQS\OBRA\Tipo", False),
    (r"C:\TQS\OBRA\EST-COPIA", False),
    (r"C:\TQS\EST-X\..\OBRA\Tipo", False),
    (r"D:\EST-X\Tipo", False),
])
def test_so_grava_em_edificio_de_teste(pasta, pode):
    assert ep.edificio_permitido(pasta) is pode


def test_recusa_obra_antes_de_abrir_o_editor():
    with pytest.raises(ValueError):
        ep.EditorProtendidas(r"C:\TQS\OBRA\Tipo", 1)


def test_eixo_da_rpu_em_centimetros():
    assert ep.pontos_do_eixo([(0.0, 4.0), (24.0, 4.0)]) == [(0.0, 400.0), (2400.0, 400.0)]
