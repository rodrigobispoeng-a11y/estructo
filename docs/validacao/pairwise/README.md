# Matrizes pairwise (camada C5)

Plano de validação independente, camada C5 (`../PLANO-VALIDACAO-INDEPENDENTE.md`). Uma matriz por elemento
(`pilares.json`, `vigas.json`, ...), gerada no item VI.5 pelo gerador `tools/validacao/pairwise.py` (VI.1) e versionada
aqui para que a mesma lista rode no Estructo e no TQS.

Cada arquivo traz: força (2 = pairwise, 3 = 3-wise), semente, fatores com os níveis, restrições (descrição e fatores
que leem), combinações impossíveis pelas restrições e a lista de casos. A mesma entrada (fatores, restrições, força e
semente) gera sempre o mesmo arquivo, no Windows e no Linux.

Níveis pela regra do plano (`pairwise.niveis_do_criterio`): escolha = todas as opções; sim/não = os dois; número =
mínimo admitido, padrão e máximo admitido. Critério de lista, texto, cor ou fonte tem os níveis escolhidos à mão no
item do elemento.
