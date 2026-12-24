## 24/12/2026 — GD.25 e GD.26: folha das protendidas na meta e 1ª geração das fôrmas mais rápida

- **Medida da main** (nuvem, 4 núcleos, obra real processada): OBRA-3 «Gerar detalhamento» sem as perspectivas 17,2 s (meta
  20 s) e abrir folha com P95 de 0,20 a 0,28 s (meta 0,3 s), menos a das vigas protendidas, com 0,51 s. OBRA-7, 1ª vez das
  folhas de fôrmas: 57 s.
- **GD.25, folha das vigas protendidas:** ao abrir e a cada comando, a conferência dos detalhes sobre a relação do aço contava
  cinco vezes a caixa de cada objeto e texto. Os cantos agora são contados uma vez por documento, guardados enquanto o
  documento não muda, e já ficam prontos no preparo com a tela parada. Abrir: 513 → 258 ms.
- **GD.26, planta de fôrmas:** cada planta era desenhada três vezes (no estado da tela, no estado fôrmas para exportar e de volta)
  e mais uma volta inteira depois das cotas automáticas. Agora a vista já carrega no estado fôrmas, e as cotas entram antes
  do desenho. O corte esquemático é gravado uma vez, e não a cada formato tentado. A marca do modelo parte do resumo já
  feito, sem resumir de novo o texto inteiro do edifício. No processo de trabalho, o projeto recebido sai da coleta de lixo.
- **Resultado:** OBRA-7 57 → 34 s; OBRA-3 «Gerar detalhamento» 17,2 → 15,1 s. Comandos na folha: P95 de 21 a 38 ms na OBRA-3 e
  de 27 a 41 ms na OBRA-7 (57 ms nas perspectivas, por causa do primeiro comando).
- **Folhas iguais** (`tools/bench/comparar_estr.py`): OBRA-7, 1186 itens e nenhum diferente; OBRA-3, 465 itens e nenhum
  diferente.
- **Abrir folha na OBRA-7** (só medido, sem mudança aqui): vigas, pilares e escadas em 0,19 a 0,24 s; locação em 0,34 a 0,36 s, uma
  das plantas de fôrmas em 0,63 s e os cortes do edifício em 0,52 a 0,67 s, acima da meta: o desenho deles não fica pronto no
  preparo.
- **A seguir:** abrir os cortes e a planta grande da OBRA-7 na meta; a conta dos sólidos dos quantitativos, hoje feita inteira
  em cada processo (4 a 5 s cada), feita uma vez; a distribuição das folhas entre os processos, que deixa o principal
  parado no fim (~10 s na OBRA-7); medir no notebook.
- **Testes:** `test_gd25_folha_das_protendidas.py` e `test_gd26_planta_desenhada_uma_vez.py` (oráculo: o caminho de antes).
