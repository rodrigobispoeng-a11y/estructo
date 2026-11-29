"""O que o modo de LEITURA E EMISSÃO deixa fazer (D-920: sem licença válida o programa nunca perde nem bloqueia
arquivo; abre, mostra, emite o que já foi calculado e salva). Tudo o que muda o modelo, processa ou dimensiona fica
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


AVISO_LEITURA = ("Modo de leitura e emissão: a licença deste computador não está ativa. Abrir, ver, emitir e salvar "
                 "continuam liberados; para editar, processar ou dimensionar, ative em Arquivo › Licença.")
