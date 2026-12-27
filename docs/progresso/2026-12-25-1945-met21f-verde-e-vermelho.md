## 25/12/2026 — MET.21f: perfis de aço em verde (passam) e vermelho (não passam)

- Pedido do Eng. Rodrigo: o mapa «Aproveitamento» pinta o perfil de aço só de verde ou vermelho. No edifício só de aço a legenda tem «Passa», «Não passa» e
  «Sem dimensionamento»; com concreto e aço juntos, as faixas de porcentagem continuam para o concreto e entra a linha «Perfil de aço que passa».
- As barras do aproveitamento dos perfis (Relatórios e Propriedades) e as porcentagens da janela «Otimizar perfis» seguem a mesma regra.
- O perfil que o programa não verifica continua roxo, para não passar por aprovado.
- Teste: `tests/test_perfis_verde_vermelho_met21f.py`. Capturas `docs/capturas/MET.21f-*.png`, pelo `tools/bench/capturar_met21b.py`.
