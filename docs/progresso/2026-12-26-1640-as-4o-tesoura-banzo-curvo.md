## 26/12/2026 — AS.4o, tesoura de banzo curvo

- A macro da tesoura ganhou o telhado «Arco de banzo curvo»: o banzo superior é um perfil só, calandrado, e o inferior o acompanha com «Paralelo ao
  superior». O painel só oferece os perfis que se curvam, e a prévia mostra a curva.
- Terças, contraventamento e beiral seguem o arco.
- Verificação: flambagem no plano entre os nós, fora do plano entre os pontos travados, momento da força no desvio da curva e flecha entre os pilares, entre as pontas do treliçado e
  no beiral.
- Pranchas: perspectiva, elevações e desenho do conjunto com o arco; comprimento e peso pelo desenvolvimento; nota com os raios.
- Testes: `tests/test_tesoura_banzo_curvo_as4o.py`, com as contas à mão. Capturas: `tools/bench/capturar_as4o.py`.
- Dúvidas: D-3736 e D-3737. A segunda é um achado contra a segurança no telhado «Arco» de barras retas, que já existia e pede item próprio.
- Revisão: reprovado na primeira (flecha do beiral medida no vão inteiro no arranjo padrão; exceção no 3D com o tubo circular curvo escolhido); os dois
  corrigidos, com teste. A segunda achou o vão da flecha errado com pilar no meio; corrigido, com teste.
- Pendências: chapa de nó sobre o banzo curvo, vento em cobertura curva e peça curva no Tekla.

Ok visual do Eng. Rodrigo no cartão, em 26/12/2026.
