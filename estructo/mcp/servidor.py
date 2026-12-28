"""M.2 (ADR-0008, seções 3 a 5): o `MCPServer` montado a partir do catálogo. Sem Qt.

Uma ferramenta por entrada do catálogo, com o mesmo nome estável. O esquema JSON sai da assinatura da função do
catálogo: o primeiro parâmetro (projeto ou edifício) some; as de Modelagem ganham `edificio_id` (vazio = o primeiro
edifício); cada parâmetro com unidade declarada leva a unidade na descrição do esquema.

As ferramentas são assíncronas de propósito: rodam no laço do servidor, um pedido de cada vez, sem thread de trabalho
mexendo no modelo (princípio 2 do 10.1; a borda Qt do M.2b passa o pedido para o thread da interface).

Recusas (nível, parâmetro inválido, elemento inexistente) voltam como erro da ferramenta com o motivo em texto
(`ToolError`); a recusa da validação volta como resultado normal, `{"resultado": "recusada pela validação", ...}`,
como diz a seção 4 do ADR.
"""
from __future__ import annotations

import inspect
import json
import typing
from pathlib import Path
from typing import Annotated, Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ResourceError, ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from estructo.aplicacao.catalogo import CATALOGO, EMISSAO, LEITURA, MODELAGEM, PONTE, PROCESSAMENTO, EntradaCatalogo, como_json
from estructo.modelo.comandos import ComandoRecusado
from estructo.mcp.sessao import NIVEL_EXECUCAO, PermissaoNegada, Sessao

NOME_SERVIDOR = "estructo"
EXTENSAO_PROJETO = ".estr"
INSTRUCOES = ("Estructo: modelo de edifício de concreto armado. Unidades da borda fixas (ADR-0008, D-163): "
              "comprimentos em m, seções em cm, ângulos em graus, forças em tf. Comandos de modelagem no nível "
              "Proposta só viram propostas; o engenheiro aceita ou recusa no Estructo. O nível é do engenheiro. A biblioteca "
              "do escritório tem as unidades dela, ditas em `ler_item_da_biblioteca`.")


def _descricao_unidade(entrada: EntradaCatalogo, nome: str) -> str:
    """Unidade do parâmetro (ou dos campos do dicionário, "campos.x")."""
    if nome in entrada.unidades:
        return f"unidade: {entrada.unidades[nome]}"
    internos = {k.split(".", 1)[1]: u for k, u in entrada.unidades.items() if k.startswith(nome + ".")}
    if internos:
        return "unidades: " + ", ".join(f"{'demais' if k == '*' else k} em {u}" for k, u in internos.items())
    return ""


def assinatura(entrada: EntradaCatalogo) -> inspect.Signature:
    """Assinatura exposta: sem o primeiro parâmetro (projeto ou edifício); `edificio_id` na Modelagem; unidades na
    descrição do esquema (Annotated + Field)."""
    sig = inspect.signature(entrada.funcao)
    dicas = typing.get_type_hints(entrada.funcao)
    params = []
    for p in list(sig.parameters.values())[1:]:
        tipo = dicas.get(p.name, Any)
        texto = _descricao_unidade(entrada, p.name)
        if texto:
            tipo = Annotated[tipo, Field(description=texto)]
        params.append(p.replace(kind=inspect.Parameter.KEYWORD_ONLY, annotation=tipo))
    if entrada.nivel == MODELAGEM and "edificio_id" not in sig.parameters:
        params.append(inspect.Parameter("edificio_id", inspect.Parameter.KEYWORD_ONLY, default="",
                                        annotation=Annotated[str, Field(description="vazio = o primeiro edifício")]))
    obrigatorios = [p for p in params if p.default is inspect.Parameter.empty]
    opcionais = [p for p in params if p.default is not inspect.Parameter.empty]
    return inspect.Signature(obrigatorios + opcionais)


async def _no_dono(despachar, funcao):
    """Roda `funcao` onde o modelo mora: direto (sem tela) ou pelo `despachar` da borda Qt, que passa o pedido para o
    thread da interface e espera; aí a espera vai para um thread de trabalho, para o laço do servidor seguir livre."""
    if despachar is None:
        return funcao()
    import anyio
    return await anyio.to_thread.run_sync(despachar, funcao)


def _ferramenta(sessao: Sessao, entrada: EntradaCatalogo, despachar=None):
    sig = assinatura(entrada)

    async def ferramenta(**kwargs):
        try:
            resultado = await _no_dono(despachar, lambda: sessao.chamar(entrada.nome, kwargs))
        except ComandoRecusado as recusa:          # inclui PermissaoNegada
            raise ToolError(str(recusa)) from recusa
        return {"itens": resultado} if isinstance(resultado, list) else resultado   # um só JSON por resposta

    ferramenta.__signature__ = sig
    ferramenta.__annotations__ = {p.name: p.annotation for p in sig.parameters.values()}
    ferramenta.__name__ = entrada.nome
    return ferramenta


def _anotacoes(entrada: EntradaCatalogo) -> ToolAnnotations:
    leitura = entrada.nivel == LEITURA
    if entrada.nivel == EMISSAO:             # M.4b: grava arquivos e revisões; não se desfaz
        return ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=False,
                               open_world_hint=False)
    if entrada.nivel == PONTE:               # TK.6: mexe num programa de fora ou troca a obra aberta; a pessoa conclui
        return ToolAnnotations(read_only_hint=False, destructive_hint=not entrada.desfaz, idempotent_hint=False,
                               open_world_hint=True)
    if entrada.nivel == PROCESSAMENTO:       # M.3a: só lê o modelo, mas demora e guarda o resultado da sessão
        return ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=False,
                               open_world_hint=False)
    return ToolAnnotations(read_only_hint=leitura, destructive_hint=not leitura and not entrada.desfaz,
                           idempotent_hint=leitura, open_world_hint=False)


def catalogo_json() -> list[dict]:
    return [{"nome": e.nome, "nivel": e.nivel, "descricao": e.descricao, "unidades": e.unidades,
             "desfaz": e.desfaz} for e in CATALOGO.values()]


VISTAS_TELA = ("janela", "planta", "3d")


def criar_servidor(sessao: Sessao, permitir_salvar_como: bool = False, despachar=None, capturar=None) -> MCPServer:
    """Servidor MCP da sessão. `permitir_salvar_como`: só no processo sem tela (stdio); grava uma cópia num arquivo
    novo (nunca por cima de um existente) e só no nível Execução. `despachar(funcao)`: na sessão com tela, executa
    `funcao` no thread da interface e devolve o resultado (ADR-0008, 3, opção B.1); sem tela, None. `capturar(vista)`:
    na sessão com tela, o PNG da janela, da planta ou do 3D como o engenheiro vê (M.2d); sem tela, None."""
    servidor = MCPServer(NOME_SERVIDOR, instructions=INSTRUCOES)
    for entrada in CATALOGO.values():
        servidor.add_tool(_ferramenta(sessao, entrada, despachar), name=entrada.nome, description=entrada.descricao,
                          annotations=_anotacoes(entrada))

    async def nivel_da_sessao() -> dict:
        try:
            return await _no_dono(despachar, lambda: {"nivel": sessao.nivel, "cliente": sessao.cliente,
                                                      "revisao": sessao.projeto.revisao})
        except ComandoRecusado as recusa:
            raise ToolError(str(recusa)) from recusa

    servidor.add_tool(nivel_da_sessao, name="nivel_da_sessao",
                      description="Nível de permissão da sessão (Leitura, Proposta ou Execução) e revisão do projeto.",
                      annotations=ToolAnnotations(read_only_hint=True, idempotent_hint=True, open_world_hint=False))

    async def listar_propostas() -> dict:
        try:
            return {"itens": await _no_dono(despachar, lambda: sessao.listar_propostas())}
        except ComandoRecusado as recusa:
            raise ToolError(str(recusa)) from recusa

    servidor.add_tool(listar_propostas, name="listar_propostas",
                      description="Propostas da IA que aguardam o aceite do engenheiro.",
                      annotations=ToolAnnotations(read_only_hint=True, idempotent_hint=True, open_world_hint=False))

    async def desfazer() -> dict:
        try:
            return await _no_dono(despachar, lambda: sessao.desfazer())
        except ComandoRecusado as recusa:
            raise ToolError(str(recusa)) from recusa

    servidor.add_tool(desfazer, name="desfazer",
                      description="Desfaz a última ação, se foi desta IA (só no nível Execução).",
                      annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False,
                                                  open_world_hint=False))

    if capturar is not None:
        from mcp.server.mcpserver import Image

        async def capturar_tela(vista: Annotated[str, Field(description="janela, planta ou 3d")] = "janela"):
            if vista not in VISTAS_TELA:
                raise ToolError(f"vista: use {', '.join(VISTAS_TELA)}")
            try:
                png = await _no_dono(despachar, lambda: capturar(vista))
            except ComandoRecusado as recusa:
                raise ToolError(str(recusa)) from recusa
            return Image(data=png, format="png")

        servidor.add_tool(capturar_tela, name="capturar_tela",
                          description="Imagem PNG do Estructo aberto como o engenheiro vê: a janela inteira, a planta "
                                      "do modelador ativo ou a vista 3D (M.2d). Só com o Estructo aberto.",
                          annotations=ToolAnnotations(read_only_hint=True, idempotent_hint=True,
                                                      open_world_hint=False))

    if permitir_salvar_como:
        async def salvar_como(caminho: Annotated[str, Field(description="arquivo novo .estr; nunca sobrescreve")]
                              ) -> dict:
            from estructo.modelo import arquivo
            if sessao.nivel != NIVEL_EXECUCAO:
                raise ToolError("salvar_como: só no nível Execução")
            destino = Path(caminho)
            if destino.suffix.lower() != EXTENSAO_PROJETO:
                raise ToolError(f"salvar_como: o arquivo precisa ter a extensão {EXTENSAO_PROJETO}")
            if destino.exists():
                raise ToolError("salvar_como: o arquivo já existe; gravar por cima pede o engenheiro")
            if not destino.parent.is_dir():
                raise ToolError("salvar_como: a pasta não existe")
            try:
                with open(destino, "x"):            # reserva o nome: falha se outro processo criou no meio-tempo
                    pass
            except FileExistsError as erro:
                raise ToolError("salvar_como: o arquivo já existe; gravar por cima pede o engenheiro") from erro
            except OSError as erro:
                raise ToolError(f"salvar_como: não gravou ({erro})") from erro
            n = len(sessao.projeto.registro_ia)
            sessao._registrar("salvar_como", {"caminho": str(destino)}, "gravado")   # a cópia já leva a linha
            try:
                arquivo.salvar(sessao.projeto, destino)
            except (OSError, ValueError) as erro:
                del sessao.projeto.registro_ia[n:]
                destino.unlink(missing_ok=True)
                raise ToolError(f"salvar_como: não gravou ({erro})") from erro
            return {"resultado": "gravado", "caminho": str(destino), "revisao": sessao.projeto.revisao}

        servidor.add_tool(salvar_como, name="salvar_como",
                          description="Grava uma cópia do projeto num arquivo novo (Execução; nunca sobrescreve).",
                          annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False,
                                                      open_world_hint=False))

    @servidor.resource("estructo://catalogo", name="catalogo", mime_type="application/json",
                       description="Comandos do Estructo: nível, unidades da borda e se a ação se desfaz.")
    def _catalogo() -> str:
        return json.dumps(catalogo_json(), ensure_ascii=False)

    # M.2c3 (ADR-0008, 2): o mesmo que as ferramentas de leitura, como recursos que o cliente lê sem chamar ferramenta
    def _ler(funcao):
        async def ler():
            try:
                dados = await _no_dono(despachar, funcao)
            except ComandoRecusado as recusa:
                raise ResourceError(str(recusa)) from recusa
            return json.dumps(como_json(dados), ensure_ascii=False)
        return ler

    @servidor.resource("estructo://projeto/edificios", name="edificios", mime_type="application/json",
                       description="Edifícios do projeto (id, nome, número de pavimentos).")
    async def _edificios() -> str:
        return await _ler(lambda: sessao.chamar("listar_edificios", {}))()

    @servidor.resource("estructo://projeto/consistencia", name="consistencia", mime_type="application/json",
                       description="Erros e avisos da validação do projeto (o mesmo crivo da tela).")
    async def _consistencia() -> str:
        return await _ler(lambda: sessao.chamar("consistencia", {}))()

    @servidor.resource("estructo://projeto/registro_ia", name="registro_ia", mime_type="application/json",
                       description="Registro das ações da IA neste projeto (data, ferramenta, resultado).")
    async def _registro() -> str:
        return await _ler(lambda: list(sessao.projeto.registro_ia))()

    @servidor.resource("estructo://projeto/{edificio_id}/pavimentos", name="pavimentos",
                       mime_type="application/json", description="Pavimentos do edifício (cota e altura em m).")
    async def _pavimentos(edificio_id: str) -> str:
        return await _ler(lambda: sessao.chamar("listar_pavimentos", {"edificio_id": edificio_id}))()

    @servidor.resource("estructo://projeto/{edificio_id}/{pavimento_id}/elementos", name="elementos",
                       mime_type="application/json",
                       description="Elementos de uma planta, resumidos nas unidades da borda (m, cm, graus).")
    async def _elementos(edificio_id: str, pavimento_id: str) -> str:
        return await _ler(lambda: sessao.chamar("listar_elementos", {"edificio_id": edificio_id,
                                                                     "pavimento_id": pavimento_id}))()

    return servidor


__all__ = ["criar_servidor", "assinatura", "catalogo_json", "PermissaoNegada"]
