## 26/12/2026 — AS.4c: perfil de aço curvo (calandrado)

- Botão «Curvar perfil» (aba Modelo, grupo Aço, e vista de trabalho): a barra ganha a flecha ou o raio e o lado da curva; as pontas ficam no lugar. A
  janela acompanha a seleção, vale para várias barras e tem «Endireitar». Os mesmos campos estão no painel Propriedades.
- Campos novos na barra metálica: `flecha` e `curva_para`. A linha lançada passa a ser a corda do arco; o arco do perfil é concêntrico a ela.
- Pórtico em trechos sobre o arco; carga por metro, peso e vento local pelo desenvolvimento. As barras que chegam ao arco ligam a ele.
- Verificação com os efeitos da curvatura (D-3505): flambagem fora do plano com torção, flexão das mesas, força radial na alma, h/R, torção.
- 3D, vistas, capturas no arco, perspectiva, planta e IFC com o perfil curvo. Na prancha: corda, flecha, raio no eixo, raios de dentro e de fora e
  desenvolvimento; a lista de material dá o comprimento desenvolvido.
- Ligações, Tekla e CNC avisam que o perfil curvo ficou de fora (D-3506). As macros de terças recusam a viga curva (D-3507).
- Testes: `tests/test_perfil_curvo_as4c.py`, `tests/test_verificacao_perfil_curvo_as4c.py` e `tests/test_peca_curva_as4c.py`, com contas fechadas do
  arco e soluções da teoria da elasticidade refeitas nos testes.
- Capturas: `tools/bench/capturar_as4c.py`.
- Pendências: D-3505 a D-3507.

AGUARDA VALIDAÇÃO: ok visual das capturas do PR.
