## 28/12/2026 — AS.10h: opção «Fixada» da escada marinheiro

- Desde o #2632 (28/12, 07h28 UTC), a opção «Na parede» da escada marinheiro aparecia como «Na terça e na parede», o texto da calha: as duas usavam o mesmo nome de constante em `conjuntos_metalicos.py`.
- Escada na parede gravada antes: a verificação das peças de aço do edifício parava com «Fixada: Na parede não existe aqui». Escada lançada durante a troca: a conta saiu certa, como presa na parede, e só o texto estava errado.
- A constante da calha passou a `NA_TERCA_E_NA_PAREDE`. Ao abrir o arquivo, a escada gravada com o texto da calha volta a «Na parede». O mesmo vale para o padrão de ligação salvo pelo usuário na biblioteca, que durante a troca sumia da lista
  quando gravado antes dela.
- Testes: as opções das duas macros, a escada aberta com cada um dos dois textos e verificada com o edifício, o padrão do usuário com os mesmos dois textos, a calha escorada na longarina, e nenhum nome de constante repetido no módulo.
