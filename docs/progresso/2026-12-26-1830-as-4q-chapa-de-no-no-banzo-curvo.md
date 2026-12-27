## 26/12/2026 — AS.4q, chapa de nó no banzo curvo

- A macro «Chapa de nó» passa a aceitar o banzo curvo, por dentro e por fora do arco, em perfil I ou tubo (D-3738).
- Os nós da tesoura de banzo curvo entram nas ligações do projeto com o ângulo da tangente, e o detalhe calculado vai ao 3D.
- O perfil curvo sai na vista 3D, no contato das soldas e na conferência do modelo em trechos a até 1 mm do arco.
- Junta o #2622, que refez a chapa de nó, ao #2645. Teste: `test_chapa_de_no_no_banzo_curvo_as4q.py`, com as distâncias ao centro do arco feitas à mão.
- Revisão independente: 1ª rodada reprovada (fresta na chapa retangular larga ou assimétrica e nó além da ponta do banzo), corrigida com teste.
  Capturas por `tools/bench/capturar_as4q.py`, no cartão; ok visual do Eng. Rodrigo em 26/12/2026, 22h18 UTC.
- Pendências: chapa do contraventamento da cobertura no banzo curvo; nó do apoio com o banzo curvo chegando ao pilar.
- Na folha da tesoura, reta ou curva, a marca de cada chapa de nó virou chamada no lugar livre mais perto; antes caía sobre os banzos e as diagonais.
- 27/12, junção com a main (pilha do #2472): a folha da treliça é a nova, com as pontas cortadas e o quadro das chapas; o banzo curvo entra nela pelo arco. As pontas típicas
  da alma (MET.22b) se cortam na tangente do arco onde cada barra o encontra; pela corda, ficavam até 1,9 mm dentro do banzo.
