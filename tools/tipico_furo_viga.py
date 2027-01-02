"""Põe os detalhes típicos «Reforço de furo em viga», circular (DT.5) e retangular (DT.5b), de
`estructo.desenho.tipico_furo_viga`, na biblioteca padrão de
detalhes típicos do escritório, que fica fora do repositório (decisão do Eng. Rodrigo de 07/12/2026).

Uso: python tools/tipico_furo_viga.py <biblioteca> <saída> [<legenda PADRÃO-PENAS.DXF>]

Com a legenda, os níveis do detalhe que faltam na tabela de camadas da biblioteca (TITCORTES, por exemplo) entram com a
camada, a cor e o tipo de linha dela (`padronizar_tipicos.camadas_da_legenda`). Troca o detalhe de mesmo nome e categoria, mantendo o id (os já inseridos nos projetos continuam ligados a ele), ou o
acrescenta no fim da categoria. Grava compacto, como `tools/padronizar_tipicos.py` (a cópia para o PC aceita até 25 MB).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from estructo.desenho import detalhes_tipicos as dt  # noqa: E402
from estructo.desenho import tipico_furo_viga as tf  # noqa: E402


def incluir(bib: dt.BibliotecaDetalhes, variante: tf.Variante = tf.CIRCULAR) -> dt.DetalheTipico:
    novo = tf.detalhe(variante)
    for i, d in enumerate(bib.detalhes):
        if d.nome == novo.nome and d.categoria == novo.categoria:
            novo.id = d.id
            bib.detalhes[i] = novo
            break
    else:
        ultimo = max((i for i, d in enumerate(bib.detalhes) if d.categoria == novo.categoria), default=None)
        bib.detalhes.insert(len(bib.detalhes) if ultimo is None else ultimo + 1, novo)
    if novo.categoria not in bib.categorias:
        bib.categorias.append(novo.categoria)
    return novo


def compactar(caminho) -> None:
    """Regrava o arquivo sem espaços e com os números a 4 casas (0,1 mm nas coordenadas em m), como a biblioteca padrão
    é gravada desde o DT.1 (a cópia para o PC aceita até 25 MB; com `indent=1` e 17 casas ela passa de 40 MB).
    As primitivas perdem os campos nulos da geometria, que a leitura repõe (AS.2z7: sem isto ela passava dos 25 MB)."""
    import json

    def arred(v):
        if isinstance(v, float):
            return round(v, 4)
        if isinstance(v, list):
            return [arred(x) for x in v]
        if isinstance(v, dict):
            return {k: arred(x) for k, x in v.items()}
        return v
    caminho = Path(caminho)
    dados = arred(json.loads(caminho.read_text(encoding="utf-8")))
    for d in dados["detalhes"]:
        for p in d["primitivas"]:
            for campo in ("fechada", "raio", "inicio", "varredura"):
                if not p.get(campo, 1):
                    del p[campo]
    caminho.write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main(biblioteca: str, saida: str, legenda: str | None = None) -> None:
    bib = dt.abrir(biblioteca)
    novos = [incluir(bib, v) for v in tf.VARIANTES]
    faltam = {n for novo in novos for n, _ in novo.niveis} - {int(k) for k in bib.camadas}
    if legenda and faltam:
        import importlib.util
        spec = importlib.util.spec_from_file_location("padronizar_tipicos", Path(__file__).with_name("padronizar_tipicos.py"))
        pad = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pad)
        bib.camadas = {**bib.camadas, **pad.camadas_da_legenda(legenda, faltam)}
    dt.gravar(bib, saida)
    compactar(saida)
    dt.abrir(saida)                                    # confere que a gravada abre
    nomes = ", ".join(novo.nome for novo in novos)
    print(f"{nomes} ({novos[0].categoria}) na biblioteca: {len(bib.detalhes)} detalhes")


if __name__ == "__main__":
    main(*sys.argv[1:4])
