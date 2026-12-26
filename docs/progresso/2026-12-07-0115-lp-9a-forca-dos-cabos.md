## 07/12/2026 — LP.9a Força dos cabos das lajes protendidas como o TQS (D-1271); D-1236/D-1237 conferidas

- Item: LP.9 (validação EST-LAJE-PROT × TQS), primeira fatia. D-1271; D-1236 e D-1237 com a conferência no TQS.
- Conferência no TQS (notebook, só leitura, nenhum processo do TQS iniciado): a punção automática e a cortante das
  lajes do TQS não usam a protensão (σcp e τPd só à mão na calculadora LPUNC; RDIMLAJ sem 0,15·σcp). Decisão do Eng.
  Rodrigo (cartão, 07/12 04h02 UTC): manter pela norma.
- O que mudou:
  - `estructo/lajes/elevacao_rpu.py`: `forca_por_cabo` pelo critério de força por cordoalha (15 tf) com o limite
    0,80·fptk (9.6.1.2.1 c); `forca_imediata` (atrito e acomodação, saído de `perdas_da_rpu`); Pinf da elevação =
    0,85 × a maior força em t = 0; diferidas ponto a ponto no modo Perdas.
  - `estructo/puncao/protensao.py`: P∞ no ponto do cabo mais perto do pilar (`forca_infinita(cabo, rpu, s, perdas)`).
  - `estructo/puncao/do_modelo.py`, `estructo/lajes/detalhar_rpus.py`: critérios de perdas e de força passados.
  - Critério `lajes_prot_p0_cordoalha` (Central, «Lajes: protensão»); aviso «perdas imediatas maiores que a perda
    estimada» retirado do editor (a perda estimada é só a diferida).
- Rodada do lado do Estructo no notebook: grelha do SUPERIOR bloqueada pelo G11 no canto do P8 e Detalhar das vigas
  pelo ø50 da V1 (posições sem solução do TQS): correções em fatias próprias.
- Pendências: rodar de novo o EST-LAJE-PROT com a D-1271 (perdas × Perdas-000n.LST); área da cordoalha 0,99 × 1,002.
