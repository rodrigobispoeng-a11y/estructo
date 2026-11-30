"""Q.8b9: cores das vistas do bloco (planta, cortes, 3D, lançamento) vêm dos tokens do tema e trocam com ele."""
from __future__ import annotations

import pathlib
import re

import pytest

pytest.importorskip("PySide6")

from estructo_ui import tema  # noqa: E402

RAIZ = pathlib.Path(__file__).resolve().parents[1] / "estructo_ui" / "blocos"


@pytest.mark.parametrize("arquivo", ["planta_bloco.py", "vista3d_bloco.py", "lancamento.py"])
def test_sem_cor_de_fundo_escrita_a_mao(arquivo):
    """QColor com números e as constantes COR_BLOCO/COR_PILAR/COR_ESTACA saíram dos módulos (ficam as cores com
    significado de engenharia: compressão, tração, classes dos nós, aproveitamento)."""
    txt = (RAIZ / arquivo).read_text(encoding="utf-8")
    assert not re.search(r"QColor\(\d", txt)
    assert not re.search(r"COR_(BLOCO|PILAR|ESTACA)\b", txt)
    assert "SetBackground(0." not in txt


def test_tokens_do_bloco_nos_dois_temas():
    nomes = [n for n in vars(tema.Cores()) if n.startswith("bloco_")]
    assert len(nomes) == 9
    for n in nomes:
        claro, escuro = getattr(tema.TEMAS["claro"], n), getattr(tema.TEMAS["escuro"], n)
        assert re.fullmatch(r"#[0-9A-F]{6}", claro) and re.fullmatch(r"#[0-9A-F]{6}", escuro)
        assert claro != escuro
    assert tema.rgb("#FF8000") == pytest.approx((1.0, 128 / 255, 0.0))


def test_vista3d_usa_o_fundo_do_tema(qtbot):
    from estructo_ui.blocos.vista3d_bloco import Vista3DBloco
    v = Vista3DBloco()
    qtbot.addWidget(v)
    assert v.ren.GetBackground() == pytest.approx(tema.rgb(tema.CORES.bloco_3d_fundo_topo))
    assert v.ren.GetBackground2() == pytest.approx(tema.rgb(tema.CORES.bloco_3d_fundo_base))


def test_modulos_do_bloco_importam():
    """Tirar as constantes de cor de `vista3d_bloco` não pode quebrar quem as importava (o campo de tensões)."""
    import importlib
    for arq in sorted((RAIZ).glob("*.py")):
        importlib.import_module(f"estructo_ui.blocos.{arq.stem}")
