"""Ações dos comandos: comandos fora da ribbon (arquivo, programa, janela, abas contextuais).

I1 da revisão do código (10/12/2026): cada etapa registra os seus comandos num arquivo seu, e
`JanelaPrincipal._ligar_comandos` só percorre as listas; comando novo não toca mais a janela principal. Cada linha:
(id do comando, nome do método da janela) ou (id, função que recebe a janela)."""
from __future__ import annotations

from estructo.estilo3d import EXIBICOES

ACOES = (
    ("projeto.novo", "novo_projeto"),
    ("projeto.abrir", "abrir_projeto"),
    ("projeto.salvar", "salvar_projeto"),
    ("ver.lado_a_lado", "_mostrar_menu_arranjo"),
    ("ver.plotagem", "alternar_plotagem"),
    ("ver.verificacao", "alternar_verificacao"),  # J.14b
    ("ver.parametros", "editar_parametros_visualizacao"),
    ("ver.estilos_plotagem", "editar_estilos_plotagem"),
    ("programa.configuracoes", "abrir_configuracoes"),
    ("programa.sobre", "abrir_sobre"),
    ("programa.manual", "abrir_manual"),  # MA.1
    ("programa.licenca", "abrir_licenca"),  # G15.2 (D-920)
    ("programa.ajuda", "abrir_ajuda_comandos"),  # D-640: F1
    ("editar.desfazer", "desfazer_modelo"),
    ("editar.refazer", "refazer_modelo"),
    ("programa.pesquisar", "_focar_pesquisa"),
    ("edificio.editar", lambda j: j._editar_edificio_selecionado("edificio")),
    ("pavimento.editar", lambda j: j._editar_edificio_selecionado("pavimento")),
    ("pavimento.tornar_atual", "_tornar_pavimento_atual"),
    ("material.editar", "editar_materiais"),
    ("secao.editar", "editar_secoes"),
    # aba Modelo (D.2J)
    ("modelo.pavimento_atual", "_escolher_pavimento_atual"),
    ("modelo.pavimento_acima", lambda j: j.mudar_pavimento(-1)),
    ("modelo.pavimento_abaixo", lambda j: j.mudar_pavimento(+1)),
    ("vigas.apoios", "iniciar_apoios"),
    ("pilares.nascer_morrer", "nascer_morrer"),
    ("editar.colar", "colar"),
    ("ver.vista3d_janela", "abrir_vista3d_em_janela"),  # pedido de 11/11/2026 18h37
    ("colocar.viga.entre_pilares", "iniciar_viga_entre_pilares"),  # 18h38
    # P.16a: os modos da aba «Colocar» e os comandos do modelador que já tinham o motor
    ("colocar.pilar.ponto", lambda j: j.iniciar_comando("modelagem.pilar")),
    ("colocar.viga.linha", lambda j: j.iniciar_comando("modelagem.viga")),
    ("colocar.viga.cadeia", "colocar_viga_em_cadeia"),  # P.16b
    ("colocar.laje.contorno", lambda j: j.colocar_laje("contorno")),
    ("colocar.laje.ponto_interno", lambda j: j.colocar_laje("ponto")),
    ("colocar.laje.retangulo", lambda j: j.colocar_laje("retangulo")),
    ("pilares.editar", lambda j: j.editar_selecionado(("Pilar",), "Editar pilar")),
    ("vigas.editar", lambda j: j.editar_selecionado(("Viga",), "Editar viga")),
    ("lajes.editar", lambda j: j.editar_selecionado(("Laje",), "Editar laje")),
    ("lajes.aberturas", "iniciar_abertura"),
    ("ver.distancia", "medir_distancia"),
    ("ver.vista3d", "mostrar_vista3d"),
    *((f"ver.exibicao_{k}", lambda j, k=k: j.definir_exibicao_3d(k)) for k in EXIBICOES),
)
