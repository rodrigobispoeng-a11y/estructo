"""O que o modo de LEITURA deixa fazer. Ele só aparece quando a licença termina com o programa aberto (D-923), até a
pessoa entrar de novo ou fechar: nada do projeto se perde; dá para ver, emitir o que já foi calculado e salvar. Tudo o que muda o modelo, processa ou dimensiona fica
bloqueado com o aviso «Arquivo › Licença».

Lista por id de comando (estructo_ui/comandos.py); um teste confere que todos os ids existem.
"""
from __future__ import annotations

# prefixos liberados: programa (ajuda, sobre, licença, preferências), vistas, janelas, etapas e navegação
PREFIXOS_LIVRES = ("programa.", "ver.", "janela.", "etapa.", "modelo.pavimento_", "editar.filtro")

COMANDOS_LIVRES = frozenset({
    # arquivo
    "projeto.abrir", "projeto.salvar",
    # navegação e consulta
    "modelagem.capturas", "modelo.capturas", "modelo.parametros_visualizacao", "modelo.referencias_visiveis",
    "modelo.visualizacao_3d", "editar.semelhantes", "ferramentas.medir", "ferramentas.listagens",
    # resultados já calculados (só leitura)
    "analise.deformada", "analise.diagramas", "analise.diagramas_viga", "analise.reacoes",
    "analise.visualizador_esforcos", "analise.modelo_analitico", "analise.estabilidade",
    # emissão do que já foi calculado
    "documentacao.exportar", "documentacao.lista_emissao", "documentacao.lista_ferros", "documentacao.memorial",
    "documentacao.planta_dxf", "detalhamento.pranchas",
    "bim.exportar_ifc", "bim.exportar_dxf_3d", "bim.relatorio_compatibilizacao", "bim.comparar_tqs",
})


def livre_em_leitura(id_comando: str) -> bool:
    return id_comando in COMANDOS_LIVRES or id_comando.startswith(PREFIXOS_LIVRES)


AVISO_LEITURA = ("A licença deste computador terminou: dá para ver, emitir e salvar, mas não para editar. Para continuar, "
                 "abra Arquivo › Licença.")
