"""Refaz e emite só as folhas de uma categoria de um pavimento, a partir do .estr de uma emissão completa (pedido do
Eng. Rodrigo, 09/12/2026: «é preciso sempre rodar a obra completa? poderia rodar apenas o elemento afetado»).

Caminho (o mesmo do programa, na janela principal fora da tela, como `tools/emitir_obra.py`):
1. abre o .estr gravado por `emitir_obra` (já processado, com os detalhes e as folhas);
2. tira as folhas da categoria no pavimento (e as vistas delas) e os detalhes da categoria nele;
3. refaz os detalhes da categoria só desse pavimento (`aplicacoes.detalhar.gerar(..., pavimentos=[id])`; a grelha da
   planta é resolvida de novo, o pórtico não);
4. «Gerar detalhamento» só dessa categoria e desse pavimento, e «Emitir» só as folhas novas (DXF e PDF).

Uso (na pasta do repositório):
    python tools/um_elemento.py <obra.estr> <categoria> <pavimento> <pasta de saída> [--gravar novo.estr]
categoria: lajes, vigas, pilares, fundacoes, escadas, contencoes (pastas de `gerar_folhas.CATEGORIAS`).
O .estr de entrada não muda; `--gravar` guarda o projeto refeito para a próxima rodada.
Os arquivos têm dados da obra: só no material privado, nunca no repositório (CLAUDE.md).
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# a categoria do «Gerar detalhamento» → o tipo do detalhamento (`aplicacoes.detalhar.TIPOS`)
TIPO_DA_CATEGORIA = {"lajes": "lajes", "vigas": "vigas", "pilares": "pilares", "escadas": "escadas"}


def _log(texto: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {texto}", flush=True)


def pavimento_por_nome(edificio, nome: str):
    alvo = nome.strip().upper()
    pav = next((p for p in edificio.pavimentos if p.nome.strip().upper() == alvo), None)
    if pav is None:
        nomes = ", ".join(p.nome for p in edificio.pavimentos)
        raise SystemExit(f"pavimento {nome!r} não existe (há: {nomes})")
    return pav


def tirar_da_categoria(edificio, categoria: str, pavimento_id: str) -> tuple[int, int]:
    """Tira as folhas que recebem detalhes da `categoria` no pavimento (com as vistas delas) e os detalhes da categoria
    nele, como o engenheiro faria na lista de emissão e na árvore antes de gerar de novo. (folhas, detalhes)."""
    from estructo.desenho import arvore_detalhes as ad
    docs = {d.id for d in edificio.documentos if ad.pasta_efetiva(d) == categoria and d.pavimento_id == pavimento_id}
    folhas = {v.folha_id for v in edificio.vistas_folha if v.documento_id in docs}
    folhas |= {f.id for f in edificio.folhas if f.pavimento_id == pavimento_id
               and f.conteudo.startswith(_conteudo(categoria))}
    edificio.vistas_folha = [v for v in edificio.vistas_folha if v.folha_id not in folhas]
    edificio.folhas = [f for f in edificio.folhas if f.id not in folhas]
    edificio.documentos = [d for d in edificio.documentos if d.id not in docs]
    return len(folhas), len(docs)


def _conteudo(categoria: str) -> str:
    from estructo.desenho.folha import CONTEUDO_DA_PASTA
    return CONTEUDO_DA_PASTA[categoria]


def refazer(estr: str, categoria: str, pavimento: str, saida: str, gravar: str | None = None) -> list[str]:
    from estructo.aplicacoes import detalhar as dt
    from estructo.desenho import gerar_folhas as gf
    from estructo.modelo import arquivo as arq
    from estructo.modelo import comandos as cm
    from estructo.modelo.emissao import lista_com_novas
    from tools.emitir_obra import janela_sem_dialogos
    if categoria not in TIPO_DA_CATEGORIA:
        raise SystemExit(f"categoria {categoria!r}: use uma de {', '.join(TIPO_DA_CATEGORIA)}")
    t = time.perf_counter()
    projeto = arq.abrir(estr)
    edificio = projeto.edificios[0]
    pav = pavimento_por_nome(edificio, pavimento)
    j = janela_sem_dialogos(projeto, edificio)
    nf, nd = tirar_da_categoria(edificio, categoria, pav.id)
    _log(f"{pav.nome}: {nf} folha(s) e {nd} detalhe(s) de {categoria} tirados")

    docs, avisos = dt.gerar(projeto, edificio, (TIPO_DA_CATEGORIA[categoria],), pavimentos=[pav.id])
    docs = [d for d in docs if d.pavimento_id == pav.id]
    for a in avisos:
        _log(f"aviso: {a}")
    r = dt.detalhar(projeto, edificio, (TIPO_DA_CATEGORIA[categoria],), docs=docs, avisos=avisos)
    cm.aplicar(edificio, r.diferenca)
    _log(f"{len(docs)} detalhe(s) refeito(s) ({round(time.perf_counter() - t)} s)")

    g = gf.gerar(edificio, {categoria}, [pav.id], projeto.criterios_pranchas,
                 planta=lambda p, escala=None, locacao="": j.planta_para_folha(edificio, p, escala, locacao),
                 corte=lambda p, escala=None: j.corte_para_folha(edificio, p, escala))
    edificio.folhas = lista_com_novas(list(edificio.folhas), list(g.novas), edificio.pavimentos)
    if not g.diferenca.vazia:
        cm.aplicar(edificio, g.diferenca)
    for linha in g.resumo:
        _log(linha)
    novas = [f.id for f in g.novas]
    Path(saida).mkdir(parents=True, exist_ok=True)
    e = j.emitir_folhas(str(Path(saida)), novas, ["dxf", "pdf"], sem_revisao=True, edificio=edificio)
    arquivos = [str(a) for a in (e.arquivos if e is not None else [])]
    for a in arquivos:
        _log(f"emitido {a}")
    if gravar:
        arq.salvar(projeto, gravar)
        _log(f"gravado {gravar}")
    _log(f"pronto em {round(time.perf_counter() - t)} s")
    return arquivos


def main(argv=None) -> int:
    import multiprocessing
    multiprocessing.set_start_method("spawn", force=True)
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("estr")
    ap.add_argument("categoria")
    ap.add_argument("pavimento")
    ap.add_argument("saida")
    ap.add_argument("--gravar", default=None, help="grava o projeto refeito neste .estr")
    a = ap.parse_args(argv)
    refazer(a.estr, a.categoria, a.pavimento, a.saida, a.gravar)
    return 0


if __name__ == "__main__":
    sys.exit(main())
