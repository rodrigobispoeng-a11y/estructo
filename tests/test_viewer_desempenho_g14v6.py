"""G14V.6 (10/12/2026): viewer mais leve e mais rápido em obra grande, com o MESMO desenho.

- A malha de todas as peças vai num bloco só, compactado sem perda (`geometria_compacta`): oráculo = os próprios
  float32 e índices de cada peça, que têm de voltar bit a bit, em Python e no JavaScript do viewer (`abrirGeo`).
- O desenho junta numa chamada só as peças seguidas da mesma cor; a igualdade pixel a pixel com o viewer anterior foi
  conferida no Chromium (OBRA-4 e Club House, 14 situações: giro, perto, dentro, topo, corte, seleção, transparência,
  cores por pavimento, sem arestas, ocultas), registrada em docs/progresso.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess

import numpy as np
import pytest

from estructo.bim.viewer import MODELO_HTML, geometria_compacta, pecas_da_geometria


def _malhas():
    rng = np.random.default_rng(6)
    cubo = ([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)],
            [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7)], [(0, 1), (1, 2), (4, 5)])
    torta = (rng.normal(0, 30, (40, 3)).tolist(), rng.integers(0, 40, (60, 3)).tolist(), [(3, 39), (0, 1)])
    vazia = ([(0.1, 0.2, 0.3)], [], [])
    return [cubo, torta, vazia, cubo]


def test_geometria_compacta_volta_sem_perda():
    malhas = _malhas()
    dados = {"pecas": [{"nv": len(v), "ni": 3 * len(t), "na": 2 * len(a)} for v, t, a in malhas],
             "geo": geometria_compacta(malhas)}
    for (v, t, a), (v2, t2, a2) in zip(malhas, pecas_da_geometria(dados)):
        assert np.array_equal(v2, np.asarray(v, dtype=np.float32))
        assert np.array_equal(t2, np.asarray(t, dtype=np.int64).reshape(-1))
        assert np.array_equal(a2, np.asarray(a, dtype=np.int64).reshape(-1))


@pytest.mark.skipif(shutil.which("node") is None, reason="sem Node para rodar o JS do viewer")
def test_javascript_do_viewer_le_o_mesmo_bloco():
    malhas = _malhas()
    pecas = [{"nv": len(v), "ni": 3 * len(t), "na": 2 * len(a)} for v, t, a in malhas]
    D = {"pecas": pecas, "geo": geometria_compacta(malhas)}
    js = re.search(r"// <abrirGeo>\n(.*?)// </abrirGeo>", MODELO_HTML.read_text(encoding="utf-8"), re.S).group(1)
    prog = js + f"\nconst D={json.dumps(D)};\nabrirGeo(D).then(()=>console.log(JSON.stringify(D.pecas.map(p=>" \
        "[Array.from(p._v),Array.from(p._ix),Array.from(p._a)]))));"
    saida = json.loads(subprocess.run(["node", "-e", prog], capture_output=True, text=True, check=True).stdout)
    for (v, t, a), (v2, t2, a2) in zip(malhas, saida):
        assert np.array_equal(np.asarray(v2, dtype=np.float32), np.asarray(v, dtype=np.float32).reshape(-1))
        assert t2 == np.asarray(t, dtype=np.int64).reshape(-1).tolist() and a2 == np.asarray(a).reshape(-1).tolist()


def test_viewer_so_comeca_depois_da_geometria():
    html = MODELO_HTML.read_text(encoding="utf-8")
    # o script do viewer roda depois de abrirGeo (texto do #viewer-js), e sem a malha de cada peça em base64
    assert '<script type="text/plain" id="viewer-js">' in html and "abrirGeo(D).then(" in html
    assert "b64(p.v" not in html and "gl.drawArrays(gl.TRIANGLES,p.t0,fim-p.t0)" in html
