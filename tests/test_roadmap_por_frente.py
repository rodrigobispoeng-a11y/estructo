"""C1 (revisão do código, 10/12/2026): roadmap em um arquivo por frente e `docs/ROADMAP.md` como índice gerado.

Regras conferidas (sem lista de frentes copiada à mão):
- todo arquivo de `docs/roadmap/` segue `NN-<código>.md`, com número único, e começa por `## <título>`;
- `docs/ROADMAP.md` é exatamente o índice que `tools/roadmap.py --gerar` produz (quem cria frente nova regenera);
- `--proximo` acha o primeiro `[ ]` na ordem dos números (arquivos sintéticos em pasta temporária).
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]


def _ferramenta():
    spec = importlib.util.spec_from_file_location("roadmap_ferramenta", RAIZ / "tools" / "roadmap.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_arquivos_das_frentes_no_padrao():
    rm = _ferramenta()
    arqs = rm.arquivos()
    assert arqs, "docs/roadmap/ vazio"
    for p in arqs:
        assert rm.titulo(p)


def test_indice_e_o_gerado():
    rm = _ferramenta()
    assert rm.INDICE.read_text(encoding="utf-8") == rm.indice(), "rode: python tools/roadmap.py --gerar"


def test_proximo_segue_a_ordem_dos_numeros(tmp_path):
    rm = _ferramenta()
    (tmp_path / "02-b.md").write_text("## Fase B\n- [ ] B.1 segundo\n", encoding="utf-8")
    (tmp_path / "01-a.md").write_text("## Fase A\n- [x] A.1 feito\n  - [ ] A.1b sub-item aberto\n", encoding="utf-8")
    assert rm.proximo(tmp_path) == ("01-a.md", "- [ ] A.1b sub-item aberto")
    (tmp_path / "01-a.md").write_text("## Fase A\n- [x] A.1 feito\n", encoding="utf-8")
    assert rm.proximo(tmp_path) == ("02-b.md", "- [ ] B.1 segundo")


@pytest.mark.parametrize("nome, texto", [("3-c.md", "## C\n"), ("03-C.md", "## C\n"), ("03-c.md", "sem título\n")])
def test_nome_ou_titulo_fora_do_padrao_e_recusado(tmp_path, nome, texto):
    rm = _ferramenta()
    (tmp_path / nome).write_text(texto, encoding="utf-8")
    with pytest.raises(ValueError):
        rm.indice(tmp_path)


def test_numero_repetido_e_recusado(tmp_path):
    rm = _ferramenta()
    (tmp_path / "01-a.md").write_text("## A\n", encoding="utf-8")
    (tmp_path / "01-b.md").write_text("## B\n", encoding="utf-8")
    with pytest.raises(ValueError):
        rm.arquivos(tmp_path)
