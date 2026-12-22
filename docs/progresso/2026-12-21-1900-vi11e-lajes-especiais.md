## 21/12/2026 — VI.11e1 e VI.11e2: modelo-padrão de lajes especiais × TQS e capitel da laje maciça

Frente aberta pelo Eng. Rodrigo em 21/12/2026 («lajes contra o TQS: nervurada, treliçada e maciça com capitel e furos»).

**O que mudou**
- `tools/obra_padrao_lajes_tqs.py`: modelo EST-OP-LAJES (malha 3 × 2 de 5 m; Piso 1 nervuradas Atex 610 com furo;
  Piso 2 treliçadas em x e em y com furo; Tipo ×2 maciça lisa de 16 cm com capitéis 1,60 × 1,60 de 26 cm e dois furos;
  Cobertura maciça com furo). Ida pela ponte sem aviso; montado e processado no TQS V25 do notebook sem erro.
- D-2460: `Laje.capiteis_macica` e `Laje.espessura_capitel`; ida (`CreateDropPanel` com `dropPanelThickness`) e volta
  (`CAPITEL HC h` do LDF). No TQS, HC é a altura total; o peso a mais vai como ARE no caso 2.
- Grelha (critérios novos `grelha_capitel_macica_divisor_flexao` = 2 e `grelha_capitel_macica_divisoes` = 1, lidos do
  LAJEPLAN.DAT): dentro do capitel uma linha a mais entre cada duas da malha, barras com h do capitel, b = malha/2 e
  I/2 (FOR0005M.GRE: seção 7, 0,175 × 0,26, I = 1,282·10⁻⁴); peso da altura a mais (γ·Δh na área do capitel fora do
  pilar) nas barras do capitel, com a parcela própria no somatório.

**Placar (notebook, `validar_obra.py`, cópias em `obra-padrao/lajes/` da pasta do projeto)**
- 1º (sem o capitel na grelha): 1594 dentro, 126 fora; equilíbrio 6/8, reações 100 %, esforços 92 %, aço 100 %.
- 2º (com o capitel): 1639 dentro, 81 fora; equilíbrio 8/8, reações 172/172, esforços 799/846 (94 %; apertada 88 %),
  aço 327/328, γz 4/4.

**Testes:** `tests/test_capitel_macica_ponte_d2460.py` (ida e plano da montagem; volta do LDF sintético; malha,
seções e peso do capitel com o oráculo do .GRE e conta à mão).

**Pendências (VI.11e3):** momentos do eixo menor dos pilares internos P6/P7 na laje lisa (valores < 1 kN·m no TQS,
cancelamento a medir) e o maior do lance 4; aço das lajes pelas faixas FAP/FAN do TQS (o lote não gravou faixas);
nervurada unidirecional (a ponte cria a fôrma com a largura DNY da laje, zerada numa direção).
