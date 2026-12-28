## 27/12/2026 — VI.11j10: borda livre da laje imposta no TQS

- **Lado «LIV» da laje (D-4284):** a importação do LDF passa a guardar os lados livres (`Laje.bordas_livres`), e a barra da laje que acaba num deles não liga mais à viga que só encosta ali. No TQS ela acaba solta na face da viga.
- **De onde veio:** o lado livre da L201 da OBRA-15 é da remontagem pela nossa ponte, não do projeto original, em que o patamar apoia na V210. A regra vale para qualquer obra lida com «LIV».
- **Limites:** o painel da laje ainda não mostra os lados livres, e a ida ao TQS não os escreve.

**Placar da OBRA-15 (`--sem-folga-tres-casas`):** reações 613 → 629 de 670 (94 %), esforços 2.442 → 2.517 de 2.716 (93 %), aço 838 de 864 → 844 de 863 (98 %). Entram 107 linhas na meta e saem 16, a maioria momentos pequenos de pilar no eixo fraco;
duas são da V212 (Vk do 2º vão 123,40 × 117,46 e Mk+ do 3º vão 43,6 × 36,4). Normal no pé: P13 107,8 → 158,4 (TQS 154,5), P14 218,7 → 141,5 (140,1), P5 456,7 → 412,3 (407,9), P6 384,9 → 447,4 (444,2).
As grelhas das outras dez obras remontadas ficam iguais.

**Revisão independente:** reprovou a 1ª versão: o Estender e o pincel deixavam o lado livre obsoleto ou o apagavam (o lado articulado também). Corrigido com teste, junto do apoio no desnível e da assinatura das plantas sem o campo.

**Reprocessar:** reimportar as obras com lado «LIV» na laje encostado na face de uma viga (das 11, só a OBRA-15).

**Fila:** VI.11j11 (V104, V203 e nó no P3 e no P6 da OBRA-6) e VI.11j12 (mola G11 sem regra).
