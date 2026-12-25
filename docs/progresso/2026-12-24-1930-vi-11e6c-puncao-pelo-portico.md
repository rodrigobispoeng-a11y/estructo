## 24/12/2026 — VI.11e6c: força e momentos da punção pelo pórtico espacial, como o TQS

**O que mudou**
- No Modelo VI, a punção da laje lisa lê a força e os momentos no nó do piso do pórtico, e não mais na grelha do pavimento (D-2739). Critério `puncao_esforcos_do_portico`.
- A laje lisa no pórtico ficou como a do TQS: malha no bordo livre (critério `grelha_bordo_livre_tqs`), ligação com a mola nas duas pontas, pilar circular e um erro nosso
  corrigido (a face no canto exato do pilar ficava solta).
- Revisão da VI.11e6b: o pilar circular com parte fora da laje é recusado com aviso, sem derrubar o pavimento; as pernas param na primeira que não cabe; a memória diz quando o
  contorno C está sem o momento.

**Oráculo:** Fz, Mx e My de 36 pilares no desenho da punção do TQS V26 (EST-OP-LAJES-PUN). Tensão em C′: de 0,64–1,32 para 1,02–1,13 da do TQS.

**Pendências:** o P3 circular fica a até 0,65 tf·m no momento menor; vento, pavimento repetido e transição na punção do TQS não foram medidos.
