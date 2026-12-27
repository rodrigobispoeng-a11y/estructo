## 26/12/2026 — AUD: armadura da peça que muda de forma no envio ao Tekla

**O que mudou:** quando um pilar ou uma fundação passa de seção retangular para contorno qualquer (ou o contrário), a ponte faz a peça de novo no Tekla e deixa a antiga, com aviso para apagá-la.
As barras iam para a antiga, e a nova ficava sem armadura. Agora vão para a peça deste envio.

**Gancho do chumbador:** a rodada mostrou que o chumbador em J girado na planta ia ao Tekla sem sólido, invisível e sem aviso: os dois arcos tomavam o trecho inteiro, e o arredondamento
do contorno não os deixava caber. O raio vai agora 0,05 mm menor.

**Conferência:** Tekla 2025, EST-TEKLA-01, sem salvar, com `tools/bench/tekla_muda_forma.py`: 32 de 32 certas. Com a ponte de antes, nenhuma das 18 barras ia para a peça nova; agora vão as 18, no lugar.
Conferidos na mesma rodada, no sólido, o recorte das mesas em I e em U (0° e 180°), a troca de 3/4" por M20 e os quatro ganchos (152 mm entre as pernas, fundo na cota).

**O que reenviar:** o edifício já enviado com armaduras em que o aviso «mudou de forma» apareceu, e as placas de base com chumbador de gancho.
