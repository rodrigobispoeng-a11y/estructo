# Arquivos da grelha não linear do TQS (FOR<nnnn>N.*)

Lidos em 23/12/2026 no EST-OP-CARGAS-16B, Tipo 1 (TQS V26.8, FOR0005N), só para leitura; nenhum arquivo entra no repositório. N = nós,
B = barras, A = apoios (3207, 5616 e 74).

- **.GRE:** o texto da grelha elástica com as BARRAS mais longas; as duas últimas colunas são As de cima e As de baixo (cm²) da barra.
- **.RSX:** o formato da elástica (`TQS-GRELHA-RSX.md`). Só as combinações ELS (CFREQ e CQPERM) vêm preenchidas, com o deslocamento final
  (com os α) e os esforços acumulados.
- **.DET:** 2 inteiros (versão, B); por barra, um inteiro com o nº de ferros e 3 doubles por ferro (diâmetro, x a partir do eixo, y a
  partir da face de baixo, em m). A soma das áreas de cada grupo é a do .GRE.
- **.R<cc>:** um por combinação ELS (R01 = CFREQ, R02 = CQPERM), doubles, sem cabeçalho.
  - No início, a solução linear da combinação inteira, em 9·N + 27·B + 9·A + 9 doubles (181 170).
  - Depois, um bloco por incremento, de 9·N + 18·B + 9·A doubles (130 617), com o ACUMULADO: 9 por nó (rot X, rot Y, desl Z e 6 zeros);
    9 por barra (Mx, My, Fz da ponta i, depois da f, e 3 zeros); mais 9 por barra, não decifrados.
  - O último incremento é igual ao .RSX. O que vem depois dos incrementos não foi decifrado.
- Conferência: deslocamento do último incremento = .RSX, exato; esforços das barras = .RSX em 5 casas.
- **Outras combinações (EST-OP-PROTENDIDAS-5V e EST-OP-LAJES, 23/12/2026):** os .R<cc> seguem a ordem das combinações de serviço que a
  grelha não linear processa, e a ordem muda por edifício: no 5V, R01 = CQPERM, R02 = CFREQ, R03 a R07 = as LAJEPRO (ATOPRO, PRMFAL,
  CFREQ, DIFER e LENTA). Conferir pelo máximo contra o .RSX antes de usar.
- **Laje com RPU:** as linhas das BARRAS de laje no .GRE têm só 6 colunas, sem ângulos nem As; as das vigas seguem com o aço.
- **Rodar só a grelha não linear no TQS:** `tools/tqs_ponte/grelha_nl_no_tqs.py` (só em edifícios EST-; devolve o GRELHANL.DAT).
