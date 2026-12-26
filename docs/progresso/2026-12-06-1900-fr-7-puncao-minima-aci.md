## 06/12/2026 — FR.7: armadura mínima de punção e conferência pelo ACI 318-19 (D-1242)

- `puncao/calcpunc/parametros.py`: `Criterios.obrigatoria_modo` («contorno», o padrão do CalcPunc D60, ou «tau_rd3»,
  procedimento França 9552); `calculo.dimensionar_armadura` conta a força por barra com 1,5·(d/sr) nesse modo.
- `puncao/conferencia_aci.py` (novo): b0 a d/2 (22.6.4.1), vc da Tabela 22.6.5.2 com λs e φ = 0,75, limite da seção
  armada (22.6.6.3); situação ok / pede armadura / excede / não verificável (L, U, T e furo junto do pilar); aviso.
- `puncao/do_modelo.py`: critérios ligados no `pm.Criterios`; aviso da mínima; `PuncaoPilar.aci`; linha no resumo da
  janela. `memoria_puncao.py`: parágrafo da mínima e seção «Conferência pelo ACI 318-19 (só aviso)» (ressalva, nunca
  reprova).
- Critérios novos (Lajes: punção): `puncao_armadura_minima` (escolha, padrão «Não») e `puncao_conferencia_aci` (Não),
  desligados por padrão (D-1066). A prancha padrão não muda.
- Testes: tests/calcpunc/test_puncao_franca_fr7.py (oráculos à mão: n = 1 pelo τRd3 × 3 pelo contorno no exemplo do
  CalcPunc; b0 2000/1200/850 mm, vc 1,6760 MPa, λs 0,95346 com d = 300 mm; caso em que o ACI pede e a NBR dispensa).
- Pendências: regressão contra a planilha 9552 (D-1061, planilha não enviada); ACI na calculadora isolada; parcela
  γv·Mu do ACI (calibração).
