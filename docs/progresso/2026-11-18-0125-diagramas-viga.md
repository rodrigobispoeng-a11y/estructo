## 18/11/2026 01h25 UTC — Tela «Diagramas da viga» (fatia 1)

Item: visualização dos esforços da viga isolada (proposta visual 06 com os ajustes do Eng. Rodrigo).

## O que mudou
- `estructo/vigas/diagramas.py` (sem Qt): M, V, N, T e w por combinação, extremos com a combinação, envoltória,
  trechos entre apoios, pontos de divisão (12 por trecho; 24 nas auxiliares) e reações (R = V(c⁺) − V(c⁻)).
- `estructo/vigas/diagramas_dxf.py`: exportação DXF (esquema da viga, diagramas, ordenadas, valores, reações,
  linhas auxiliares; textos em Romans).
- `estructo_ui/janelas/diagramas_viga.py`: abas Diagramas, Valores, Resumo e Deslocamentos; comando
  Resultados › Diagramas da viga.

## Aprovação
Aba Diagramas aprovada pelo Eng. Rodrigo em 18/11/2026 01h22 UTC («chegamos ao resultado que eu queria»).
Fórmula: esquema no modelo do TQS; Mk/Vk/Nk/Tk/w com rótulo curto; 12 divisões por trecho com ordenadas e valores
intermediários (padrão); extremos só com o valor; sem números no eixo x; vista não enquadrada por padrão com zoom e
movimento; opções de enquadrar, linhas auxiliares a 1/24, reações, envoltória, escala fixa; DXF.

## Fase concluída
18/11/2026 01h31 UTC: o Eng. Rodrigo deu a fase dos diagramas como superada, depois de ver as abas Valores e
Resumo e o modo escuro. A aba Deslocamentos saiu (repetia as outras). As cores do desenho seguem o tema.
Próximo passo registrado no ROADMAP (V.8a): botão «Diagramas» no editor de armaduras da viga, com os diagramas
junto do detalhe de armação, no mesmo padrão.

## Pendências
- Nk vem zerado da grelha (sem esforço normal); valores reais quando a viga vier do pórtico.
- Valores em 1/12 interpolados entre as estações da grelha (10 cm).
