## 26/12/2026 — MET.25m: ponta da mesa da mísula em bisel

- O joelho e a cumeeira ganham a opção «Ponta da mesa em bisel», na mísula: a mesa acaba rente ao pilar ou à chapa de ligação e encosta inteira. Desligada, nada muda (D-4001).
- Solda da mesa: sem a fresta, o filete vale dos dois lados. No esquadro, com a chapa grossa ou muito inclinada, só o do lado da quina contava.
- Prancha: a chapa mostra a linha em que o bisel acaba, a medida e o ângulo, e diz quando ele está na face oposta. A chapa com bisel tem marca própria.
- O 3D, o IFC e o arquivo NC levam o bisel; o painel de propriedades mostra o ângulo.

Revisão independente: reprovada na 1ª rodada. Corrigidos, com teste: os conjuntos já numerados sem bisel apareciam como «Mudou depois de numerada»; «Aplicar propriedades» levava
ou apagava o bisel; e o bisel de menos de 6° não ia ao arquivo NC. A macro também avisa quando a ponta fica no esquadro por passar de 45°.

Testes: `tests/test_ponta_em_bisel_met25m.py`, com as contas à mão. Capturas: `tools/bench/capturar_met25m.py`.

Pendências: o bisel só nasce pela macro; na chapa lançada à mão ainda não há onde pedi-lo.
