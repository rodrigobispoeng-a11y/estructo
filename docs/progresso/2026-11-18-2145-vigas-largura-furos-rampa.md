## 18/11/2026 — Vigas: largura variável (V40), reforço de furos (V5) e rampa (VR3)

Pedido do Eng. Rodrigo (18/11/2026): «faltaram dois casos de vigas: vigas inclinadas (rampas) e vigas com reforço de
furos», com três exemplos do escritório (em `privado/REF-PRANCHAS/`, fora do repositório) e comparação lado a lado.

**O que mudou**
- Largura variável no meio do vão (V40): seção «b/h» sobre cada trecho, estribos por trecho, barra de canto só no
  trecho mais largo (D-415), um corte por seção. Respostas das D-406 a D-411: torção somada à flexão (D-408), nota
  «prever arranques de pilares que nascem» abaixo do detalhe (D-410).
- Reforço de furos (V5, V.6c4b2): barras acima e abaixo, estribos dos banzos e de suspensão, estribos da viga
  interrompidos no furo; «Ver Det. Fk» na elevação, «Det. Fk» (1:25) e «Corte Fk» depois dos cortes; furo que dispensa
  com reforço construtivo (critério `reforcar_furo_dispensado`). Hipóteses na D-416.
- Rampa (VR3): `Viga.dfs_fim` (DFS no fim, no inspector), α pelo desnível, entrada e esforços em verdadeira grandeza,
  elevação inclinada como na VR3 (pilares e faces na vertical, barras e textos girados, cortes sem girar). Força normal
  não considerada (D-417, com aviso).
- Detalhe: o valor do trecho reto e a seção do trecho não caem sobre a chamada da fila de fora nem sobre o símbolo do
  corte.

**Testes:** `test_vigas_secao_variavel`, `test_vigas_torcao_detalhe`, `test_vigas_pilar_nascendo`,
`test_vigas_v6c4b2_furos_pecas` (novo), `test_vigas_inclinada` (novo), todos com oráculo à mão.

**Saídas:** `/mnt/project-files/estructo/fatia-viga-continua/variacoes-2/` (PDF, DXF e capturas lado a lado).

**Pendências:** D-415, D-416, D-417 abertas; validado pelo Eng. Rodrigo em 18/11 («agora sim, fechamos vigas»).
