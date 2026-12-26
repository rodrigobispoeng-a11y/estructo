## 28/11/2026 — Escalas de cores também nos diagramas de esforços

Fila TQS × Estructo (regra de não parar enquanto o #717 não mescla; a oferta de 28/11 de levar as escalas aos
diagramas, sem resposta, seguiu pela recomendação). Botão «Cores: …» no grupo Diagrama, com o mesmo menu e a mesma escolha
das flechas e da fundação (TQS padrão, arco-íris, viridis, térmica, divergente, cinza). `atores_diagramas(...,
escala_cor=)`: na TQS nada muda (cor_tqs, laje azul-ardósia); nas outras, `ve.cor_escala` e `ve.legenda_escala`.
Teste: `test_escala_de_cores_nos_diagramas`. Captura: `docs/capturas/diagramas-escalas-cores.png`.
