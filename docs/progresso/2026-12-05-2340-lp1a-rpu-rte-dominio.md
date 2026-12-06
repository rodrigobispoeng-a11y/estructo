## 05/12/2026 — LP.1a RPU e RTE no domínio do pavimento

Frente nova «Lajes protendidas e editor de lajes protendidas» (Eng. Rodrigo, 05/12/2026): editor igual ao do TQS
(EAGLPRO), vinculado ao pavimento; RPU e RTE só no editor, nunca no modelador. O levantamento do EAGLPRO (todas as
abas, comandos, janelas, Detalhar todas, Calcular hiperestático, cabos, diagramas em planta e o efeito do
processamento global na grelha e no pórtico) está na pasta do projeto, fora do repositório (material do TQS).

- `estructo/modelo/protensao_lajes.py`: `RegiaoProtensaoUniforme` (linha, largura, alinhamento, bordas 1/2 ou
  inteira, ancoragem, direção, nº de cabos, cordoalhas, bitola, perda estimada 15 %, Cp,s/Cp,i 3,5 cm, hiperestático
  calculado) e `RegiaoTransferenciaEsforcos` (contorno, ângulo de projeção, divisão em %).
- Geometria: contorno da faixa, polilinha deslocada em esquadria, espaçamento s = L/(N − 1 + fe + fd) (conferido no
  TQS: 2385 cm, 100 cabos → 23,85 cm), posição e traçado em planta de cada cabo.
- Consistência (botão «Verificar» do TQS): divisão ≠ 100 %, RPU inexistente na RTE, RPU fora das lajes, linha ou
  largura inválida (erros); pavimento sem a marca de protendido (aviso).
- `Pavimento.rpus`/`rtes`, comandos de domínio (criar, copiar com a RTE seguindo a cópia da RPU, espelhar trocando
  esquerda e direita, desfazer), arquivo provisório, validação, modelo do edifício e aviso na ida ao TQS.
- Hipóteses: D-1150 (lado da faixa no alinhamento) e D-1151 (ponta «esquerda» da ancoragem).
- Teste: `tests/test_protensao_lajes_rpu.py` (oráculos à mão e o espaçamento do TQS).
- Próximo: LP.1b, a janela do editor aberta pelo pavimento (muda tela, ok visual).
