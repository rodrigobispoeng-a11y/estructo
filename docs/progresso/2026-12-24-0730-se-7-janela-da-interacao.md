## 24/12/2026 — SE.7: janela da interação solo-estrutura

- Botão «Interação solo-estrutura» em Análise › Modelos: critérios das molas, «Processar o conjunto» e «Agregar ao pórtico». O conjunto é
  calculado e conferido sem mexer no pórtico do edifício, que só muda quando o engenheiro agrega a fundação, como no programa de referência.
- Resultados por bloco e por estaca: carga característica, admissível do solo e do concreto, recalque contra 20 mm, molas CRV e CRH a cada
  metro, maiores esforços com a combinação e diagramas em elevação com o perfil do solo, na envoltória ou numa combinação.
- Cálculo sem Qt em `interacao/modelo_conjunto.py`; o peso do bloco entra nos esforços (nota na D-2797).
- Bloco sem sondagem ou fora do alcance aparece na lista com o motivo; as sapatas seguem com a base dos critérios.
- Capturas: `tools/bench/capturar_se7.py`, `docs/capturas/SE.7.png`. Exemplo com 3 blocos e 12 pilares: 18 s, quase tudo do pórtico.
- O resultado fica marcado como vencido quando o modelo ou os critérios mudam com a janela aberta; os avisos do pórtico aparecem nela.
- Pendente: SE.7b (sondagem por bloco, camada × linha da tabela, editor) e SE.8 (relatórios e armadura do fuste).
