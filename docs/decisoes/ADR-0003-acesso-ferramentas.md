# ADR-0003 — Arquitetura de acesso às ferramentas
Estado: Aprovado por Eng. Rodrigo em 05/11/2026 (as dez decisões da seção 8, sem ajustes) | Proposto em: 05/11/2026 | Gate: G00 (Fase D, antes do aceite da interface D.3)

## Problema
O programa final terá centenas de comandos e de critérios, como o TQS (só o modelador do TQS V22
tem 17 abas e cerca de 240 botões; só os critérios do modelador são cerca de 100). A fila atual de
10 abas fixas do ribbon (B.2) não escala: cada tipo de elemento vira uma aba, e criar, editar,
processar e configurar ficam misturados. O Eng. Rodrigo pediu uma forma melhor de acessar as
ferramentas, mesclando ideias do SCIA Engineer, do TQS e do Revit, sem copiar o TQS.

## Alternativas consideradas
1. **Ribbon por disciplina, estilo TQS** (uma aba por sistema/elemento, Critérios em cada uma).
   Familiar, mas repete comandos e critérios por sistema e cresce sem limite.
2. **Ribbon por tarefa, estilo Revit** (abas Estrutura, Anotar, Analisar, Gerenciar, Modificar +
   aba contextual). Escala bem para edição, mas não mostra o fluxo de cálculo nem o que está
   desatualizado.
3. **Árvore de processo, estilo SCIA** (navegação pelo fluxo do cálculo). Mostra a ordem do
   trabalho, mas esconde a edição gráfica atrás de menus.
4. **Proposta: fluxo + contexto + busca.** Barra de etapas na ordem do trabalho (SCIA), ribbon
   enxuto por etapa com grupos em ordem fixa (padrão Editar → Processar → Visualizar do TQS),
   aba contextual e barra de opções (Revit), inspector não modal com tipo × instância,
   Central de critérios única com lançador ⚙ por grupo e busca universal.

## Evidências
- Inventário de 40 telas do TQS V22 (Gerenciador, sistemas, Modelador, diálogos de propriedades,
  critérios, tabela de cargas, processamento global, listagem de combinações), resumido em
  `docs/interface/ACESSO-FERRAMENTAS.md` seção 1. As telas ficam fora do repositório público.
- Mecanismos já prontos no Estructo: ribbon declarativo (`estructo_ui/ribbon.py`), registro
  central de comandos com pesquisa e atalhos (B.4), painéis com layout salvo (B.3), inspector
  declarativo (B.6), critérios como objeto com origem e escopo (C.7).

## Restrições
PLANEJAMENTO 3 (Conceito A, contrato de interação), 7.2 (critério como objeto), 8.3
(invalidação por dependência); Windows; PySide6 (ADR-0002); nenhum texto ou tabela de norma
transcrita no repositório; nenhuma tela do TQS no repositório.

## Escolha proposta
Alternativa 4, descrita em `docs/interface/ACESSO-FERRAMENTAS.md` (seções 3 e 5), com as dez
decisões da seção 8 daquele documento.

## Consequências
- O ribbon da B.2 é redeclarado por etapa; o registro de comandos ganha etapa, contexto de
  seleção, critérios associados e palavras-chave.
- A tela de critérios da C.7 vira a Central, com filtro por assunto e vínculo com as etapas.
- A D.1 vira Arquivo → Preferências.
- Novo item D.2B no ROADMAP (reorganização do shell), antes do aceite D.3.
- Limites de crescimento verificados por teste (etapas, abas, grupos, comandos na busca).

## Condição de revisão
Rever se o teste dos 20 comandos (seção 6 do documento) falhar no protótipo, ou se alguma etapa
precisar de mais de 7 abas.
