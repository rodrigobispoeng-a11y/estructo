## 25/12/2026 — PRE.8a: laje alveolar no edifício pré-moldado

- **Comando «Laje alveolar»** (Modelo › Lajes › Pré-moldados): escolhe a seção, a capa e a direção, e os cliques na planta escolhem as lajes. Seções lidas do catálogo da instalação do usuário ou criadas por medidas.
- **Painéis:** contorno, pilares, vigas e aberturas recortam; a sobra vira painel cortado ou faixa no local. Mudar qualquer um deles redistribui na mesma ação (D-3080).
- **Onde aparece:** planta com as posições LA1, LA2…, 3D com os alvéolos, IFC, DXF, quantitativos, relatório de peças e um desenho por posição.
- **Cálculo:** peso próprio real e carga só para as vigas em que o painel apoia (D-3081, D-3082). O painel sai «NÃO VERIFICADO».
- **Avisos novos na Central:** PRE-21 a PRE-26.
- **Testes:** `tests/test_laje_alveolar_pre8.py`, com contas à mão das medidas, do volume, do peso e da inércia.
- **Revisão independente:** achou dez pontos, corrigidos com teste: abertura na junta dos painéis, furo no eixo da linha, corte ao lado de viga interna, espelhar, repetições com exceção, capa mínima e largura por linha. O K6-DESCONEXO fica:
  sai igual com a treliçada no pré-moldado, porque as vigas são articuladas e a laje não liga as paralelas.
- **Pendências:** PRE.8b, verificação pela tabela do fabricante, que precisa da tabela e da NBR 14861.
