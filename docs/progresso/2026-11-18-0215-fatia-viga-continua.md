## 18/11/2026 02h15 UTC — Fatia 2 de vigas: contínua com balanço e apoio em viga

Escolha do Eng. Rodrigo (cartão de decisão): «Contínua com balanço e apoio em viga».

## O que mudou
- Caso de ponta a ponta em `tests/test_fatia_viga_continua.py` (5 testes): V1 20×50 de 10,5 m sobre P1, V2 (cruzamento
  escolhido como apoio, D-30) e P3, balanço de 1,5 m; V2 25×80 de 6 m entre P4 e P5.
- Oráculos estáticos independentes: balanço isostático (M = −q·a²/2 e V = q·a no P3, zero na ponta), soma das reações
  = 1,4·q·L, reações da V2 = reação da V1 no apoio V2.
- `analitico/els_grelha.resolver`: ciclo de período 2 da secante (barras alternando fissurada/íntegra) detectado; a
  partir daí a fissuração fica irreversível (fator só cai). Aviso S4C-CICLO, hipótese conservadora em D-404 (aberta).
  Sem ciclo o resultado é idêntico (oráculo S.4c intacto).
- `vigas/processamento`: falha do ELS vira o aviso «flecha não calculada» em vez de derrubar o pavimento.
- Capturas e prancha em /mnt/project-files/estructo/fatia-viga-continua/.

## Pendências / sugestões levadas ao Rodrigo
- Armadura de suspensão na V2 no ponto onde a V1 apoia (NBR 6118, 18.3.6) ainda não é calculada nem desenhada.
- «Corte A» da V1 encosta no ferro N5 do balanço (sobreposição de texto).
- Formato da folha: A1 fixo para duas vigas pequenas; escolher o formato pelo conteúdo.
- Validação visual do Rodrigo.
