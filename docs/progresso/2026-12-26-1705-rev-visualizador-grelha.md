## 26/12/2026 — REV: visualizador de grelha

Da leitura linha a linha das telas. O que a janela mostrava errado:

- **Reações na envoltória** (a escolha inicial da lista): saía «Rz = 0,00» em todos os apoios. Agora sai a maior (ou a menor) reação e o maior
  (ou o menor) momento entre as combinações, cada um na sua combinação. Dois apoios quase no mesmo ponto não escrevem mais um texto sobre o outro.
- **Cargas:** só apareciam as que cobrem a barra inteira. Entram as de trecho e as concentradas (parede em parte da viga, pilar que nasce nela). Na
  envoltória, a tela pede um caso ou uma combinação.
- **Resultado velho:** o modelo mudava com a janela aberta e ela seguia com a grelha e a memória da laje de antes. Aparece «O modelo mudou:
  recalcular a grelha», como no visualizador de esforços (PRE.10e); recalcular mantém a combinação e o elemento.
- **Troca de pavimento:** o elemento do outro pavimento ficava escolhido, com o id no título. Se a grelha do novo pavimento não resolve, a lista
  volta ao que está na tela e o motivo aparece.

Testes: `tests/test_visualizador_grelha_rev.py`. As cargas mostradas equilibram as reações do caso; as reações da envoltória são conferidas
combinação a combinação.
