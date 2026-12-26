## 26/12/2026 — VN.1, calculadora de vento em edificações

- Ferramentas › Calculadora › «Vento», só no edifício metálico. Nove tipos: galpão de uma e de duas águas, telhado múltiplo simétrico, em serra e shed, cobertura isolada
  de uma água, de duas e com calha central, e muro. Conta pela NBR 6123:2023.
- Para cada direção do vento: S1, S2, S3, Vk e q, Ce e cpi por superfície, pressão, carga por metro no pórtico, arrasto, atrito e arrancamento. As sucções locais
  de telhas e fixações ficam numa aba própria.
- A figura mostra o corte com as pressões do caso e a planta com as zonas. O V0 pode vir do mapa de isopletas. Memorial em PDF.
- Nada muda no projeto nem nos cálculos existentes: usa os coeficientes de telhado e parede das MET.21m e MET.21n sem alterá-los.
- Testes: `tests/test_calculadora_vento_vn1.py`, com as contas à mão, e `tests/test_calculadora_vento_janela_vn1.py`. Captura: `tools/bench/capturar_vn1.py`.
- Hipóteses: D-4010. Atrito da cobertura isolada, 0,5 como impresso na norma: D-4011, aberta.

Pendências: comparar com o Notus (VN.2).

AGUARDA VALIDAÇÃO: ok visual do Eng. Rodrigo na tela da calculadora.

Revisão independente (26/12/2026): reprovou a primeira versão por dois erros nos telhados múltiplos, corrigidos com teste. A sucção das bordas da frente e dos fundos
no primeiro e no último tramo era −1,5 e é −2,0; a abertura nas faces verticais do shed usava o Ce das águas. As melhorias apontadas também entraram.
