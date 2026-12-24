## 23/12/2026 — VI.12 NLFG.1: pórtico com não linearidade física e geométrica

- `analitico/nlfg.py`: subdivisão das barras, EI pela relação N-M-1/r com a armadura detalhada, K + KG(N/γf3) até o equilíbrio na posição
  deslocada e verificação da seção ao longo de cada barra.
- `analitico/nlfg_edificio.py`: critérios `nlfg_*`, combinações de ELU do pórtico principal e do VTN, e a seção armada de cada barra a partir
  dos resultados do Processamento global.
- Oráculos: viga-coluna exata de Timoshenko, EI de viga à mão, método geral oblíquo dos pilares (outra formulação; 0,03 % de diferença com
  42 % de 2ª ordem) e rigidezes lidas do TQS V25.
- Comparação com o TQS na EST-TEMP-SONDA: D-2744.
- **Tempo:** 2 s por combinação na sonda (150 barras), quase tudo na verificação da seção.
- **Revisão independente:** reprovou a primeira versão (pilar com Iyz derrubava a análise, pedaço do lance de cima com a armadura do de baixo,
  pico dentro da barra da viga fora da verificação); a segunda achou a emenda por traspasse zerada na verificação. Corrigidos, com teste.
- **Achado à parte:** negativo grosso escalonado sem ancoragem no apoio extremo (D-2745), no detalhamento das vigas.
- **Pendência:** comando e relatório (NLFG.2). Em obra grande, a verificação precisa de processos em paralelo.
