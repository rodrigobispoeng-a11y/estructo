## 25/12/2026 — PRE.8e: a laje treliçada no edifício pré-moldado

- **Cálculo:** a laje lê o fck e o cobrimento de «Lajes» da aba «Pré-moldados». Na resistência entra o menor fck entre a vigota e a capa; nas armaduras mínimas, o maior (D-3310).
- **Lado sem viga:** a laje com um lado livre paralelo às vigotas passa a ser detalhada. Se as vigotas terminam no lado livre, sai erro com o motivo (D-3312).
- **Montagem** (`estructo/lajes/vigota_montagem.py`, D-3311): distância entre linhas de escoras pela treliça de aço, carga de cada linha, peso, pontos de içamento e fck do saque. Cinco critérios na aba «Pré-moldados». A conta entra na memória da laje.
- **Prancha:** «Montagem e escoramento das vigotas» por pavimento, com as linhas de escoras cotadas, o quadro por tipo de vigota e as notas.
- **Relatório de peças:** seção «Vigotas treliçadas», com peso e volume, somada aos totais.
- **Desenhos de antes:** as plantas de vigotas, positivos e negativos do edifício de concreto armado ou protendido não mudam.
- **Revisão:** reprovada na 1ª rodada: com a vigota mais fraca que a capa, a grelha e a flecha seguiam no fck do pavimento. Corrigido, com testes; entraram também a carga total mínima no escoramento e o aviso de laje encostada no lado sem viga.
- **Revisão, 2ª rodada:** cálculo certo; o aviso de laje encostada saía em falso no lado inclinado com viga. Corrigido, com teste.
- **Captura:** `docs/capturas/pre8e-montagem-das-vigotas.png`; ok visual do Eng. Rodrigo em 25/12/2026.
- **Testes:** `tests/test_laje_trelicada_pre_moldada_pre8e.py`, com contas à mão e comparação com as distâncias de catálogo de um fabricante.
- **Dúvidas:** D-3310 a D-3312; próxima D-3313.
- **Pendências:** solda dos nós da treliça e carga concentrada de uma pessoa sobre uma vigota (D-3311); alinhar as escoras na laje de lado inclinado; conferir as cargas na NBR 15696; a laje π é a PRE.23.
- **Defeito antigo achado pela revisão, não corrigido aqui:** com abertura na treliçada, `armadura_grelha._regioes_vigotas` falha ao ler o trecho da vigota, e a flecha do pavimento usa a taxa mínima no lugar do aço detalhado. Vale também para o concreto armado; vai em correção própria.
