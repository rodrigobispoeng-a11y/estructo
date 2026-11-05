# Dúvidas abertas

Normas ambíguas, dados faltando e bloqueios. Formato de cada entrada: data, item do ROADMAP,
pergunta, hipótese conservadora adotada (e onde ela está marcada no código), estado (aberta /
respondida em <data>).

Perguntas de produto ainda abertas no PLANEJAMENTO (seção 21): tipo de acesso à V25 do TQS (P13).

---

## D-01 — Itens de materiais na NBR 6118:2026 (aberta)
- Data: 05/11/2026. Item: C.4.
- Pergunta: as fórmulas de Eci, Ecs (8.2.8) e fct (8.2.5), o Es do aço (8.3.5) e os pesos específicos (8.2.2) mudaram na edição 2026? O agente não tem o texto da 2026.
- Hipótese adotada: usar as fórmulas da NBR 6118:2014 também no perfil 2026. Cada valor calculado mostra a origem "NBR 6118:2014 <item> (perfil NBR 6118:2026: a conferir, DUVIDAS D-01)" na janela de materiais e no arquivo (`estructo/normas/materiais_6118.py`).
- Resolve com: o Eng. Rodrigo confere os itens na 2026 (vale entrar na lista do E.4, delta 2014→2026).
- Atualização 05/11/2026: a NBR 6118:2026 é a 2023 + Emenda 1. A Emenda 1 não altera 8.2.2, 8.2.5, 8.2.8 nem 8.3.5 (só a definição de Eci em 8.1 passa a citar o módulo cordal da NBR 8522-1). Falta conferir o texto base da 2023. Detalhes em `docs/normas/delta-6118-2023-em1-2026.md`.

## D-02 — Cobrimentos e classes mínimas na NBR 6118:2026 (aberta)
- Data: 05/11/2026. Item: C.6.
- Pergunta: as tabelas 7.1 (classe mínima de concreto) e 7.2 (cobrimento nominal) e o item 7.4.7.4 (Δc com controle rigoroso) mudaram na edição 2026?
- Hipótese adotada: valores da NBR 6118:2014 também no perfil 2026; origem mostrada como "NBR 6118:2014 tabela 7.2 (perfil NBR 6118:2026: a conferir, DUVIDAS D-02)" (`estructo/normas/durabilidade_6118.py`).
- Hipótese extra: para concreto protendido em contato com o solo, usa-se o maior entre a linha "em contato com o solo" e viga/pilar protendido (30, 35, 45, 55 mm), marcada como hipótese conservadora na origem.
- Hipótese extra: para concreto protendido em contato com o solo e com controle rigoroso (7.4.7.4), aplica-se a redução de 5 mm sobre o valor da hipótese acima; a origem mantém a marca de hipótese conservadora e cita 7.4.7.4 (revisão de C.6, 05/11/2026).
- Pendência (revisão de C.6, 05/11/2026): a NBR 6118:2014 traz, numa nota da tabela 7.2, um cobrimento nominal mínimo maior (45 mm) para o trecho de pilar em contato com o solo junto aos elementos de fundação. Isso ainda **não** está representado: `cobrimento_nominal` não distingue esse trecho. Fica marcado por comentário `HIPÓTESE pendente (DUVIDAS D-02)` em `estructo/normas/durabilidade_6118.py` (função `cobrimento_nominal`). Hipótese conservadora até resolver: o usuário deve informar esse trecho como cobrimento do usuário (com justificativa) na região de durabilidade; quando houver o elemento pilar (G02), o valor passa a vir do código, com a origem citando a nota da tabela 7.2. Conferir também se a nota mudou na edição 2026.
- Resolve com: conferência do Eng. Rodrigo (entra no E.4), inclusive da transcrição dos números das tabelas 7.1 e 7.2 nos testes.
- Atualização 05/11/2026: a Emenda 1 da NBR 6118:2023 não altera as tabelas 7.1 e 7.2 nem 7.4.7.4. Falta conferir o texto base da 2023. Ver `docs/normas/delta-6118-2023-em1-2026.md`.

## D-03 — fck entre 50 e 55 MPa (aberta)
- Data: 05/11/2026. Item: C.4 (achado da revisão independente).
- Pergunta: os itens 8.2.5 (fct,m) e 8.2.8 (Eci) da NBR 6118:2014 dão uma expressão até C50 e outra de C55 a C90. Para 50 < fck < 55 a norma não diz qual usar, e a NBR 8953 só tem classes de 5 em 5 MPa. Vale aceitar fck fora das classes padronizadas?
- Hipótese adotada: rejeitar 50 < fck < 55 como erro de validação ("use C50 ou C55"), em `estructo/modelo/__init__.py` (validar) e `estructo/normas/materiais_6118.py` (FAIXA_INDEFINIDA). Valores intermediários fora dessa faixa (ex.: 32 MPa) continuam aceitos, com a expressão da faixa a que pertencem.
- Resolve com: decisão do Eng. Rodrigo (aceitar só classes da NBR 8953, ou definir um critério para a faixa).

## D-04 — Padrões dos critérios na NBR 6118:2026 (aberta)
- Data: 05/11/2026. Item: C.7.
- Pergunta: os padrões do catálogo de critérios mudaram na edição 2026? São eles: γc e γs (tabela 12.1), γf (tabela 11.1), redução de rigidez 0,8/0,4/0,3 (15.7.3), limite γz ≤ 1,1 para nós fixos (15.5.3) e flecha visual l/250 (tabela 13.3).
- Hipótese adotada: valores da NBR 6118:2014 também no perfil 2026. A origem mostra "padrão, NBR 6118:2014 <item> (perfil NBR 6118:2026: a conferir, DUVIDAS D-04)" (`estructo/criterios.py`). Para vigas usa-se 0,4, o caso As' ≠ As de 15.7.3 (o menor valor, conservador para a rigidez).
- Resolve com: conferência do Eng. Rodrigo (entra no E.4, delta 2014→2026).
- Atualização 05/11/2026: a Emenda 1 da NBR 6118:2023 não altera os valores padrão do catálogo. Ela acrescenta em 15.7.3 que, em edificações com menos de quatro pavimentos e elementos verticais pouco comprimidos (NSd < 0,1·Ac·fcd), a redução de rigidez desses elementos deve ser avaliada especificamente (afeta CR4, redução de rigidez de pilares; proposta: aviso na validação), e em 12.4.1 que outros γc podem ser exigidos em casos específicos. Falta conferir o texto base da 2023. Ver `docs/normas/delta-6118-2023-em1-2026.md`.

## D-05 — Modelo estrutural padrão do edifício (respondida em 05/11/2026)
- Data: 05/11/2026. Item: C.9.1.
- Pergunta: qual modelo estrutural (IV = grelhas dos pavimentos + pórtico de vigas e pilares; VI = lajes no modelo global, PLANEJAMENTO 6.1) deve vir marcado num edifício novo e em arquivos antigos que não têm o campo?
- Hipótese adotada: Modelo IV, por ser o primeiro a ser validado (PLANEJAMENTO, R3). Marcada como hipótese de padrão em `estructo/modelo/__init__.py` (`MODELO_ESTRUTURAL_PADRAO`, campo `Edificio.modelo_estrutural`). Arquivos provisórios sem o campo abrem com esse padrão. É só dado de entrada: nenhuma análise existe ainda.
- Resposta do Eng. Rodrigo (05/11/2026): adota a recomendação, Modelo IV como padrão. Comentários do código atualizados de hipótese para decisão.

## D-06 — Flecha limite (l/250) por tipo de elemento (respondida em 05/11/2026)
- Data: 05/11/2026. Item: C.10.1.
- Pergunta: o limite visual de flecha (tabela 13.3, vão/250) vale para vigas e para lajes. Deve haver um critério para cada tipo (vigas e lajes), com sobrescritas independentes?
- Hipótese que vigorou até a decisão: um só critério, `flecha_denominador`, classificado em Lajes, valendo para vigas e lajes.
- Decisão do Eng. Rodrigo (05/11/2026): critérios por elemento. A flecha limite visual vira dois critérios independentes, com o mesmo padrão (250), faixa, item (13.3, tabela 13.3) e escopos: CR8 `flecha_denominador` (Lajes, chave antiga mantida) e CR9 `flecha_denominador_vigas` (Vigas, chave nova). Item C.10.1b, em `estructo/criterios.py`.
- Migração: o formato provisório do projeto e o da biblioteca do escritório passam à versão 2. Ao ler um arquivo versão 1 com sobrescrita(s) de `flecha_denominador` e nenhuma de `flecha_denominador_vigas`, cada uma ganha uma cópia para vigas (id novo, mesmo valor, escopo, alvo, autor e data) e sai um aviso de leitura. Arquivo versão 2 não é migrado (nele, sobrescrita só de lajes é intencional). Testes em `tests/test_flecha_por_elemento.py` e `tests/test_criterios.py`.
- Mudança de especificação no mesmo item (Eng. Rodrigo, 05/11/2026): o código dos critérios passou a ser "CR" + número sequencial global (CR1, CR2...), único e permanente; o tipo de elemento só agrupa. Os códigos antigos (GER-001, LAJ-002...) nunca foram publicados.

## D-07 — Modelo padrão do corte esquemático do edifício (aberta)
- Data: 05/11/2026. Item: C.9.2.
- Pergunta: o corte esquemático fixo à esquerda da janela Dados do edifício seguirá um desenho-modelo padrão, que recebe os títulos dos pavimentos e as cotas. O modelo será fornecido pelo Eng. Rodrigo.
- Hipótese adotada: desenho provisório simples (níveis, títulos e cotas), em componente isolado com estilo de desenho trocável, marcado "representação provisória" na tela.
- Resolve com: o modelo padrão do Eng. Rodrigo.
- Situação em 05/11/2026: o Eng. Rodrigo pediu para deixar o desenho provisório por enquanto; ele envia o modelo depois.

## D-08 — Cota absoluta dos pavimentos e `Projeto.cota_referencia` (respondida em 05/11/2026)
- Data: 05/11/2026. Item: C.9.3.
- Pergunta: a cota de cada pavimento passou a ser a cota absoluta, coordenada Z global do modelo do edifício, que será a elevação dos pavimentos na exportação IFC; ela pode ser definida pelo usuário (`Edificio.definir_cota_absoluta`). O projeto já tem `Projeto.cota_referencia` ("cota altimétrica do nível 0,00 do projeto"). Somar as duas contaria a altitude duas vezes. Qual manda?
- Decisão do Eng. Rodrigo (05/11/2026): o Z global é a cota absoluta definida no editor do edifício. Portanto Z global = cota do pavimento; `Projeto.cota_referencia` não é somada ao Z (nem na tela, nem na memória, nem na futura exportação IFC) e fica só informativa. Citada em `estructo/modelo/__init__.py` (docstrings de `Pavimento` e `Edificio`, comentário de `Projeto.cota_referencia`) e no teste `test_projeto_sem_cota_referencia_e_z_e_a_cota_do_pavimento`.
- Complemento do Eng. Rodrigo (05/11/2026): a cota absoluta é a do nível osso da estrutura (N.O), isto é, a face superior da estrutura, sem revestimento nem contrapiso.
- Decisão do Eng. Rodrigo (05/11/2026): o campo `Projeto.cota_referencia` sai do projeto (item C.9.6). Arquivos provisórios antigos que o têm continuam abrindo; o valor é descartado com aviso.
