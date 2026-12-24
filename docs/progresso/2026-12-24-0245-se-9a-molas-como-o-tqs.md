## 2026-12-24 · SE.9a · Molas do solo comparadas com o TQS

- Dois exemplos processados no SISEs do notebook. Motor ajustado: atrito primeiro, E e coeficiente horizontal por faixa de NSPT, tensão
  básica na sapata e no tubulão (`interacao/padrao.py`, D-2796). O pórtico discretizado passa a usar esses critérios.
- Estaca sem grupo: CRV até 0,8 % e CRH igual, nó a nó (`tools/bench/placar_sises_estacas.py`; as listagens ficam fora do repositório).
- O teste da SE.2 que repartia a carga na proporção das resistências saiu: essa regra foi trocada. Os da SE.1 seguem, com os critérios do
  FundaCalc explícitos.
- A revisão achou que a ponta em carga não fechava em blocos de três ou mais estacas; corrigido, com testes de 3 e 9 estacas.
- Pendente: SE.9b, com o recalque do grupo no placar, a ponta em carga, o recalque estimado e o radier.
