## 29/11/2026 — S.11e3c meia faixa de vento da base no pórtico

- Rodada R2 da ponte (vento e P-Δ, main com a D-188): γz a cerca de 1 % do TQS, amplificação do P-Δ na base na faixa
  do TQS; cortante na base 5 % abaixo. Números no repositório privado de baselines.
- Causa do cortante: a meia faixa de vento abaixo do 1º piso (`ForcasVento.na_base`) não entrava no pórtico. Agora
  `vento.com_vento` a põe no pé dos lances da cota mais baixa (ou nos vínculos, se não houver pé nessa cota), com a
  mesma divisão pela fachada e a mesma excentricidade; aviso VENTO-BASE quando não há onde pôr.
- Teste novo: `test_vento_portico.test_meia_faixa_de_baixo_no_pe_dos_lances_e_na_reacao` (oráculo à mão: pé = F/2;
  Σ reações = −2·F).
- 171 arquivos de teste de vento, estabilidade, P-Δ, fundações, global e relatórios passam.
- Pendência: S.11e3d (linha interna de pilares mais rígida e MZ na base).
