## 24/12/2026 — PRE.11a: a viga pré-moldada nas etapas e a ligação com a capa

- **Cálculo:** a peça sozinha no saque, no içamento e na montagem (flexão e cortante, com o fck de cada idade); no uso final, a seção com a capa; a junta
  entre as duas pela NBR 9062, 6.3.3; e a fissuração com as tensões somadas das duas fases.
- **Prancha:** a viga com capa e ponta articulada passa a sair por peça, sem a tarja, com os estribos subindo até a capa, a capa na seção e as notas do concreto
  de cada etapa e da face rugosa. A viga com engaste segue no detalhe por viga.
- **Critérios novos:** fck de saque das vigas (0,50) e coeficiente da montagem (1,20).
- **Muda em obra existente:** o fck de saque da viga em branco sobe de 0,30 para 0,50 do final. A viga sem capa pode ganhar estribo ou barra se a montagem mandar.
- **Testes:** `tests/test_viga_etapas_pre11a.py`, com contas à mão; os números de saque da viga em `test_pre_moldado_dados_pre3.py` seguem o critério novo.
- **Revisão:** aprovada na 2ª rodada; a 1ª achou a armadura mínima sem a capa, o cortante na alça final, o estribo do dente sem a junta e a ponta engrossada.
- **Captura:** `docs/capturas/pre-11a-folha.png`.
- **Dúvidas:** D-2925 e D-2926.
- **Falta na PRE.11:** armadura negativa da capa, flecha em três fases e posição das alças.
