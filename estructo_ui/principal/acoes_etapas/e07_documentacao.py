"""Ações dos comandos: etapa 7, «Documentação».

I1 da revisão do código (10/12/2026): cada etapa registra os seus comandos num arquivo seu, e
`JanelaPrincipal._ligar_comandos` só percorre as listas; comando novo não toca mais a janela principal. Cada linha:
(id do comando, nome do método da janela) ou (id, função que recebe a janela)."""
from __future__ import annotations

ACOES = (
    ("documentacao.planta_dxf", "exportar_planta_dxf"),  # P.7l1
    ("documentacao.exportar", lambda j: j.emitir_folhas()),  # P.7l (DOC-19)
    ("documentacao.anotacoes", "editar_anotacoes"),  # D.2O.1
    ("documentacao.gerar_viewer", lambda j: j.gerar_viewer()),  # G14V.2
    ("documentacao.criar_folha", "criar_folha"),  # D.2O.2
    ("documentacao.lista_emissao", "editar_lista_emissao"),
    ("documentacao.memorial", "abrir_memorial"),
    ("documentacao.criterios_pranchas", "editar_criterios_pranchas"),  # D.2O.3
    ("documentacao.nomenclatura_folhas", "editar_nomenclatura_folhas"),  # 25/11/2026
    ("documentacao.estilo_perspectivas", "editar_estilo_perspectivas"),  # G.10
    ("documentacao.gerar_detalhamento", "gerar_detalhamento"),  # 25/11/2026
    ("documentacao.planta_cargas", lambda j: _planta_cargas(j)),  # 13/12/2026
)


def _planta_cargas(janela) -> None:
    from estructo_ui.janelas.planta_cargas import abrir
    abrir(janela)
