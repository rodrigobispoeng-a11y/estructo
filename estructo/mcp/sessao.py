"""M.2 (ADR-0008, seções 4 e 6): a sessão de IA sobre um projeto. Sem Qt e sem o SDK MCP.

Níveis (escolhidos pelo engenheiro, nunca pela IA):
- Leitura: só as consultas do catálogo;
- Proposta (padrão): o planejador devolve a `Diferenca` sem aplicar; ela fica na lista de propostas até o engenheiro
  aceitar ou recusar. A proposta é conferida numa cópia do projeto (mesmo crivo do `Historico`), para a IA saber na
  hora se a validação recusaria;
- Execução: a diferença vai direto para o `Historico` (ou para o executor da tela, M.2b), com reversão se a validação
  recusar.

Proposta obsoleta (D-162, hipótese conservadora): se o projeto mudou (`Projeto.revisao`) entre o pedido e o aceite, o
aceite é recusado e a IA planeja de novo.

Rastro (seção 6, D-160): a diferença executada recebe o rótulo "IA: <descrição>" e a origem "IA: <cliente>" no
`Historico`; cada pedido de modelagem (e cada aceite ou recusa) acrescenta uma linha em `Projeto.registro_ia`. As
consultas não geram linha (não mexem no modelo).
"""
from __future__ import annotations

import copy
import dataclasses
import itertools
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

from estructo.aplicacao.catalogo import BIBLIOTECA, CATALOGO, EMISSAO, LEITURA, MODELAGEM, PONTE, PROCESSAMENTO, com_atualizador, com_emissor, com_processador, como_json, edificio_do_projeto, no_projeto
from estructo.aplicacao.catalogo_tekla import com_tekla
from estructo.modelo.comandos import ComandoRecusado, Diferenca, Historico

NIVEL_LEITURA, NIVEL_PROPOSTA, NIVEL_EXECUCAO = "Leitura", "Proposta", "Execução"
NIVEIS = (NIVEL_LEITURA, NIVEL_PROPOSTA, NIVEL_EXECUCAO)
PREFIXO_IA = "IA: "
SO_DE_FABRICA_SEM_TELA = ("listar_biblioteca", "ler_item_da_biblioteca")

# resultados gravados no registro da IA (seção 6)
PROPOSTA, ACEITA, RECUSADA_USUARIO, RECUSADA_VALIDACAO, EXECUTADA, OBSOLETA, NEGADA_NIVEL, SEM_MUDANCA = (
    "proposta", "aceita", "recusada pelo usuário", "recusada pela validação", "executada", "obsoleta",
    "negada pelo nível", "sem mudança")


class PermissaoNegada(ComandoRecusado):
    """O nível da sessão não deixa a ferramenta."""


@dataclass
class Proposta:
    id: str
    ferramenta: str
    parametros: dict
    diferenca: Diferenca
    revisao: int
    chave: Any = None

    def resumo(self) -> dict:
        return {"proposta": self.id, "ferramenta": self.ferramenta, "descricao": self.diferenca.descricao,
                "ids": self.diferenca.ids(), "revisao": self.revisao}


@dataclass
class PropostaDaBiblioteca:
    """BP.3: mudança na biblioteca do escritório. Não envelhece com a revisão do projeto: o aceite confere tudo na versão atual do arquivo."""
    id: str
    ferramenta: str
    parametros: dict
    mudanca: Any
    revisao: int

    def resumo(self) -> dict:
        return {"proposta": self.id, "ferramenta": self.ferramenta, "descricao": self.mudanca.descricao, "ids": {}, "revisao": self.revisao,
                "biblioteca": list(self.mudanca.nomes), "detalhe": self.mudanca.detalhe}


def chave_da_acao(edificio, entrada, params: dict):
    """Chave do desfazer por pavimento (J.22) no formato da tela, (edifício, pavimento): o pavimento do parâmetro
    declarado no catálogo; senão o pavimento comum dos elementos (`ids` ou `id`). Elementos de pavimentos diferentes,
    ou do edifício (pilares), vão sem chave, como ação do edifício."""
    from estructo.modelo.comandos import localizar
    if entrada.chave_pavimento:
        pav = params.get(entrada.chave_pavimento)
        return (edificio.id, pav) if pav else None
    ids = params.get("ids", params.get("id"))
    ids = [ids] if isinstance(ids, str) else list(ids or [])
    ids += [params[k] for k in ("id_a", "id_b") if isinstance(params.get(k), str)]     # unir_vigas
    pavs = {localizar(edificio, i)[1] for i in ids}
    if len(pavs) != 1 or None in pavs:
        return None
    return (edificio.id, pavs.pop())


def chave_da_diferenca(edificio, dif: Diferenca):
    """M.2c3: sem chave pelos parâmetros (pedido composto), a planta comum de tudo o que a diferença mexe; elemento do
    edifício (pilar, eixo) ou plantas diferentes: sem chave, como ação do edifício."""
    pavs = {e.pavimento_id for e in (*dif.criados, *dif.alterados, *dif.apagados)}
    if len(pavs) != 1 or "" in pavs:
        return None
    return (edificio.id, pavs.pop())


def _com_rotulo(dif: Diferenca) -> Diferenca:
    if dif.descricao.startswith(PREFIXO_IA):
        return dif
    return dataclasses.replace(dif, descricao=PREFIXO_IA + (dif.descricao or "comando"))


def conferir(projeto, dif: Diferenca) -> str:
    """Motivo pelo qual o `Historico` recusaria a diferença ("" se passa), sem mexer no projeto: aplica numa cópia
    profunda do projeto e da diferença juntos (os objetos da diferença ficam ligados à cópia)."""
    if dif.vazia:
        return ""
    copia, dif_copia = copy.deepcopy((projeto, dif))
    try:
        Historico(copia).executar(dif_copia)
    except ComandoRecusado as recusa:
        return str(recusa)
    return ""


class Sessao:
    """Uma IA conectada a um projeto. `executor(dif, chave, origem)` aplica a diferença; o padrão é
    `historico.executar` (sem tela). A borda Qt (M.2b) troca pelo `QUndoStack` da janela."""

    def __init__(self, projeto, nivel: str = NIVEL_PROPOSTA, historico: Historico | None = None,
                 cliente: str = "cliente MCP", executor: Callable | None = None,
                 relogio: Callable[[], datetime] = datetime.now, desfazer_da_ia: bool = True,
                 processador: Callable | None = None, ao_chamar: Callable | None = None,
                 emissor: Callable | None = None, atualizador: Callable | None = None, tekla=None,
                 biblioteca: Callable | None = None) -> None:
        if nivel not in NIVEIS:
            raise ValueError(f"nível desconhecido: {nivel}")
        self.projeto = projeto
        self.nivel = nivel
        self.historico = historico or Historico(projeto)
        self.cliente = cliente
        self.executor = executor or (lambda dif, chave, origem: self.historico.executar(dif, chave, origem=origem))
        self.relogio = relogio
        self.desfazer_da_ia = desfazer_da_ia     # com tela, o desfazer é o Ctrl+Z do engenheiro (QUndoStack)
        # M.3b (D-870): `processador(projeto, edificio, grupos)` roda o global; None = `execucao_global.executar`
        # (sem tela); a borda Qt põe a janela de andamento. `ao_chamar(nome, parametros)`: avisa a tela de cada
        # ferramenta que a IA chama, antes de rodar (pedido de 28/11/2026: ver as etapas passo a passo)
        self.processador = processador
        self.ao_chamar = ao_chamar
        # M.4b (D-872): `emissor(projeto, edificio, folha_ids, formatos, pasta)`; None = sem tela (só Execução); a borda
        # Qt abre a janela Emitir com o pedido, e o engenheiro emite
        self.emissor = emissor
        self.atualizador = atualizador        # SF.4: `atualizador(projeto, edificio, folha_ids)`; None = sem tela
        self.tekla = tekla                    # TK.6: `catalogo_tekla.SemTela` da borda Qt; None = sem tela, só leitura
        self.biblioteca = biblioteca          # BP.3: `biblioteca(fazer)` grava a do escritório; None = sem tela, sem arquivo
        self.propostas: dict[str, Proposta | PropostaDaBiblioteca] = {}
        self._contador = itertools.count(1)

    @property
    def origem(self) -> str:
        return PREFIXO_IA + self.cliente

    # --- registro ------------------------------------------------------------------------------------------------
    def _registrar(self, ferramenta: str, parametros: dict, resultado: str, ids: dict | None = None,
                   motivo: str = "", proposta: str = "") -> None:
        linha = {"data": self.relogio().isoformat(timespec="seconds"), "cliente": self.cliente, "nivel": self.nivel,
                 "ferramenta": ferramenta, "parametros": como_json(parametros), "resultado": resultado,
                 "ids": ids or {}, "revisao": self.projeto.revisao}
        if motivo:
            linha["motivo"] = motivo
        if proposta:
            linha["proposta"] = proposta
        self.projeto.registro_ia.append(linha)

    # --- chamada de ferramenta -----------------------------------------------------------------------------------
    def chamar(self, nome: str, parametros: dict | None = None) -> Any:
        """Executa a ferramenta `nome` do catálogo com os parâmetros JSON (unidades da borda). Leitura devolve os
        dados; Modelagem devolve um dicionário com `resultado` e, conforme o nível, a proposta ou os IDs mexidos.
        Recusa do nível sobe como `PermissaoNegada`; parâmetro inválido como `ComandoRecusado`."""
        entrada = CATALOGO.get(nome)
        if entrada is None:
            raise ComandoRecusado(f"ferramenta desconhecida: {nome}")
        params = dict(parametros or {})
        if self.ao_chamar is not None:
            self.ao_chamar(nome, params)
        if entrada.nivel == LEITURA:
            with no_projeto(self.projeto), com_tekla(self.tekla):
                dados = como_json(entrada.funcao(self.projeto, **params))
            if nome in SO_DE_FABRICA_SEM_TELA and self.biblioteca is None:
                dados["aviso"] = "sem o Estructo aberto, a biblioteca do escritório não foi lida: só os itens de fábrica e os que o projeto traz"
            return dados
        if entrada.nivel == PROCESSAMENTO:          # D-870: não mexe no modelo; vale em qualquer nível, com registro
            try:
                with no_projeto(self.projeto), com_processador(self.processador):
                    resultado = entrada.funcao(self.projeto, **params)
            except ComandoRecusado as recusa:
                self._registrar(nome, params, RECUSADA_VALIDACAO, motivo=str(recusa))
                raise
            self._registrar(nome, params, EXECUTADA)
            return como_json(resultado)
        if entrada.nivel == EMISSAO:
            if self.nivel == NIVEL_LEITURA or (self.emissor is None and self.nivel != NIVEL_EXECUCAO):
                self._registrar(nome, params, NEGADA_NIVEL)
                raise PermissaoNegada(f"{nome}: sem o Estructo aberto, só vale no nível Execução" if
                                      self.nivel != NIVEL_LEITURA else f"{nome}: a sessão está no nível Leitura")
            try:
                with no_projeto(self.projeto), com_emissor(self.emissor), com_atualizador(self.atualizador):
                    resultado = entrada.funcao(self.projeto, **params)
            except ComandoRecusado as recusa:
                self._registrar(nome, params, RECUSADA_VALIDACAO, motivo=str(recusa))
                raise
            self._registrar(nome, params, EXECUTADA)
            return como_json(resultado)
        if entrada.nivel == PONTE:                  # D-3332: a pessoa conclui na tela, também no nível Execução
            if self.nivel == NIVEL_LEITURA:
                self._registrar(nome, params, NEGADA_NIVEL)
                raise PermissaoNegada(f"{nome}: a sessão está no nível Leitura")
            try:
                with no_projeto(self.projeto), com_tekla(self.tekla):
                    resultado = entrada.funcao(self.projeto, **params)
            except ComandoRecusado as recusa:
                self._registrar(nome, params, RECUSADA_VALIDACAO, motivo=str(recusa))
                raise
            self._registrar(nome, params, ACEITA)
            return como_json(resultado)
        if entrada.nivel == BIBLIOTECA:
            return self._propor_na_biblioteca(entrada, params)
        assert entrada.nivel == MODELAGEM
        if self.nivel == NIVEL_LEITURA:
            self._registrar(nome, params, NEGADA_NIVEL)
            raise PermissaoNegada(f"{nome}: a sessão está no nível Leitura; o engenheiro escolhe o nível")
        if self.nivel == NIVEL_EXECUCAO and not entrada.desfaz:
            self._registrar(nome, params, NEGADA_NIVEL)
            raise PermissaoNegada(f"{nome}: ação que não se desfaz pede confirmação do engenheiro")
        edificio_id = params.pop("edificio_id", "")
        params_log = {**params, **({"edificio_id": edificio_id} if edificio_id else {})}
        try:                                        # o planejador também valida (ex.: largura negativa)
            edificio = edificio_do_projeto(self.projeto, edificio_id)
            chave = chave_da_acao(edificio, entrada, params)
            with no_projeto(self.projeto):
                dif = _com_rotulo(entrada.funcao(edificio, **params))
            chave = chave or chave_da_diferenca(edificio, dif)
        except ComandoRecusado as recusa:
            self._registrar(nome, params_log, RECUSADA_VALIDACAO, motivo=str(recusa))
            return {"resultado": RECUSADA_VALIDACAO, "motivo": str(recusa)}
        if dif.vazia:
            self._registrar(nome, params_log, SEM_MUDANCA)
            return {"resultado": SEM_MUDANCA, "revisao": self.projeto.revisao}
        if self.nivel == NIVEL_PROPOSTA:
            motivo = conferir(self.projeto, dif)
            if motivo:
                self._registrar(nome, params_log, RECUSADA_VALIDACAO, dif.ids(), motivo)
                return {"resultado": RECUSADA_VALIDACAO, "motivo": motivo}
            prop = Proposta(f"P{next(self._contador)}", nome, params_log, dif, self.projeto.revisao, chave)
            self.propostas[prop.id] = prop
            self._registrar(nome, params_log, PROPOSTA, dif.ids(), proposta=prop.id)
            return {"resultado": PROPOSTA, **prop.resumo(),
                    "aviso": "aguarda o aceite do engenheiro no Estructo"}
        try:
            self.executor(dif, chave, self.origem)
        except ComandoRecusado as recusa:
            self._registrar(nome, params_log, RECUSADA_VALIDACAO, dif.ids(), str(recusa))
            return {"resultado": RECUSADA_VALIDACAO, "motivo": str(recusa)}
        self._registrar(nome, params_log, EXECUTADA, dif.ids())
        return {"resultado": EXECUTADA, "descricao": dif.descricao, "ids": dif.ids(),
                "revisao": self.projeto.revisao}

    def _propor_na_biblioteca(self, entrada, params: dict) -> dict:
        from estructo.aco import biblioteca as bb
        nome = entrada.nome
        if self.nivel == NIVEL_LEITURA:
            self._registrar(nome, params, NEGADA_NIVEL)
            raise PermissaoNegada(f"{nome}: a sessão está no nível Leitura; o engenheiro escolhe o nível")
        if self.biblioteca is None:
            self._registrar(nome, params, NEGADA_NIVEL)
            raise PermissaoNegada(f"{nome}: a biblioteca do escritório só muda com o Estructo aberto, pelo aceite do engenheiro")
        try:
            mudanca = entrada.funcao(self.projeto, **params)
            mudanca.fazer(bb.copia(bb.do_escritorio()))
        except (ValueError, TypeError, ArithmeticError) as erro:
            self._registrar(nome, params, RECUSADA_VALIDACAO, motivo=str(erro))
            return {"resultado": RECUSADA_VALIDACAO, "motivo": str(erro)}
        prop = PropostaDaBiblioteca(f"P{next(self._contador)}", nome, params, mudanca, self.projeto.revisao)
        self.propostas[prop.id] = prop
        self._registrar(nome, params, PROPOSTA, proposta=prop.id)
        return {"resultado": PROPOSTA, **prop.resumo(), "aviso": "aguarda o aceite do engenheiro no Estructo"}

    def _aceitar_na_biblioteca(self, prop: PropostaDaBiblioteca):
        try:
            self.biblioteca(prop.mudanca.fazer)
        except (ValueError, OSError) as erro:
            self._registrar(prop.ferramenta, prop.parametros, RECUSADA_VALIDACAO, motivo=str(erro), proposta=prop.id)
            raise ComandoRecusado(str(erro)) from erro
        self._registrar(prop.ferramenta, prop.parametros, ACEITA, proposta=prop.id)
        return prop.mudanca

    # --- propostas (ações do engenheiro, nunca ferramentas da IA) -------------------------------------------------
    def listar_propostas(self) -> list[dict]:
        return [p.resumo() for p in self.propostas.values()]

    def _proposta(self, ident: str) -> Proposta:
        prop = self.propostas.get(ident)
        if prop is None:
            raise ComandoRecusado(f"proposta {ident} não existe")
        return prop

    def aceitar(self, ident: str):
        """O engenheiro aceita: executa a diferença com o rótulo e a origem da IA. Obsoleta (o projeto mudou desde o
        pedido) ou recusada pela validação: sai da lista, o modelo fica como estava e sobe `ComandoRecusado`."""
        prop = self._proposta(ident)
        del self.propostas[ident]
        if isinstance(prop, PropostaDaBiblioteca):
            return self._aceitar_na_biblioteca(prop)
        if prop.revisao != self.projeto.revisao:
            motivo = (f"proposta {ident} obsoleta: o projeto mudou (revisão {prop.revisao} → "
                      f"{self.projeto.revisao}); a IA precisa planejar de novo")
            self._registrar(prop.ferramenta, prop.parametros, OBSOLETA, prop.diferenca.ids(), motivo, ident)
            raise ComandoRecusado(motivo)
        try:
            self.executor(prop.diferenca, prop.chave, self.origem)
        except ComandoRecusado as recusa:
            self._registrar(prop.ferramenta, prop.parametros, RECUSADA_VALIDACAO, prop.diferenca.ids(), str(recusa),
                            ident)
            raise
        self._registrar(prop.ferramenta, prop.parametros, ACEITA, prop.diferenca.ids(), proposta=ident)
        return prop.diferenca

    def previa(self, ident: str):
        """M.2b2: prévia fantasma da proposta (planta e 3D), calculada numa cópia; o modelo não muda."""
        from estructo.mcp.previa import previa_da_diferenca
        prop = self._proposta(ident)
        if isinstance(prop, PropostaDaBiblioteca):
            return None                              # nada muda na planta nem no 3D
        if prop.revisao != self.projeto.revisao:     # D-162: a diferença foi planejada sobre outro estado do modelo
            raise ComandoRecusado(f"proposta {ident} obsoleta: o projeto mudou; sem prévia")
        return previa_da_diferenca(self.projeto, prop.diferenca)

    def recusar(self, ident: str) -> None:
        prop = self._proposta(ident)
        del self.propostas[ident]
        self._registrar(prop.ferramenta, prop.parametros, RECUSADA_USUARIO, {} if isinstance(prop, PropostaDaBiblioteca) else prop.diferenca.ids(),
                        proposta=ident)

    # --- desfazer da IA (sem tela) -------------------------------------------------------------------------------
    def desfazer(self) -> dict:
        """Execução, sem tela: desfaz a última ação do projeto se foi desta IA (nunca a do engenheiro)."""
        if not self.desfazer_da_ia:
            raise PermissaoNegada("desfazer: na sessão com tela o desfazer é do engenheiro (Ctrl+Z)")
        if self.nivel != NIVEL_EXECUCAO:
            raise PermissaoNegada("desfazer: só no nível Execução")
        pilha = self.historico.desfazer_pilha
        if not pilha or self.historico.origem(pilha[-1]) != self.origem:
            raise ComandoRecusado("a última ação não foi desta IA; o desfazer fica com o engenheiro")
        dif = pilha[-1]
        self.historico.desfazer()
        self._registrar("desfazer", {}, "desfeita", dif.ids())
        return {"resultado": "desfeita", "descricao": dif.descricao, "ids": dif.ids(),
                "revisao": self.projeto.revisao}
