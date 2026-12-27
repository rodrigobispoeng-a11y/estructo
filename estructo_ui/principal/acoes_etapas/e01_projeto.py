"""Ações dos comandos: etapa 1, «Projeto».

I1 da revisão do código (10/12/2026): cada etapa registra os seus comandos num arquivo seu, e
`JanelaPrincipal._ligar_comandos` só percorre as listas; comando novo não toca mais a janela principal. Cada linha:
(id do comando, nome do método da janela) ou (id, função que recebe a janela)."""
from __future__ import annotations

from estructo_ui.principal import perfis_e_materiais

ACOES = (
    ("projeto.edificio", "editar_edificio"),
    ("projeto.pavimentos", "editar_edificio"),
    ("projeto.novo_edificio", "novo_edificio"),
    ("projeto.unidades", "editar_unidades"),
    ("projeto.materiais", "editar_materiais"),
    ("projeto.perfis_e_materiais", perfis_e_materiais.abrir_central),          # BP.1
    # projeto.secoes saiu (22/11/2026): a seção é do elemento; `editar_secoes` fica para o catálogo antigo
    ("projeto.criterios", "editar_criterios"),
    ("projeto.criterios_alterados", lambda j: j.editar_criterios(so_alterados=True)),
    ("programa.camadas", "editar_camadas"),
    ("projeto.tabela_cargas", "editar_tabela_cargas"),
    ("projeto.biblioteca_salvar", "salvar_biblioteca"),
    ("projeto.biblioteca_aplicar", "aplicar_biblioteca"),
    # 22/11/2026 (Eng. Rodrigo): a durabilidade (CAA, controle, cobrimentos) é do edifício; o botão abre a aba
    # Cobrimentos dos Dados do edifício de trabalho, sem repetir a tabela numa janela do projeto
    ("projeto.durabilidade",
     lambda j: j.editar_edificio(getattr(j._edificio_de_trabalho(), "id", None), aba="Cobrimentos")),
    ("projeto.incendio", "editar_durabilidade"),
    ("projeto.funcionalidades", "editar_funcionalidades"),
    ("projeto.esquema_plotagem", "editar_esquema_plotagem"),  # J.14c
    ("projeto.config_dwg", "editar_config_dwg"),  # J.14d
)
