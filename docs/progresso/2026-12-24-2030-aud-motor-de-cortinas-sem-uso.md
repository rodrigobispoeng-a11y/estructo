## 24/12/2026 — AUD: código sem uso do motor de cortinas e outros nomes mortos

- Saíram do motor de cortinas as partes do MuroCalc que o Estructo nunca chama: memória de cálculo, planta,
  quantitativo, drenagem, 3D, talude, leitura de DXF de referência, detalhamento do muro em L e correlações do furo. O
  cálculo, as pranchas e as telas não mudam. A memória e o desenho da cortina são os do próprio Estructo.
- Saíram ainda a leitura do PORLID e o gerador de combinações do SapataCalc, que só os testes deles chamavam. O Estructo tem
  os seus (`tqs/resultados_fundacoes`, `analitico/combinacoes`).
- Saíram também funções sem uso em muros, sapatas, protensão, piscinas e planta (gancho e pino de estribo, exemplos,
  estacas do muro e outras).
- Prova: `tools/bench/codigo_sem_uso.py` segue as chamadas a partir das telas. Ele achou que a Central chama funções
  pelo nome em texto (`estructo/avisos.py`); essas ficaram.
- Testes: os que só conferiam o texto da memória e a tabela da planta do app de origem saíram com ele. Os de cálculo
  ficaram, com os mesmos oráculos. Os exemplos que só os testes usam foram para `tests/cortina_motor/exemplos_motor.py`.
- Ficaram para depois, porque há PR aberto nos arquivos: `muro_desenho` (`_secao`, `_leque`, `_ancora`, `_nivel`),
  `impossivel_dimensionar` (`Ponto`, `recusa_corrida`), `colocacao._no_poligono`, `calcpunc/detalhamento` (`_fmt2`) e
  `combinacoes.deslocamentos_nas_estacoes`.
- Conferido também que nenhum import nem chamada aponta para nome apagado. A suíte completa roda no lote.
