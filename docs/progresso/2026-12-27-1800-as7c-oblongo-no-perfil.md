## 27/12/2026 — AS.7c: furo oblongo no perfil e na chapa de ligação

- «Furo oblongo» passa a aceitar os perfis e as chapas criadas pelas ligações: muda o grupo de parafusos inteiro na peça clicada, a 0° ou a 90° (D-3535).
- Refazer a ligação com outras medidas mantém o furo.
- A ficha do perfil desenha o furo alongado, com a chamada «6 obl. 21 × 47» e as cotas pelo centro. A marca muda, e o arquivo NC leva o furo alongado.
- As propriedades do grupo de parafusos dizem em que peças o furo é oblongo. A coluna de furos da planilha passa a contar também os oblongos das chapas.
- Vale também para a IA, em `alongar_furos_da_chapa`.

Testes: `tests/test_oblongo_no_perfil_as7c.py` e `tests/test_oblongo_no_perfil_na_tela_as7c.py`, com contas à mão. Capturas: `tools/bench/capturar_as7c.py`.

Pendente: ok visual do Eng. Rodrigo; verificação da resistência com furo alongado.
