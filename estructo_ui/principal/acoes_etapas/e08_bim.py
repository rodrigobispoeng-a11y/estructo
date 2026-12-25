"""Ações dos comandos: etapa 8, «BIM».

I1 da revisão do código (10/12/2026): cada etapa registra os seus comandos num arquivo seu, e
`JanelaPrincipal._ligar_comandos` só percorre as listas; comando novo não toca mais a janela principal. Cada linha:
(id do comando, nome do método da janela) ou (id, função que recebe a janela)."""
from __future__ import annotations

from estructo_ui import comandos_tekla
from estructo_ui.principal import edificio_do_ifc

ACOES = (
    ("bim.compatibilizacao", lambda j: j.editar_anotacoes(compatibilizacao=True)),
    ("bim.relatorio_compatibilizacao", "janela_compatibilizacao"),
    ("bim.importar_ifc", lambda j: j.importar_ifc()),  # 28/11/2026
    ("bim.edificio_do_ifc", lambda j: edificio_do_ifc.importar(j)),  # 25/12/2026, MET.22d
    ("bim.exportar_ifc", lambda j: j.exportar_ifc()),  # 28/11/2026, IFC4
    ("bim.interferencias", lambda j: j.verificar_interferencias()),  # 28/11/2026
    ("bim.exportar_dxf_3d", lambda j: j.exportar_dxf_3d()),
    ("bim.importar_tekla", comandos_tekla.importar),  # TK.1 (25/12/2026)
    ("bim.atualizar_tekla", comandos_tekla.atualizar),  # TK.2
    ("bim.enviar_tekla", comandos_tekla.enviar),
    ("bim.bcf", lambda j: j._mostrar_menu(j.menu_bcf(), "bim.bcf")),
)
