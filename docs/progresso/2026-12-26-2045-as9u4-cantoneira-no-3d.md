## 26/12/2026 — AS.9u4: cantoneira do contorno dos vãos no 3D e nas pranchas

- «Importar ligações» leva ao 3D as cantoneiras dos vãos da cobertura que atendem, com a chapa dobrada, os parafusos, os furos nas duas almas e o corte da peça a 10 mm do apoio (D-4042).
- Macro «Cantoneira nas almas» na barra «Ligações», para perfis U e Ue dobrados.
- Nas folhas: um detalhe por tipo de ponta, a linha «Contorno de vão» no quadro de nós, a chapa desenvolvida com a seção da dobra e a lista de material com as cantoneiras e os parafusos.
- A chapa metálica do modelo aceita uma dobra de 90° («Segunda aba» nas propriedades).

Testes: `tests/test_cantoneira_no_3d_as9u4.py`. Capturas: `tools/bench/capturar_as9u4.py`.

Pendências: na junção com a main, o corte e o suporte da terça (#2582) precisam levar também o barrote, e os dois importadores devem dividir a mesma verificação.
