## 24/12/2026 — VI.11e6b e VI.11e6d: pilar circular perto do bordo e contorno C sem momento

**O que mudou**
- O pilar circular perto do bordo da laje lisa e do radier passa a ser verificado e detalhado, com o contorno aberto da D-2736 e os alinhamentos radiais só do lado da laje (D-2738).
- O contorno C fica só com a força, como o TQS (D-2737). Critério `puncao_momento_no_contorno_c`, «Não» por padrão. A armadura não muda.

**Oráculo:** as tensões do P3 e do P11 (circulares) e as do contorno C dos 36 pilares no desenho da punção do TQS. O detalhe do circular é conferido pela geometria: nenhuma
perna fora da laje ou no cobrimento, e em toda linha as barras do cálculo.

**Pendências:** VI.11e6c (momentos da grelha × TQS). O arranjo das barras do circular no bordo não foi comparado com o do TQS.
