"""P.17g (Eng. Rodrigo, 21/11/2026, D-392 item 10): referências externas na árvore e no painel Propriedades.

Na árvore do edifício, cada pavimento tem a pasta «Referências externas» com as referências inseridas nele. O painel
mostra o arquivo ligado e o estado (em dia, alterado, não encontrado) e configura, pelo comando de domínio
`configurar_referencia` (um Ctrl+Z): visível, cores originais do DXF, seleção bloqueada e escala. Os botões ao lado do
arquivo recarregam o DXF ou ligam outro arquivo (`recarregar_referencia`).
"""
from __future__ import annotations

from pathlib import PurePosixPath, PureWindowsPath
from typing import Any

from estructo.desenho import referencia_externa as rx
from estructo.propriedades import CALCULADO, ESCOLHA, NUMERO, DescricaoObjeto, Propriedade

PASTA = ("referencias", "Referências externas", "planta")
ACAO_RECARREGAR, ACAO_TROCAR = "recarregar_referencia", "trocar_referencia"
_SIM_NAO = (("Sim", True), ("Não", False))

DESCRICAO_REFERENCIA = DescricaoObjeto("Referência externa", "planta", (
    Propriedade("nome", "Nome", "Identificação", CALCULADO, calcular=lambda o: o.get("nome")),
    Propriedade("arquivo", "Arquivo DXF ligado", "Arquivo", CALCULADO, calcular=lambda o: o.get("arquivo"),
                botoes=((ACAO_RECARREGAR, "", "Recarregar"), (ACAO_TROCAR, "", "Trocar arquivo…"))),
    Propriedade("pasta", "Pasta", "Arquivo", CALCULADO, calcular=lambda o: o.get("pasta")),
    Propriedade("estado", "Estado", "Arquivo", CALCULADO, calcular=lambda o: o.get("estado")),
    Propriedade("visivel", "Visível", "Exibição", ESCOLHA, opcoes=_SIM_NAO),
    Propriedade("cores_originais", "Mostrar cores originais", "Exibição", ESCOLHA, opcoes=_SIM_NAO,
                ajuda="Sim: as cores do DXF (camada, bloco ou da entidade). Não: tudo em cinza, como fundo."),
    Propriedade("bloqueada", "Bloquear seleção", "Exibição", ESCOLHA, opcoes=_SIM_NAO,
                ajuda="Sim: o clique e a janela de seleção da planta não pegam a referência."),
    Propriedade("escala", "Escala (1 = a do DXF)", "Exibição", NUMERO, grandeza="adimensional", minimo=0.0,
                minimo_inclusivo=False, casas=4,
                ajuda="Fator sobre o desenho, em torno do ponto de inserção."),
))


def rotulo_na_arvore(desenho) -> str:
    """Nome da referência na árvore; «(oculta)» quando desligada."""
    return desenho.nome + ("" if rx.config(desenho)["visivel"] else " (oculta)")


class AtributosReferencia:
    """Adaptador do painel (aplica pelo comando de domínio, `dominio`)."""
    tipo_titulo = "Referência externa"
    dominio = True
    referencia_externa = True

    def __init__(self, desenho, edificio, pasta_projeto=None) -> None:
        self.obj, self.edificio, self.pasta_projeto = desenho, edificio, pasta_projeto

    def titulos_em_uso(self) -> list[str]:
        return [self.obj.nome]

    def get(self, chave: str, padrao: Any = None) -> Any:
        if chave == "nome":
            return self.obj.nome
        if chave == "estado":
            return rx.estado(self.obj, self.pasta_projeto)
        cfg = rx.config(self.obj)
        if chave in ("arquivo", "pasta"):                  # o nome curto ao lado dos botões; a pasta embaixo
            if not cfg["arquivo"]:
                return "(cópia sem arquivo ligado)" if chave == "arquivo" else "—"
            caminho = PureWindowsPath(cfg["arquivo"]) if "\\" in cfg["arquivo"] else PurePosixPath(cfg["arquivo"])
            return caminho.name if chave == "arquivo" else str(caminho.parent)
        return cfg.get(chave, padrao)

    def __getitem__(self, chave: str) -> Any:
        return self.get(chave)

    def campos_do_dominio(self, alteracoes: dict[str, Any]) -> dict[str, Any]:
        campos = {k: v for k, v in alteracoes.items() if k in rx.CAMPOS_CONFIGURAVEIS}
        if "escala" in campos:
            campos["escala"] = float(campos["escala"])
        return campos
