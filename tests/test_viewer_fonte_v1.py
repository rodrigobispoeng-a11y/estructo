"""Revisão do código, item V1 (10/12/2026): o `viewer.html` é a concatenação dos arquivos de `bim/viewer/fonte/`.

Quem muda o viewer muda a fonte e roda `python tools/montar_viewer.py`; este teste pega o esquecimento.
"""

import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def _montador():
    spec = importlib.util.spec_from_file_location("montar_viewer", RAIZ / "tools" / "montar_viewer.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_viewer_html_e_a_fonte_montada_byte_a_byte():
    m = _montador()
    assert m.SAIDA.read_bytes() == m.montar().encode("utf-8")


def test_partes_em_ordem_e_sem_numero_repetido():
    nomes = [p.name for p in _montador().partes()]
    numeros = [n.split("-", 1)[0] for n in nomes]
    assert len(set(numeros)) == len(numeros) and numeros == sorted(numeros)
    assert nomes[0].endswith(".html") and nomes[-1].endswith(".html")
    assert len(nomes) >= 10


def test_esc_do_viewer_nao_e_mais_sombreado():
    """V2: a função `tubos` tinha uma variável local `esc` (produto escalar) com o mesmo nome do `esc` global que
    escapa HTML; quem escrevesse texto ali dentro escaparia com a conta errada."""
    html = (RAIZ / "estructo" / "bim" / "viewer" / "viewer.html").read_text(encoding="utf-8")
    assert html.count("const esc=") == 1
    assert "esc=(a,b)=>" not in html and "prodEscalar=(a,b)=>" in html
