## 30/11/2026 — K.3d5e: linha do pilar na nervurada só na parte maciça, como o TQS (D-1073)

Frente de validação (R4 da ponte, CT-D4 parte 2), sequência da K.3d5c (#867).

- Leitura do .GRE do Piso 2: as linhas do capitel que não são nervuras vão só da nervura antes do primeiro vazio à
  depois do último; nenhuma barra de laje apoia no P3 nem no P13. No Estructo a linha pelo centroide do P8
  (x = 10,0) atravessava os vazios como nervura até a viga de borda e apoiava no P3.
- `analitico/grelha.py`: a linha pedida por pilar no meio da laje dentro de capitel (`linhas_dos_pilares`, regra do
  centroide) para na célula do primeiro vazio (`regiao_da_linha`) e fica só no trecho que toca o pilar
  (`trechos_do_pilar`). Pilar em borda livre (L.10n5) segue como antes.
- Resultado (pórtico, G + Q): P3 lance 2 topo de 5,31 para 0,21 kN·m (TQS 0,97), P13 de 6,44 para 1,29 (0,87).
  Lance 1 do P3 de 4,28 para 5,54 (TQS 8,57).
- Viga de borda T ao lado da nervurada (mesa = capa): medida e não adotada; muda o dimensionamento do L.10n5 (a
  nervura da borda livre passa a pedir mais de 2 ϕ 20). Já está no #868 (D-1056), da frente de estabilidade;
  conferido por cima desta fatia: L.10n4, L.10n5 e grelha passam (K.3d5f).
- Teste: `test_linha_do_pilar_na_nervurada_fica_na_parte_macica` (oráculo à mão pelas células dos vazios da fôrma
  ATEX 61/21: linha de y = 3,78 a 6,22).

Pendências: K.3d5g (FZ dos internos do Piso 2, lance 1 do P3/P13 com o .GRE do Piso 1).
