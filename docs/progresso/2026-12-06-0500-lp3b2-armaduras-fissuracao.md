## 06/12/2026 — LP.3b2: modos Armaduras e Fissuração da elevação da RPU

- `lajes/elevacao_rpu.py`:
  - `armadura_elu`: passiva por metro no ELU com a ativa não aderente (Δσp de 17.2.2) e o bloco nos retângulos da seção;
  - `as_minima`: Tabela 19.1;
  - `armaduras_da_rpu`, `estadio_ii` (estádio II nos retângulos) e `fissuracao_da_rpu` (wk de 17.3.3.2).
- Janela: os botões Armaduras e Fissuração, como o EAGLPRO:
  - fibras sup./inf. em cm²/m e mm, com a mínima ou o limite tracejado;
  - vermelho onde o cálculo governa ou o limite é passado;
  - painel com «c Pass.», γ do hiperestático, Ap, Δσp e σpd;
  - os avisos de ductilidade e de wk.
- Critérios novos «lajes_prot_c_passiva_sup/_inf», «_bitola_passiva», «_fyk_passiva».
- Hipóteses em D-1156. Testes com oráculo à mão em `test_lajes_protendidas_elevacao.py` (10) e da tela em
  `test_lajes_protendidas_editor.py` (2).
- Capturas: lajes-protendidas/capturas-estructo/lp3b2-*.png. Aguarda ok visual.
- Pendências: LP.3c (edição do perfil e itens do Detalhamento); hiperestático no ELU na LP.4; conferir D-1156 no TQS.
