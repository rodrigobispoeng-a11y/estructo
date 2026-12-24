"""Nenhuma chamada do programa com argumentos errados nem importação de nome inexistente (revisão do código, 24/12/2026).

O comando «Corte da piscina» ficou semanas caindo com TypeError sem que nenhum teste visse. Roda num processo à parte porque
importa todos os módulos do programa. Para ver os achados: `python tools/conferir_chamadas.py`."""
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def test_chamadas_e_importacoes_existem():
    r = subprocess.run([sys.executable, "tools/conferir_chamadas.py"], cwd=RAIZ, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]


def test_conferencia_acusa_chamada_errada(tmp_path, monkeypatch):
    """Um módulo com três erros conhecidos: argumento a mais, nome que não existe e importação que não existe."""
    sys.path.insert(0, str(RAIZ / "tools"))
    try:
        import conferir_chamadas as cc
    finally:
        sys.path.pop(0)
    pasta = tmp_path / "estructo_ensaio_chamadas"
    pasta.mkdir()
    (pasta / "__init__.py").write_text("")
    (pasta / "m.py").write_text("import math\n\ndef f(a):\n    return a\n\ndef g():\n    from math import nada_disso\n"
                                "    f(1)\n    f(1, 2)\n    return math.raiz(4)\n")
    monkeypatch.setattr(cc, "RAIZ", tmp_path)
    monkeypatch.syspath_prepend(str(tmp_path))
    chamadas, achados = cc.conferir([pasta.name])
    assert chamadas == 2 and len(achados) == 3
    assert any(":9 f(...)" in a for a in achados) and any("math.raiz" in a for a in achados)
