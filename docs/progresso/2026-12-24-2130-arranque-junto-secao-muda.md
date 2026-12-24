## 24/12/2026 — Arranque junto com o 1º lance quando a seção muda acima (auditoria)

**Erro:** com o arranque junto ao 1º lance (padrão até 2,00 m de pé-direito, D-421), `armar_pilar` punha todas as
barras do lance numa posição só, no comprimento do traspasse, e pulava o resto das regras do lance. Com o pilar girado no
2º lance, as barras subiam fora da seção de cima e os chumbadores não saíam, nem na lista de ferros, sem pendência. Na redução,
no engarrafamento e no lance de cima com menos barras, as que morrem ou dobram também saíam como se seguissem.

**Correção:** `grupos_do_lance` (em `pilares/armacao.py`) dá as barras do lance por destino e serve ao arranque junto e às
longitudinais; os chumbadores do topo do 1º lance saem nos dois casos. O detalhe mostra a que morre (●) e a que dobra
(◇) também no arranque junto, sem repetir as cotas do pé.

**Testes:** `tests/test_pilar_arranque_junto_secao_muda.py` (comprimentos à mão; junto = separado acima do nível).
Captura: `docs/capturas/pilar-arranque-junto-secao-muda.png` (`tools/bench/captura_arranque_junto.py`).

**Reprocessar:** gerar de novo o detalhamento dos pilares com 1º lance de até 2,00 m cuja seção gira, diminui ou tem
menos barras no 2º lance. Esforços e aço calculado não mudam.

**VALIDADO** por Eng. Rodrigo em 24/12/2026 (ok visual).

**Pendências:** no lance de 1,80 m a chamada da barra dobrada encosta no círculo do DET. A
(já era assim no arranque separado). A colocação 3D ainda desenha as que morrem como as que seguem.
