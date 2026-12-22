## 15/12/2026 — RR.20 flechas do global: só as barras com o fator mudado se remontam

Frente RR (thread «Cortar o tempo das flechas no global»).

- Medida (OBRA-7, main d8ec57c, nuvem): as 13 grelhas não lineares das flechas somam ~563 s de processador; a maior
  (16,7 mil barras, 53 resoluções) gastava 75 % montando o problema inteiro a cada iteração (`snapshot._montar` e a
  chave em pickle de cada elemento no núcleo) e só 4 % fatorando. Entre as iterações só muda o fator de Iy das barras
  fissuradas.
- `snapshot.ResolucaoComTrocas`: monta o problema da etapa uma vez (com um registro por barra do que não depende
  dos modificadores) e, a cada chamada, refaz só os elementos das barras com os modificadores mudados e as ligações
  P1 que elas criam, pelas mesmas funções de `_montar` (`_propriedades_da_barra`, `_com_fixidez`,
  `_elemento_da_ligacao_p1`); o núcleo recebe os `_Dados` dos outros elementos prontos (`nucleo.resolver(dados=)`).
  Seção com Iyz que gira para os eixos principais (a recusa S2-SECAO-IYZ depende do modificador) e momento imposto
  (AT.2c) voltam ao `resolver_snapshot` inteiro. `els_grelha._resolver_caminho` usa a classe; o snapshot com os
  fatores só se monta nas etapas marcadas e no fim.
- `els_grelha._termos_my`/`_my_no_ponto`: o My das três estações de cada barra com as parcelas das cargas guardadas
  na 1ª iteração, as mesmas operações de `cm._no_ponto` na mesma ordem.
- Resultado: as 13 flechas da OBRA-7 iguais às do global da main (hash de cada pavimento); 563 → ~306 s de
  processador, a maior 182 → 84 s, a 2ª 124 → 62 s (`tools/bench/flechas_pavimento.py`, mesmo container, uma de cada
  vez).
- Testes: `tests/test_flechas_remontagem_fl1.py` (trocas sorteadas na grelha de laje e viga T iguais à montagem
  inteira e o problema montado uma vez; ligação P1 refeita com a barra; My das parcelas igual ao `_no_ponto` bit a
  bit; flecha por parcelas igual ao caminho inteiro). `test_flechas_grelha_nl` limpa também a memória da rigidez
  (com ela cheia por outro teste do mesmo processo a geometria não era pedida).
- Medida e captura: `tools/bench/flechas_captura/sitecustomize.py` e `tools/bench/flechas_pavimento.py`.
- Pendências: o que sobra nas flechas é a rigidez das barras que mudaram (~20 %), a leitura dos esforços de todos os
  elementos a cada iteração, a fatoração e o hash do snapshot final; pórtico (`transferir_edificio`) na fila da RR.
