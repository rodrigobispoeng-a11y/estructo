## 24/12/2026 — GD.29: a 1ª folha da sessão no Windows sem a procura da fonte que falta

- **Medida do GD.28 no notebook** (OBRA-7, janela real, 3 rodadas de cada lado, alternadas, sem CI nem TQS), até a folha pintada:
  fôrmas 298 → 259 ms em média (a mais lenta 392 → 347 ms); a locação ficou em ~550 ms, sem ganho.
- **Causa da locação:** era o custo da 1ª folha da sessão, não da planta (reaberta: 259 ms). Os textos do carimbo e da marca d'água
  pedem a DejaVu Sans, que não vem no Windows; o Qt varre os apelidos de todas as fontes instaladas (~0,3 s) e põe a Tahoma.
- **Correção** (`tema.qt.familia_da_folha`): sem a DejaVu Sans no Windows, a folha pede direto a Tahoma. A letra é a mesma.
- **Resultado no notebook:** locação 525 e 787 ms (e uma rodada em 2.364 ms, sem causa apurada) → 288 e 298 ms. Só duas rodadas do lado novo
  (o notebook foi cedido a outra medida). Fôrmas sem mudança, como esperado (258 → 254 ms). As 14 telas iguais pelo hash.
  A versão medida tinha também a barra das abas com altura fixa, retirada depois; o código final não foi medido de novo no notebook.
- **Fica acima da meta de 0,3 s:** duas fôrmas (308 e 319 ms). No Windows a folha ainda é pintada duas vezes ao abrir: o sistema devolve as
  mudanças de tamanho das janelas nativas depois da 1ª pintura. É o GD.30. Fixar a altura da barra das abas foi testado e não resolve.
- **Roteiros:** `abrir_folhas.py` roda no Windows; `eventos_folha.py` (novo) diz quem pede cada pintura e o custo das fontes.
- **Testes:** `test_gd29_abrir_folha_no_windows.py`.
