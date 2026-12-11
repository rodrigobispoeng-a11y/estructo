## 10/12/2026 — V.13g (VT.2): seção T na abertura de fissuras das vigas; fissuração com os esforços pelo pórtico

- `vigas/fissuracao.py`: o positivo (mesa comprimida) usa a T da grelha no Mr (α = 1,2, Ic e yt da T, 17.3.1) e no
  estádio II; a mesa é a menor do vão e, sobre o apoio, a menor dos vizinhos (`mesa_fissuracao`, `secao_fissuracao`).
  O negativo fica retangular (mesa tracionada desprezada, HIPÓTESE CONSERVADORA da D-1680).
- `vigas/processamento.py`: `esforco_de_servico` junta os ELS-FREQ da grelha ao esforço do pórtico (D-1681). Antes, com o
  padrão D-379, nenhuma viga do edifício tinha a abertura de fissuras verificada.
- Memória de cálculo: α de cada seção e a regra da T no texto do Mr.
- A flecha já usava a T (grelha não linear, `els_grelha._secao_fx`, Branson por barra); não mudou.
- OBRA-2 (privado, armação do Estructo): 710 seções; nos 154 positivos com mesa, 22 fissuradas com a T contra 24 com a
  retangular, wk T/retangular 0,88–0,94 (mediana 0,91), Mr T/retangular 0,83–1,16; nenhuma acima de wk,lim nos dois;
  negativos iguais. O TQS não lista wk nem Mr por vão (RELGER/VIGAS.REP): sem número do TQS para comparar.
- Testes: `tests/test_vigas_vt2_fissuracao_t.py` (oráculo à mão da T) e um teste novo em
  `tests/test_vigas_esforcos_portico.py`.
- Pendências: viga com armadura importada do TQS segue sem fissuração (barras com mrd_barra = 0); cartão da D-1680.
