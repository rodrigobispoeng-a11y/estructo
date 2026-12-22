"""G14V.14 (pedido do Eng. Rodrigo, 22/12/2026): o resumo estrutural e o relatório geral de vigas em PDF, gerados junto
com o Viewer 3D e mostrados na aba «Relatórios» dele.

Os PDF ficam na subpasta «Relatorios» ao lado do viewer (as pranchas são só os arquivos da própria pasta). O cliente sai
só pelo nome: o CPF/CNPJ do cadastro da obra não vai para um arquivo publicado, como no resto do viewer."""
from __future__ import annotations

from pathlib import Path

from estructo.bim.viewer import Prancha

PASTA = "Relatorios"
RESUMO, GERAL = "resumo", "geral"
ARQUIVOS = {RESUMO: ("relatorio-resumo-estrutural", "Resumo estrutural"),
            GERAL: ("relatorio-geral-de-vigas", "Relatório geral de vigas")}


def do_viewer(prancha: Prancha) -> bool:
    return Path(prancha.caminho).parent.name == PASTA


def pavimentos_com_vigas(ctx) -> list:
    """Os pavimentos com vigas processadas, de cima para baixo (a ordem do relatório geral)."""
    procs = getattr(ctx.resultado, "vigas", None) or {}
    return [p for p in sorted(ctx.edificio.pavimentos, key=lambda p: -p.cota) if p.id in procs and procs[p.id].vigas]


def situacao(ctx) -> tuple[dict[str, bool], str]:
    """(quais relatórios dá para gerar, a frase do diálogo)."""
    if ctx is None:
        return {RESUMO: False, GERAL: False}, ("Rode o processamento global antes: os relatórios usam os resultados "
                                               "desta sessão.")
    from estructo import resumo_estrutural as re_
    falta = re_.o_que_falta(ctx)
    vigas = bool(pavimentos_com_vigas(ctx))
    frases = []
    if falta:
        flechas = sum(1 for o_que, _p in falta if o_que != "estabilidade")
        itens = (["a estabilidade global"] if len(falta) > flechas else []) + (
            [f"as flechas de {flechas} pavimento(s)"] if flechas else [])
        frases.append(f"O resumo calcula antes {' e '.join(itens)}: pode levar minutos em obra grande.")
    if not vigas:
        frases.append("Sem vigas processadas para o relatório geral.")
    return {RESUMO: True, GERAL: vigas}, " ".join(frases)


def _sem_documento_do_cliente(pagina: str, projeto) -> str:
    """A página com o cliente só pelo nome. Troca no texto, não no projeto: o dado da obra entra na chave da
    estabilidade guardada, e uma cópia do projeto sem ele perderia o resultado já calculado."""
    from html import escape

    from estructo.bim.viewer.informacoes import _sem_documento
    obra = getattr(projeto, "obra", None)
    for texto in {getattr(obra, "cliente", "") or "", *(getattr(obra, "clientes", None) or [])}:
        nome = _sem_documento(texto)
        if texto and nome != texto:
            pagina = pagina.replace(escape(texto), escape(nome))
    return pagina


def gerar(ctx, pasta, quais) -> list[Prancha]:
    """Grava os PDF pedidos (`quais`: RESUMO, GERAL) em `pasta`/Relatorios e os devolve para o viewer."""
    from estructo import relatorio_geral_vigas as rgv
    from estructo import resumo_estrutural as re_
    from estructo_ui import relatorio_pdf as rp
    from estructo_ui.janelas.relatorio_global import JanelaRelatorioGlobal, imagem_do_recurso
    saida = []
    destino = Path(pasta) / PASTA
    destino.mkdir(parents=True, exist_ok=True)
    for chave in (RESUMO, GERAL):
        if chave not in quais:
            continue
        paginas = ([("1", _sem_documento_do_cliente(re_.pagina(ctx), ctx.projeto))] if chave == RESUMO
                   else [(str(k), rgv.pagina(ctx, p.id)) for k, p in enumerate(pavimentos_com_vigas(ctx), 1)])
        if not paginas:
            continue
        arquivo, titulo = ARQUIVOS[chave]
        caminho = destino / f"{arquivo}.pdf"
        rp.exportar(str(caminho), ctx, paginas, titulo=titulo, edificio=ctx.edificio.nome or "Edifício",
                    rodape=JanelaRelatorioGlobal._rodape_pdf(), recurso=imagem_do_recurso)
        saida.append(Prancha(titulo, caminho))
    return saida
