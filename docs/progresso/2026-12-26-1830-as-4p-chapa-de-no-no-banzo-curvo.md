# AS.4p: chapa de nó no banzo curvo (26/12/2026)

- A macro «Chapa de nó» passa a aceitar o banzo curvo, por dentro e por fora do arco, em perfil I ou tubo (D-3738).
- Os nós da tesoura de banzo curvo entram nas ligações do projeto com o ângulo da tangente, e o detalhe calculado vai ao 3D.
- O perfil curvo sai na vista 3D, no contato das soldas e na conferência do modelo em trechos a até 1 mm do arco.
- Junta o #2622, que refez a chapa de nó, ao #2645. Teste: `test_chapa_de_no_no_banzo_curvo_as4p.py`, com as distâncias ao centro do arco feitas à mão.
- Pendências: chapa do contraventamento da cobertura no banzo curvo; nó do apoio com o banzo curvo chegando ao pilar.
