## 23/12/2026 — P.12e6: molas dos blocos sobre estacas no pórtico

Decisão do Eng. Rodrigo de 13/12/2026: depois da calculadora, as molas dos blocos vão ao pórtico (interação solo-estrutura).

O que mudou:
- Critério novo `portico_molas_dos_blocos`: 0 não (padrão, nada muda), 1 estacas no meio elástico (Mindlin), 2 estacas com a ponta
  presa (E·A/L). Ligado, a base de cada bloco no pórtico fica em molas UX, UY, UZ, RX e RY tiradas da sondagem mais próxima, com um
  aviso por bloco dizendo o furo, a distância e os valores.
- `fundacoes.molas`: o motor da calculadora aceita qualquer número e posição de estacas iguais (`grupo_de_estacas`,
  `rigidez_do_bloco`); a calculadora usa o mesmo caminho. `recalque.flexibilidade_do_grupo` calcula cada distância uma vez.
- `analitico.molas_blocos`: leva a rigidez das cabeças ao nó do apoio (altura do bloco, excentricidade do pilar, giro do bloco).
- Molas informadas no pilar ou no bloco e a base articulada prevalecem. Sem sondagem, com estacas diferentes ou inclinadas, ou com a
  ponta abaixo do furo, fica a base dos critérios, com aviso.

Testes: `test_portico_molas_dos_blocos_p12e6.py`, com oráculo à mão e o recalque conferido no solver. Dúvida: D-2740 (hipóteses).
Pendência: sem comparação com o TQS (a calculadora de molas dele fecha ao calcular).
