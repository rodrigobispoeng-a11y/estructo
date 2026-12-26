"""M.2 (ADR-0008, 3): servidor MCP sem tela, por stdio, um processo por projeto.

    python -m estructo.mcp --projeto obra.estr [--nivel Leitura|Proposta|Execução] [--cliente nome]

Abre o arquivo e serve por stdio. Sem tela não há quem aceite proposta, por isso o padrão aqui é Leitura; no nível
Proposta as propostas só servem de plano e somem com o processo. Para modelar em lote, Execução. O arquivo aberto
nunca é gravado por cima: a IA grava uma cópia com `salvar_como` (arquivo novo, nível Execução). O nível é escolhido por quem lança o processo, nunca pela IA.
"""
from __future__ import annotations

import argparse
import sys

from estructo.mcp.sessao import NIVEIS, NIVEL_LEITURA


def principal(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m estructo.mcp", description="Servidor MCP do Estructo (stdio).")
    ap.add_argument("--projeto", required=True, help="arquivo .estr")
    ap.add_argument("--nivel", choices=NIVEIS, default=NIVEL_LEITURA)
    ap.add_argument("--cliente", default="cliente MCP", help="nome do cliente no registro da IA")
    args = ap.parse_args(argv)

    import anyio

    from estructo.mcp.servidor import criar_servidor
    from estructo.mcp.sessao import Sessao
    from estructo.modelo import arquivo
    try:
        projeto = arquivo.abrir(args.projeto)
    except (OSError, arquivo.ArquivoInvalido) as erro:
        print(f"não abriu {args.projeto}: {erro}", file=sys.stderr)
        return 2
    sessao = Sessao(projeto, nivel=args.nivel, cliente=args.cliente)
    servidor = criar_servidor(sessao, permitir_salvar_como=True)
    anyio.run(servidor.run_stdio_async)
    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
