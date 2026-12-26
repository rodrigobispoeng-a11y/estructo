## 28/11/2026 — U.15g (M.3b) Fissuras e ancoragem da viga no memorial

- `vigas/processamento.py`: o passo 6 calcula a abertura de fissuras (`fissuracao.verificar_fissuracao`, já testada em
  `test_vigas_v4b2_fissuracao.py`) junto do ELU, com a CAA do projeto (Tabela 13.4) e os parâmetros de armação da viga;
  guarda em `VigaProcessada.fissuracao` e passa ao `ResultadoVigaEdificio` (a Central já tinha o VIG-07 para isso).
  Falha do ELS vira aviso, sem desfazer o ELU.
- `vigas/memoria_viga.py`: duas seções depois das flechas (os números dos passos de antes não mudam):
  «Abertura de fissuras (17.3.3.2 e 13.4)», uma verificação por seção de cálculo (Mfreq × Mr; σs, ρr, wk1, wk2, wk ×
  wk,lim), e «Ancoragem nos apoios extremos (9.4.2.5 e 18.3.2.4)», uma por posição e apoio (fbd, ℓb, α·ℓb·As,calc/As,ef,
  ℓb,mín, reto + gancho, reto mínimo, gancho ≤ h − 2c). No Intermediário fica a mais exigida de cada uma; as outras que
  atendem vão como detalhe. Sem fissuração no resultado, a memória registra a pendência.
- Testes: `tests/test_memorial_m3b_vigas.py` (5, oráculo à mão de Mr, estádio II, wk, fbd, ℓb e ℓb,nec);
  `test_memorial_m3_vigas.py` com as duas seções novas na lista.
- Capturas: `/mnt/project-files/estructo/memorial/m3b/`.
- Pendências: U.15j (arranque da sapata com o Ø do pilar; viga alavanca, corrida e bloco flexível).
