## 28/11/2026 — T.4a: fôrma do Estructo × FOR<nnnn>.DXF do TQS

- `tqs/formas_dxf.py`: `ler_formas` lê do DXF de fôrmas do TQS (cm → m) os contornos dos pilares por camada
  (PILARES, PILMOR, PILNASC; polilinha ou círculo) e os textos NOMEPIL, DIMPIL, NOMEVIGA e DIMVIGA (o «%%c» do TEXT
  vira «Ø»). `comparar` confronta com `planta.figuras_da_planta` (as figuras da tela e do DXF do Estructo):
  - contorno e situação de cada pilar; sem par exato, o contorno livre mais próximo com o desvio;
  - nome e seção dos pilares e das vigas; a etiqueta de viga perto de um cruzamento pode ser da viga do lado (30 cm);
  - o desnível do topo da viga («-20», «30» sob a seção).
  `nomes_na_forma` dá pelo LDF o título com que a fôrma nomeia a viga (cortinas `PAR1`...) e as fictícias. A tolerância
  de posição é de 1 mm, PROVISÓRIA (D-798).
- Achado na comparação: o `DFS` depois da seção de cada trecho no DIMENSOES do LDF era ignorado. São 38 vigas no
  edifício de conferência, até 127 cm. `tqs/ldf.py` lê o DFS (`VigaLDF.dfs_secoes`) e `importar_ldf` passa para
  `Viga.dfs`. Quando os trechos diferem, fica o do maior comprimento e sai um aviso (D-798, hipótese a conferir). O DFS
  do nó continua valendo sobre o do trecho.
- 02-TERREO do edifício de conferência (fora do repositório): de 30 diferenças na primeira rodada sobrou uma, a V209
  (DFS 20 só no 1º trecho, caso da D-798). As outras eram Ø, desnível, título, fictícia e etiqueta da viga vizinha.
- Escadas pelo desenho do TQS (T.5N3f) saíram da fila por pedido do Eng. Rodrigo.
- Testes: `tests/test_tqs_formas_dxf_t4a.py` (5; oráculo: a fôrma do TQS escrita à mão com o caso da grelha) e
  `tests/test_tqs_dfs_por_trecho.py` (3; oráculo: as linhas do LDF da V201 e da V209).
- Processamento global do edifício de conferência com os desníveis novos: ok, 763 s, sem erro.
- Revisão: APROVADO. Lista para o lote:
  - a comparação das vigas vai só do TQS para o Estructo (desnível sem etiqueta e seções trocadas entre trechos
    passam);
  - a folga de 30 cm da etiqueta vizinha não tem teste e pode esconder uma diferença perto de cruzamento;
  - o pilar sem DIMPIL não gera aviso;
  - o círculo deslocado gera duas diferenças;
  - o pareamento dos contornos é guloso.
- Pendentes: cotas e lajes na comparação, comando na tela com o relatório (T.4), desnível por trecho no modelo.
