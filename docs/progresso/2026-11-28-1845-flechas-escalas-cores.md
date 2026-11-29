## 28/11/2026 — Flechas da grelha: escalas de cores

Pedido do Eng. Rodrigo (thread «TQS vs ESTRUCTO», 13h37): «Adicione outros estilos de visualização das curvas (escalas
de cores)».

O que mudou:
- `estructo/analitico/visualizador_esforcos.py`: `ESCALAS` (TQS padrão, arco-íris, viridis, térmica, divergente com o
  branco no zero, cinza), `cor_escala`, `legenda_escala` (14 faixas com os rótulos da do TQS) e a cor das isolinhas por
  escala (claras nas escalas que começam no escuro).
- Visualizador, grupo «Flechas»: botão «Cores: …» com o menu das escalas (ícone `escala_cores`); lajes, vigas, legenda e
  isolinhas acompanham.
- Captura `docs/capturas/flechas-grelha-escalas.png` (as seis lado a lado).

Testes: `tests/test_flechas_grelha.py` (oráculo das paradas: verde puro no meio do arco-íris, cinza a 1/4 = 81,25,
viridis no topo, branco no zero da divergente assimétrica, legenda), `test_visualizador_esforcos`,
`test_aparencia_controles`.

Pendências: as escalas valem nas flechas; levar o mesmo menu aos diagramas de esforços se o Eng. Rodrigo quiser.
