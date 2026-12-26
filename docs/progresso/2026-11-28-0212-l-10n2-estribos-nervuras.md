## 28/11/2026 — L.10n2: estribos nas nervuras da nervurada onde V > VRd1 (fatia 7 de lajes)

Thread «Detalhar estribos e capitel das lajes nervuradas». Hipóteses e a resposta do Eng. Rodrigo na D-501.

- `lajes/nervurada.py`: `perfil_cortante` (envoltória de ELU ao longo de cada nervura), `regioes_com_estribo`,
  `dimensionar_estribos` (19.4.2 → 17.4.2.2 pelo motor de vigas, fywd da 19.4.2), `ramos_do_estribo` (automático como
  o TQS), `EstriboNervura` e `FaixaEstribos`; a nervura com V > VRd1 fica OK com os estribos (antes: aviso «ficam para
  a próxima fatia»).
- Critérios `lajes_nervurada_estribo_ramos`, `lajes_nervurada_estribo_bitolas`, `lajes_nervurada_estribo_s_min`.
- Memória: cada nervura com estribo mostra região, VSd, VRd2, Vc, fywd, Asw/s calculada e mínima, adotado e C.
- Planta positiva: faixa de estribos por grupo de nervuras com a chamada «nx q N ø C/s C=» posta sem sobreposição;
  croqui das posições no detalhe «ESTRIBOS DAS NERVURAS» (1:25).
- Testes: `tests/test_laje_nervurada_estribos.py` (oráculo manual do estribo, região, ramos, bitola, processamento,
  memória, planta sem sobreposição, critérios).

Pendências: ok visual do Eng. Rodrigo nas capturas; capitel/região maciça é a próxima fatia (L.10n3).
