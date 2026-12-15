## 15/12/2026 — PL.2b listagem CARPIL e PL.4 exportar relatórios de pilares em PDF e TXT

- PL.2b: `listagem_carpil` em `estructo/relatorios_pilares_tqs.py`, na seção Listagens da pasta Pilares do pavimento,
  com «Gravar CARPIL.LST» (Latin-1, CR LF). Caso 1 = PP + Permanente + Variável característicos do pórtico guardado
  no processamento (o enrijecido quando há, como a comparação T.12c). Por lance: piso (ordem da cota do topo), barra,
  Mom Y/Mom Z/Normal/DeslXY no topo (Ini) e na base (Fim), em tf, tfm e cm; ΣN por piso (piso 0 = apoios) e reações
  nos apoios no sistema global (ação do pilar no apoio, For Z positiva para baixo).
- Hipótese (sinais conferidos na listagem de referência pelos pilares de canto, não por um caso pareado): eixo y local
  no ângulo 180° + rotação do pilar (as referências dão 180ø, 225ø e 270ø), x do topo para a base, z = x × y; Mom Y =
  −Mx e Mom Z = My no pilar sem rotação. Pilar em L/U: projeção nos eixos do pilar, não nos principais (a CARPIL do TQS
  dá os principais; a comparação de pilares já projeta, `comparar_pilares._eixos_principais`).
- PL.4 (pedido de 15/12 15h54 UTC): botão direito na pasta Pilares da árvore exporta o relatório e as listagens, um
  arquivo cada, em PDF ou TXT; botão direito em cada relatório da lista de itens exporta só ele. O PDF do relatório leva
  a lista, a página de cada pilar e a análise local de cada lance do pavimento. TXT do relatório: tabelas em colunas
  (cabeçalho com o grupo centrado), UTF-8 com BOM; TXT das listagens = o .LST.
- Testes: `tests/test_pl1_relatorio_pilares_tqs.py` (linhas iguais às da referência, eixos locais, oráculos à mão do
  caso da fatia, tabela HTML em texto à mão, exportação pelo menu). Capturas: `tools/bench/capturar_pl2b.py`.
- Pendências: PL.3 LISPIL.
