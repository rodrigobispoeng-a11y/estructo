"""EM.13 (13/12/2026, Eng. Rodrigo: «Pode seguir com o acelerador»): o acelerador em C do reportlab (`rl_accel`, BSD)
instalado. O PDF da folha passava ~2 M números pelo `fp_str` em Python puro; com o acelerador, o reportlab usa o do C
sozinho. OBRA-3, 36 folhas: emissão 43–45 s → 41 s, os 30 PDF iguais aos de antes (fora a data e o ID).

Oráculo: as funções em Python puro do próprio reportlab (`_py_fp_str`, `_py_asciiBase85Encode`), que davam o PDF de
antes, com as mesmas entradas.
"""
from __future__ import annotations

import random

from reportlab.lib import rl_accel


def test_o_reportlab_usa_o_acelerador():
    import _rl_accel
    assert rl_accel.fp_str is _rl_accel.fp_str
    assert rl_accel.asciiBase85Encode is _rl_accel.asciiBase85Encode


def _entradas():
    sorteio = random.Random(6118)
    numeros = [0.0, -0.0, 1.0, -1.5, 0.5, 1e-7, 123456.789, 2.834645669291339, 841.8897637795275]
    numeros += [sorteio.uniform(-3000.0, 3000.0) for _ in range(5000)]
    return numeros, bytes(sorteio.randrange(256) for _ in range(4099))


_SEM_ACELERADOR = """
import sys, json, base64
sys.modules["_rl_accel"] = None                    # o reportlab cai nas funções em Python puro, como antes
sys.path.insert(0, sys.argv[1])
from tests.test_pdf_acelerador_em13 import _entradas
from reportlab.lib import rl_accel
assert not hasattr(rl_accel.fp_str, "__self__") and rl_accel.fp_str.__module__ == "reportlab.lib.rl_accel"
numeros, dados = _entradas()
print(json.dumps([[rl_accel.fp_str(x) for x in numeros], rl_accel.fp_str(*numeros[:6]),
                  base64.b64encode(rl_accel.asciiBase85Encode(dados).encode("latin-1")
                                   if isinstance(rl_accel.asciiBase85Encode(dados), str)
                                   else rl_accel.asciiBase85Encode(dados)).decode()]))
"""


def test_mesmos_numeros_e_mesmo_base85_que_o_python_puro():
    import base64
    import json
    import subprocess
    import sys
    from pathlib import Path
    raiz = str(Path(__file__).resolve().parents[1])
    saida = subprocess.run([sys.executable, "-c", _SEM_ACELERADOR, raiz], capture_output=True, text=True, check=True)
    puros, puro_varios, puro_b85 = json.loads(saida.stdout)
    numeros, dados = _entradas()
    assert [rl_accel.fp_str(x) for x in numeros] == puros
    assert rl_accel.fp_str(*numeros[:6]) == puro_varios
    b85 = rl_accel.asciiBase85Encode(dados)
    b85 = b85.encode("latin-1") if isinstance(b85, str) else b85
    assert base64.b64encode(b85).decode() == puro_b85
