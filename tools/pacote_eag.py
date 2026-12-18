"""Pacotes neutros dos detalhes de uma obra emitida para o EAG do TQS (ferros inteligentes, D-1765).

Uso: python tools/pacote_eag.py <obra.estr> <pasta de saída> [--conteudo "Armação de vigas protendidas"]

Lê o .estr que o `tools/emitir_obra.py` grava e escreve um JSON por detalhe que sai nas folhas (do conteúdo pedido).
Os JSON viram DWG do TQS pelo `tools/tqs_eag/criar_dwg_eag.py`, que roda no Python que tem o pacote TQS instalado.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def pacotes_da_obra(caminho_estr: str, saida: str, conteudo: str | None = None) -> list[Path]:
    from estructo.desenho.folha import vistas_impressas
    from estructo.modelo import arquivo as arq
    from estructo.tqs import pacote_eag as pe
    projeto = arq.abrir(caminho_estr)
    edificio = projeto.edificios[0]
    docs = {d.id: d for d in edificio.documentos}
    destino = Path(saida)
    destino.mkdir(parents=True, exist_ok=True)
    feitos, vistos = [], set()
    for folha in edificio.folhas:
        if conteudo and folha.conteudo != conteudo:
            continue
        for v in vistas_impressas(edificio, folha):
            doc = docs.get(v.documento_id)
            if doc is None or doc.id in vistos or not any(o.ferro is not None for o in doc.objetos):
                continue
            vistos.add(doc.id)
            p = pe.pacote(doc)
            p["folha"] = folha.titulo
            arq_json = destino / f"{pe.nome_de_arquivo(doc.nome)}.json"
            arq_json.write_text(json.dumps(p, ensure_ascii=False), encoding="utf-8")
            feitos.append(arq_json)
            print(f"{arq_json.name}: {len(p['ferros'])} ferros, {len(p['entidades'])} entidades", flush=True)
    return feitos


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("estr")
    ap.add_argument("saida")
    ap.add_argument("--conteudo", default=None)
    a = ap.parse_args(argv)
    feitos = pacotes_da_obra(a.estr, a.saida, a.conteudo)
    print(f"{len(feitos)} pacote(s) em {a.saida}")
    return 0 if feitos else 1


if __name__ == "__main__":
    raise SystemExit(main())
