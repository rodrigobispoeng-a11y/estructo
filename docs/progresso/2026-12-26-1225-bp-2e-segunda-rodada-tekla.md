## 26/12/2026 — BP.2e: viga em cantoneira conferida no Tekla; NC pendentes (parcial)

- Segunda rodada no Tekla 2025, com as mesmas 18 peças: a viga em cantoneira de abas desiguais entra no lugar, com 0,0 mm de diferença na caixa. O modelo
  ficou como estava, sem salvar.
- Restam as duas cantoneiras giradas, com 2,5 e 2,4 mm a mais na caixa: são os cantos vivos do perfil paramétrico do Tekla, já conferidos por conta.
- Os NC não saíram: o programa agora compila, mas o Tekla só exporta com a numeração em dia. Numerar muda as marcas do modelo aberto, então não foi feito.
- Pendências: gerar os NC do T, do I de mesas diferentes e da cantoneira num modelo à parte, numerado, e comparar com os do Estructo.
- Decisão do Eng. Rodrigo em 26/12/2026: gerar os NC num modelo novo e vazio, EST-TEKLA-NC. O roteiro com `--nc` agora só aceita esse modelo, põe as
  três vigas, espera que a pessoa numere (a API do Tekla não numera) e compara cada NC com o do Estructo. Falta rodar no notebook.
