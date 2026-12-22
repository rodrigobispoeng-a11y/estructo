"""Extrai a tabela de layers de um DXF modelo do escritório para `estructo/desenho/dados/layers-escritorio.json`
(20/12/2026, Eng. Rodrigo: «quero que as layers do DXF saiam exatamente nesse modelo, com as mesmas cores, espessura e
layers como padrão»). Lê só a tabela de layers e os tipos de linha (nome, cor, tipo de linha, cor verdadeira,
plotável, congelada, desligada); o desenho do modelo não vai para o repositório. A correspondência parte → layer
(`partes`) e os apelidos são mantidos do arquivo atual.

Uso: python tools/extrair_layers_escritorio.py MODELO.dxf [formas|armaduras]
(armaduras: o modelo das pranchas de armação, 004/007/015/025/026 do escritório → layers-escritorio-armaduras.json)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import ezdxf

DADOS = Path(__file__).resolve().parents[1] / "estructo" / "desenho" / "dados"
DESTINOS = {"formas": DADOS / "layers-escritorio.json", "armaduras": DADOS / "layers-escritorio-armaduras.json"}


def extrair(caminho: str) -> dict:
    doc = ezdxf.readfile(caminho)
    layers = []
    for l in doc.layers:
        d = {"nome": l.dxf.name, "cor": abs(int(l.dxf.color)), "tipo_linha": l.dxf.get("linetype", "CONTINUOUS"),
             "espessura": int(l.dxf.get("lineweight", -3))}       # R12 não tem lineweight: «Padrão»
        if l.dxf.hasattr("true_color"):
            d["cor_verdadeira"] = int(l.dxf.true_color)
        if not l.dxf.get("plot", 1):
            d["plotavel"] = False
        if l.is_frozen():
            d["congelada"] = True
        if l.is_off():
            d["desligada"] = True
        layers.append(d)
    usados = {d["tipo_linha"].upper() for d in layers}
    tipos = {}
    for lt in doc.linetypes:
        if lt.dxf.name.upper() not in usados or lt.dxf.name.upper() == "CONTINUOUS":
            continue
        tags = lt.pattern_tags.tags
        total = next(t.value for t in tags if t.code == 40)
        tipos[lt.dxf.name] = {"descricao": lt.dxf.get("description", ""),
                              "padrao": [total] + [t.value for t in tags if t.code == 49]}
    return {"layers": layers, "tipos_linha": tipos}


def main() -> None:
    novo = extrair(sys.argv[1])
    DESTINO = DESTINOS[sys.argv[2] if len(sys.argv) > 2 else "formas"]
    atual = json.loads(DESTINO.read_text(encoding="utf-8")) if DESTINO.exists() else {}
    for chave in ("formato", "versao", "descricao", "partes", "apelidos"):
        if chave in atual:
            novo[chave] = atual[chave]
    ordem = ("formato", "versao", "descricao", "layers", "tipos_linha", "partes", "apelidos")
    saida = {k: novo[k] for k in ordem if k in novo}
    DESTINO.write_text(json.dumps(saida, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(saida['layers'])} layers gravadas em {DESTINO}")


if __name__ == "__main__":
    main()
