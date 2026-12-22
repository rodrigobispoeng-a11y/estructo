## 20/12/2026 — JA.23: cópia seguinte da biblioteca de detalhes desfeita numa linha de fundo

Notebook (20/12, ja21, OBRA-7, `perfil_comando_janela.py` com PERFIL=1): Blocos de detalhes da 2ª abertura em diante
0,86–0,98 s; o construtor 0,56–0,61 s, dos quais 0,375 s no `pickle.loads` da cópia da biblioteca (22,5 MB, JA.17).
`medir_abrir_biblioteca.py` com a biblioteca real: `abrir` 2ª a 5ª 492–522 ms.

- `estructo/desenho/detalhes_tipicos.py`: o par guardado leva um pacote (esqueleto + um pickle por detalhe,
  `_empacotar`/`_desempacotar`). Depois de cada `abrir` e do `guardar_copia` (JA.22), `_preparar_proxima` desfaz a
  cópia seguinte numa linha de fundo (`prioridade.baixa_prioridade`, `ceder()` entre os detalhes); o `abrir` seguinte
  leva essa cópia se ela veio do mesmo pacote, senão desfaz na hora como antes. Uma linha por vez; arquivo mudado no
  meio do caminho descarta a cópia.

Testes novos: a 2ª abertura leva a cópia da linha de fundo (sem desfazer na tela), objetos novos e iguais à leitura
estrita, conteúdo antigo não serve, a linha cede entre os detalhes. Os do JA.17/JA.22 e os 118 dos detalhes típicos
passam. Sintética de 38 MB: 2ª abertura em diante 316–407 → 58–67 ms. Sem mudança de tela. Remedir no notebook.
