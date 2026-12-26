"""Dicas dos botões: Análise (I2 da revisão do código, 10/12/2026: um arquivo por
etapa; `dicas_botoes.DICAS_BOTOES` junta todos)."""
from __future__ import annotations

DICAS = {
    # --- Análise --------------------------------------------------------------------------------------------------
    "analise.processar": "Processa o edifício (F5). Só roda sem erros de consistência; abre antes o plano do que "
                         "será feito.",
    "analise.modelo_analitico": "Mostra o modelo analítico (pórtico e grelhas) numa janela própria, sem o sólido.",
    "analise.visualizador_esforcos": "Esforços e deslocamentos do pórtico espacial e das grelhas em 3D, como o "
                                     "visualizador do TQS: diagramas em cores com legenda, pavimento inicial e final, "
                                     "árvore do edifício e os dados do elemento escolhido.",
    "analise.estabilidade": "Estabilidade global com o vento: γz e α de cada caso, FAVt e γz de cada combinação, "
                            "gráfico polar por ângulo e a explicação de cada número (15.5.2 e 15.5.3).",
    "analise.interacao_solo": "Interação solo-estrutura: molas do solo pela sondagem de cada fundação, edifício resolvido com elas, "
                              "capacidade, recalque e diagramas de cada fuste. A fundação só entra no pórtico do edifício quando você a "
                              "agrega.",
    "analise.nlfg": "Pórtico não linear físico e geométrico (NLFG): cada combinação de ELU com a rigidez da armadura "
                    "detalhada e o equilíbrio na posição deformada. Mostra a rigidez que sobra em cada pilar e viga e "
                    "os que não passam.",
    "analise.diagramas": "Diagramas de momento da grelha do pavimento, por combinação.",
    "analise.deformada": "Deformada (flechas) da grelha do pavimento, por combinação.",
    "analise.reacoes": "Reações de apoio da grelha do pavimento, por combinação.",
    "analise.relatorios": "Relatórios do último processamento: validação e aceite por grupo (vigas, pilares, lajes, "
                          "fundações, muros), com aproveitamento e taxas; clique para descer ao elemento e ao lance.",
    "metalica.otimizar_perfis": "Procura o perfil mais leve que atende em cada grupo de pilares, vigas e barras de aço, refazendo o pórtico a "
                                "cada troca. Mostra o antes e o depois; o Aplicar troca no modelo e processa de novo.",
    "protensao.lajes": "Editor de lajes protendidas do pavimento atual, como o do TQS: lança as RPUs (regiões de "
                       "protensão uniforme) e as RTEs (regiões de transferência de esforços) e verifica a consistência.",
    "analise.diagramas_viga": "M, V, T e flecha da viga escolhida, por combinação, com os apoios alinhados. Processa "
                              "a grelha se ainda não houver.",
}
