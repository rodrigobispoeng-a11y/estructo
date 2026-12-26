## 26/12/2026 — PRE.10b3

**Menos tempo e memória no processamento por etapas de montagem.** Não muda cálculo, tela nem prancha.

- As etapas eram calculadas uma depois da outra dentro do processo do pórtico. Agora vão para os processos das grelhas, depois delas, e o do
  pórtico as recebe por arquivo, como as grelhas (RR.25). A etapa só lê do pórtico da estrutura acabada a geometria dos lances, e por isso não
  espera por ele.
- A etapa que não monta dá o mesmo aviso de antes. A que não chega (processo morto, falta de memória, disco cheio) o processo do pórtico calcula
  ele mesmo: uma falha passageira não a tira da envoltória nem fica guardada na memória do global. Falta de memória no próprio cálculo da etapa
  passa a ser erro do pórtico, e não aviso. O processo que morre calculando uma etapa pode levar junto as vigas das plantas daquela rodada, que
  dividem os mesmos processos: sai o erro delas, como já acontecia com as grelhas, e a rodada seguinte as calcula.
- O Cancelar não espera as etapas em curso. O processo do pórtico à espera de outro (etapas ou grelhas) desiste também quando o programa morreu
  antes de a espera começar, e no Windows, onde `os.getppid` não acusa a morte.
- Seguem o caminho de antes, uma etapa por vez no processo do pórtico: o global com um processo só ou sem as vigas, o pórtico grande (vários ao
  mesmo tempo não cabem na memória) e o edifício com RPUs (as etapas atrasariam o hiperestático, que está no caminho crítico).
- Memória: os diagramas das vigas das etapas ficam compactados, os pontos da envoltória mínima dos pilares dividem um texto só (vale para
  qualquer obra), e a 2ª ordem guardada não fica com o pórtico da última etapa.
- Medida na nuvem (`tools/bench/etapas_pre_moldado.py 3 2 4 2 3`, 4 núcleos, três rodadas de cada): duas etapas levam o global de 28 s a 50 s
  (46 a 53), e antes a 57 s (55 a 58); pico médio de 1,33 GB, e antes 1,43 GB. Resultados dos pilares guardados: de 156 para 108 MB.
- Testes: `tests/test_etapas_em_processos_pre10b3.py`.

Pendências: o acréscimo que sobra acompanha o número de combinações (as de cada etapa somam às da estrutura acabada), sobretudo nos pilares, sem um
trecho que domine. O pórtico grande ganha só a memória. Não foi medido no notebook nem numa obra grande.

Defeito anterior ao item, a tratar à parte: às vezes o Cancelar do global volta na hora, mas o programa não consegue mais encerrar (a linha de
controle do `ProcessPoolExecutor` fica presa lendo o resultado de um processo terminado no meio da escrita, em `encerrar_processos`). Visto no
Linux, também no código de antes; `tools/bench/cancelar_global.py` reproduz em algumas repetições. Falta ver no Windows.

**Junção com a main (26/12, à tarde).** Os testes da capa de vãos curtos (PRE.11f, D-3708) fazem uma conta à mão que supõe os momentos do pórtico com a
rigidez anterior à D-3610. Com a da D-3610 (pilar 0,40, viga 0,50), o negativo do P3 cresce e o do P1 e o do P4 caem. Os esperados não mudaram: o
teste passou a declarar a rigidez que a conta supõe, e ganhou os mesmos casos com a rigidez atual. No de vãos 3, 3, 7 e 5 m com 50 kN/m, as barras
do P3 deixam de caber em 3 camadas na capa, e o programa recusa a viga com o aviso.
O mesmo com o teste dos ganchos na capa (PRE.13p, D-3882), que entrou depois: a conta fica com a rigidez dela, e um teste novo mostra o que sobra com a atual.
