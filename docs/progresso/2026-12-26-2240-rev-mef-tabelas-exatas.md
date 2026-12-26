## 26/12/2026 — REV: tabelas da calculadora de elementos finitos devolvem o valor exato

Leitura linha a linha de `estructo_ui/mef` inteiro (armado, cena, janela, memorial, painéis, vibração e vista).

- **Propriedades**: «OK» em «Materiais, seções e espessuras» sem mudar nada relia os números da tela, arredondados em seis
  algarismos, regravava o modelo e deixava o cálculo desatualizado. O mesmo arredondamento atingia as linhas vizinhas de uma
  célula editada. A tabela agora guarda o valor inteiro de cada número e só relê o que foi digitado.
- **Desfazer com o foco na tabela**: Ctrl+Z voltava o ψ ou o fator da combinação no modelo e a tabela seguia com o valor novo.
- **Caso atual**: remover um caso de carga passava o «Caso atual» para o que ficava na mesma linha, e a carga seguinte ia para
  outro caso. Agora ele segue o caso escolhido, também quando é renomeado.
- **Coordenada digitada**: «@dx; dz» como primeiro ponto partia da cota zero, não do plano de trabalho; com a barra começada na
  vista 3D, o segundo ponto digitado ia para a outra vista.
- Testes em `tests/test_rev_mef_telas.py`; os cinco falham com o código anterior.

Conferir: modelos salvos da calculadora em que se apagou um caso de carga e depois se lançaram outras cargas.
