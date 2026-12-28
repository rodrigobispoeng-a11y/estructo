"""Pacote de ida (`ida.json`) de uma obra lida da pasta do TQS, para remontá-la limpa em outro edifício (VI.11j, 26/12/2026).

Lê a obra como o `validar_obra` (mesmo fck, ids e critérios), grava o que o `tools/tqs_ponte/montar_no_tqs.py` usa e
mostra o que vai em cada planta e os avisos do que não vai. Não processa nada e não grava na pasta da obra.
Uso: python tools/bench/ida_da_obra.py <pasta da obra> <ida.json>
O ida.json tem dados da obra: só no material privado, nunca no repositório.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools")]


def resumo(dados: dict) -> list[str]:
    linhas = [f"pilares {len(dados.get('pilares', ()))}"]
    for p in dados["plantas"]:
        partes = [f"{k} {len(v)}" for k, v in p.items() if isinstance(v, list) and v and isinstance(v[0], dict)]
        linhas.append(f"{p['nome']}: " + ", ".join(partes))
    return linhas + [f"aviso: {a}" for a in dados.get("avisos", ())]


def main(argv=None) -> int:
    pasta, destino = sys.argv[1:3] if argv is None else argv
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])  # noqa: F841 - a importação mede textos
    import validar_obra as vo
    from estructo.modelo import Obra, Projeto
    from estructo.tqs import edificio_pasta as ep
    from estructo.tqs import ida
    fck_v, fck_p = vo._fck_do_tqs(pasta)
    lido = ep.ler_pasta(pasta)
    edificio, _ = ep.importar(lido, fck_v or 25.0, semente_ids=f"VI.10:{Path(pasta).name}", fck_vigas_por_planta=True)
    if fck_p:
        edificio.fck_pilares = fck_p
    projeto = Projeto(obra=Obra("ida"), edificios=[edificio], criterios=ep.criterios_do_tqs(lido, edificio))
    dados = ida.pacote(edificio, projeto)
    Path(destino).write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    print("\n".join(resumo(dados)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
