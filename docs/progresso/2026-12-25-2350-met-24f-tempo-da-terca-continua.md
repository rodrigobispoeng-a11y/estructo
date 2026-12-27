## 25/12/2026 — MET.24f: terça contínua por elementos finitos em menos de um terço do tempo

Terça de três vãos de 6 m (Ze 200, 8.184 elementos), na mesma máquina de 4 núcleos: de 309 s para 88 s. O colapso sai 1,212 vezes a carga; antes, 1,204, com a carga limite procurada com menos precisão.

- Tangente da casca com grandes giros exata: leva em conta o giro do triedro do elemento (`giro_do_triedro` em `estructo/mef/corrotacional.py`). Perto do colapso, 5 a 10 iterações no lugar de até 21.
- Elemento que nunca escoou usa a rigidez elástica pronta, sem integrar as camadas (`estructo/mef/plasticidade.py`). O resultado é o mesmo das camadas, e vale também para as ligações.
- Fatoração pelo Cholesky em frentes da MT.1a (#2442). Ele só existe com a matriz definida positiva, que é o critério de estabilidade de cada passo.
- Passos da carga: a partida segue a parábola dos três últimos equilíbrios, a tentativa que diverge para cedo e o limite é cercado pela metade até 0,4 % da carga.
- Flambagem: procura logo acima de uma carga comprovadamente menor que a crítica, tirada dos modos da combinação anterior. Mesmos fatores até a 6ª casa.
- Os dois lados da barra torta são calculados ao mesmo tempo, o segundo num processo de trabalho (`estructo/aco/perfil_mef_processo.py`). Sem memória para ele, um depois do outro. O caixão segue em sequência.

A tabela da D-3190 foi refeita: oito casos a menos de 1,5 % dos valores escritos. Roteiro: `tools/bench/tempo_met24.py`. Nenhuma tela muda.
