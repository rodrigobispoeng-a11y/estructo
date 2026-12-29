## 26/12/2026 — AS.4r: nó do apoio do banzo curvo e chapa do contraventamento

- Onde a tesoura de banzo curvo chega ao apoio, a macro «Chapa de nó» aceita o banzo: o tubo entra rasgado e soldado; com o perfil I, a chapa fecha o
  canto e se recorta em volta da chapa de topo. O montante ou o pilar cresce até cobrir a ligação (D-4060).
- O nó do apoio entra nas ligações do projeto com o ângulo da tangente, e o detalhe calculado vai ao 3D.
- O contraventamento da cobertura ganha chapa no banzo curvo, no plano da tangente (D-4061), com tubo ou cantoneira (D-4062).
- Teste: `test_no_do_apoio_do_banzo_curvo_as4r.py`, com o arco, os ângulos e as medidas feitos à mão. Dois testes da AS.4q mudaram porque o que eles
  recusavam passou a existir.
- Pendências: cálculo do canto em perfil I e do banzo inferior sobre o pilar; cantoneira do contraventamento na posição certa também no telhado reto.
- Revisão independente: 1ª rodada reprovada (a conferência deixava de acusar a chapa dentro do tubo que a recebe; o plano da chapa do contraventamento
  dependia da ordem das barras), corrigida com teste. Capturas por `tools/bench/capturar_as4r.py`, no cartão ao Eng. Rodrigo.
- Depois do cartão: a conferência acusa o banzo em I que atravessa as mesas do apoio, e o canto em perfil I sai como ligação sem verificação na prancha,
  no relatório e na Central (ACO-08).

Ok visual do nó do apoio e da chapa do contraventamento: aprovado pelo Eng. Rodrigo no cartão em 26/12 20h00 UTC, antes da nota «LIGAÇÃO SEM VERIFICAÇÃO» na prancha, mostrada a ele depois.
