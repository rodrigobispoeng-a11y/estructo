"""MET.14l2g: as telas da calculadora de travessas e o GIF dela. Uso: python tools/bench/capturar_travessas.py <pasta de saída> (no Linux, com xvfb-run)."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]

from gif_da_janela import Gif  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from estructo.aco import travessas as tr  # noqa: E402
from estructo_ui.janelas import calculadora_travessas as ct  # noqa: E402
from estructo_ui.tema import qt as tema  # noqa: E402


def main(pasta: Path) -> None:
    app = QApplication([])
    tema.aplicar_tema(app)
    pasta.mkdir(parents=True, exist_ok=True)
    c = ct.CalculadoraTravessas()
    c.show()
    gif = Gif(app, c)
    por = lambda w, dado: w.setCurrentIndex(w.findData(dado))  # noqa: E731
    passos = (("soldada", "Dois U com travessas soldadas", lambda: None), ("parafusada", "Parafusadas: a arruela em cunha entra sozinha no U", lambda: por(c.presa, tr.PARAFUSADA)),
              ("costas", "Os mesmos U costas com costas", lambda: por(c.posicao, False)), ("i", "Dois perfis I", lambda: c.perfil.setCurrentText("W 200 × 46,1")),
              ("encostados", "Duas cantoneiras com chapas espaçadoras", lambda: por(c.tipo, ct.ENCOSTADOS)))
    for nome, legenda, faz in passos:
        faz()
        if not c.calcular():
            raise SystemExit(f"{nome}: {c.erro.text()}")
        app.processEvents()
        c.grab().save(str(pasta / f"met-14l2g-{nome}.png"))
        gif.quadro(legenda, 2.2)
    gif.salvar(pasta / "met-14l2g-travessas.gif")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
