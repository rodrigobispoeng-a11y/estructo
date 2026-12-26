"""M.2 (ADR-0008): servidor MCP do Estructo. Sem Qt.

`sessao.Sessao` guarda o projeto, o nível de permissão, as propostas e o registro da IA; não depende do SDK `mcp`.
`servidor.criar_servidor` monta o `MCPServer` a partir do catálogo (`estructo.aplicacao.catalogo`). O SDK só é
importado por `servidor` e `__main__`, para o resto do domínio não carregar o pacote.
"""
