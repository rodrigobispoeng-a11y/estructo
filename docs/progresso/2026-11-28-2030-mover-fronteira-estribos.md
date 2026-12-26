## 28/11/2026 — Editor de armaduras: «Mover fronteira» das faixas de estribos (VIEMF do TQS V26)

- Comando novo «Mover fronteira» no grupo Viga do editor de armaduras (ícone próprio `mover_fronteira.svg`), no ritual do
  TQS: um clique na faixa perto da fronteira, depois o ponto novo ou a distância digitada em cm (+ direita, − esquerda).
  A edição fica na viga (`edicoes_armadura`, modo `mover_fronteira_estribo`) e o detalhe se refaz pelo cálculo; bitola e
  espaçamento de cada faixa ficam, a quantidade se refaz por ⌈trecho/s⌉. Recusa se uma faixa ficaria com menos de 5 cm.
- Faixa curta: quando o «N C/» ou o «posições ø (comprimento)» não cabe entre as pontas, os dois sobem acima da linha
  (uma linha de texto acima dos textos das vizinhas), com chamada vertical até a faixa.
- Correção encontrada no caminho: faixa de estribos com um estribo só (⌈trecho/s⌉ = 1) quebrava o detalhe («faixa com
  comprimento precisa de 2 barras ou mais»); o ferro dessa faixa passa a ter o estribo no meio dela.
- Testes: `tests/test_faixa_estribos_viga.py` (5 novos, oráculos à mão no cabeçalho do bloco). Captura:
  `docs/capturas/mover-fronteira-estribos.png` (prévia e resultado).
- Pendências do mapa: Impor bitola, Mover ferro pela extremidade com valor, destaque seção ↔ detalhe no pilar.
