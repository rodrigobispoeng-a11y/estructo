## 24/12/2026 — PRE.6b: aviso quando a laje segue apoiada no pilar da peça pré-moldada

**O que mudou**
- A Central de avisos passa a avisar, em cada pilar, quando a laje segue apoiada nele e o momento da reação no consolo sai menor, contra a segurança (`K3-LAJE-NO-PILAR-DA-PECA`, D-2837). São dois casos: a laje que
  passa mais de 5 cm da face oposta à viga pré-moldada, sem viga que a receba, e o critério `pre_moldados_consolo_laje_no_pilar` desligado.
- O aviso diz o que fazer: lançar uma viga encostada na face, levar a laje só até ela ou conferir o pilar com a reação da viga vezes a distância ao consolo. Sai um por pilar, com os pavimentos.
- O processamento global passa a levar à Central os avisos da grelha contra a segurança, em lista fechada (`central.DO_GLOBAL`), hoje só com este código.
- Nenhum resultado de cálculo muda.

**Oráculo** (`tests/test_apoio_rigido_pre6b.py`): à mão, pilar de 0,40. A laje a 0,24 m do centro passa 4 cm da face e não avisa; a 0,26 m passa 6 cm e avisa nos quatro pilares. Outro teste roda o
processamento pela janela e confere a Central.

**Revisão independente:** a 1ª rodada achou que o aviso ficava na grelha e não chegava à Central, porque nenhum processamento registrava a origem «análise». Corrigido, com teste pela janela. A 2ª aprovou; dos achados menores, o Processar
cancelado já não apaga o aviso, com teste.

**Pendências**
- Conferir no EST-PRE-01 o limite de 5 cm; com a resposta, tirar ou manter o aviso.
- Os outros avisos e erros da grelha e do pórtico (ANA-) continuam fora da Central: decidir quais entram.
- Trocar de edifício e voltar esvazia as listas de cálculo da Central até reprocessar. Já era assim e vale para todas as frentes.
