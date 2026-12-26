## 28/11/2026 — PS.5a a PS.5c: detalhamento da piscina

Pedido do Eng. Rodrigo (28/11/2026 15h35 Cuiabá): «Pode prosseguir com o PS5».

**O que mudou**
- PS.5a `estructo/piscinas/armacao.py`: posições N1, N2... das faces dimensionadas (forma, pernas em cm, quantidade),
  barras iguais agrupadas. Hipóteses do arranjo na D-830 (fundo em «U» aberto; verticais com perna ℓb deitada na laje e
  gancho no topo; horizontais de canto externo a canto externo com pontas ℓb na parede do canto). `CalculoPiscina`
  guarda os critérios (cobrimentos, aço).
- PS.5b `estructo/aplicacoes/piscina_desenho.py`: documento «armadura_piscina» (tipo novo) com CORTE A-A e B-B (concreto
  cortado, barras pelo eixo, cortadas em pontos, nomes «N1 ø16 C/17.5», cotas), croquis com as pernas cotadas, tabela de
  ferros, resumo e notas; `refazer` com desfazer. Exporta DXF.
- PS.5c: tipo «piscinas» no «Detalhar elementos» e no grupo Fundações do processamento global (depois das cortinas);
  o detalhe fica na pasta Contenções.
- Testes: `test_piscina_ps5_armacao.py` (ℓb, pernas e quantidades à mão), `test_piscina_ps5_desenho.py` (tabela =
  armação, pontos cortados à mão, DXF, refazer, Detalhar elementos). `test_global_detalhamento` com a ordem nova.
- Captura `docs/capturas/ps-5-detalhe-piscina.png`.

**Pendências**
- Ok visual do Eng. Rodrigo nos cortes e croquis (e na D-830). PS.5d planta de armação do fundo.
- O PR do PS.5 abre depois que o #729 mesclar (mesmo ramo).
