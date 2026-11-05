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

## D-09 — Nível do terreno para a altura z do vento (aberta)
- Data: 05/11/2026. Item: C.12.1.
- Pergunta: as cotas dos pavimentos são absolutas (Z global N.O, D-08), mas o S2 da NBR 6123 (5.3.3) usa a altura z acima do terreno. Qual cota é o terreno?
- Hipótese adotada (conservadora): campo opcional `Vento.cota_terreno` (cota absoluta, com origem); sem ele, o terreno é a cota do pavimento de tipo Fundação (a menor, se houver mais de uma) ou, sem Fundação, a menor cota de pavimento. Medir z a partir do nível mais baixo dá z maior e, portanto, S2 maior. Pavimentos abaixo do terreno informado ficam sem vento. Em `estructo/modelo/__init__.py` (`cota_terreno_vento`), marcada como hipótese conservadora na origem do valor.
- Ponto a decidir junto: terreno em desnível (cotas diferentes em cada fachada) e subsolos parcialmente enterrados; hoje vale uma cota única por edifício.
- Resolve com: decisão do Eng. Rodrigo (e conferência de como o TQS define a cota do terreno para o vento).

## D-10 — Edição da NBR 6123 e transcrição das tabelas 1 e 3 (aberta)
- Data: 05/11/2026. Item: C.12.1.
- Pergunta 1 (edição): o agente conhece o texto da NBR 6123:1988. Há registro de uma edição de dezembro de 2023 (com errata incorporada em abril de 2025) que, segundo trabalhos técnicos, acrescentou um capítulo sobre ensaios em túnel de vento e discute novo mapa de isopletas. O agente não tem o texto da 2023 e não sabe se mudaram a tabela 1 (b, p, Fr, zg), a tabela 3 (S3), os casos de S1 (5.2), a expressão de q (4.2) ou a faixa das isopletas (30 a 50 m/s).
- Hipótese adotada: NBR 6123:1988 em `estructo/normas/vento_6123.py`; toda origem gerada leva "(edição 2023 a conferir, DUVIDAS D-10)".
- Pergunta 2 (transcrição, como a D-02): os números foram transcritos de memória técnica e precisam de conferência humana na norma. Tabela 1 (zg; b e p para as classes A, B, C): I 250 m (1,10/0,06; 1,11/0,065; 1,12/0,07); II 300 m (1,00/0,085; 1,00/0,09; 1,00/0,10); III 350 m (0,94/0,10; 0,94/0,105; 0,93/0,115); IV 420 m (0,86/0,12; 0,85/0,125; 0,84/0,135); V 500 m (0,74/0,15; 0,73/0,16; 0,71/0,175). Fr (categoria II, vale para todas): 1,00/0,98/0,95. Tabela 3 (S3): grupos 1 a 5 = 1,10; 1,00; 0,95; 0,88; 0,83. Faixa das isopletas usada só para aviso: 30 a 50 m/s. Testes: `tests/test_vento_6123.py` (`test_tabela_1_transcrita`, `test_tabela_3_transcrita`).
- Observação: o pedido do C.12.1 citava, como exemplo, S2 = 0,86·0,98·3^0,125 para categoria IV classe B; pela transcrição, 0,86 é o b da classe A, e o da classe B é 0,85 (o oráculo do teste usa 0,85). Conferir.
- Pergunta 3 (citação): o subitem exato onde a NBR 6123:1988 define a força de arrasto Fa = Ca·q·Ae (seção 4) está citado de forma genérica ("seção 4"); conferir o número do subitem.
- Resolve com: conferência do Eng. Rodrigo na edição vigente (e decisão de qual edição o Estructo adota como padrão).

## D-11 — Hipóteses do cálculo do vento por pavimento (aberta)
- Data: 05/11/2026. Item: C.12.1.
- Hipóteses adotadas (conservadoras, marcadas em `estructo/normas/vento_6123.py` e `estructo/cargas/vento.py`):
  1. z < 5 m acima do terreno usa S2 de z = 5 m (a tabela 2 da 1988 começa em "até 5 m"; a expressão de 5.3.3 daria valores menores perto do chão). Como S2 cresce com z, nunca reduz o valor.
  2. Acima da altura gradiente zg da categoria, a expressão de S2 não é extrapolada: erro de validação.
  3. Forças de arrasto por nível: níveis = cotas distintas das instâncias de pavimento (Fundação de altura zero e o pavimento na mesma cota formam um nível); faixa de influência do meio do andar de baixo ao meio do andar de cima (o mais baixo começa nele, o mais alto termina nele), recortada no terreno; Ae = largura da fachada perpendicular ao vento (informada por direção) × altura da faixa; q da faixa = q no topo da faixa (o maior da faixa). Fa = Ca·q·Ae. Platibanda, ático e reservatório acima do último nível não entram. A prática comum (e provavelmente o TQS) usa q na cota do próprio pavimento, o que dá forças um pouco menores.
  4. Categoria, classe, Ca e largura únicos por edifício e por direção (sem variação de rugosidade por direção nem de largura por pavimento). Classe pode ser obtida com `classe_por_dimensao` (5.3.2), mas o usuário escolhe.
  5. Ângulo da direção: sentido para onde o vento sopra, medido do eixo X global, anti-horário, em rad (convenção a confirmar contra o TQS).
  6. S1 de talude ou morro (5.2 b) não é calculado: o usuário informa S1 e a origem é obrigatória.
- Resolve com: decisão do Eng. Rodrigo sobre cada hipótese, em especial a 3 (q no topo da faixa ou na cota do pavimento), antes da comparação com o TQS.

## D-12 — Redução das cargas variáveis em pilares e fundações (NBR 6120) (aberta)
- Data: 05/11/2026. Item: C.13.1.
- Pergunta 1 (edição e item): a edição vigente é a NBR 6120:2019 (Ações para o cálculo de estruturas de edificações). O agente não tem o texto. Fontes secundárias (busca de 05/11/2026; nenhuma é o texto oficial) indicam: o capítulo de redução de cargas variáveis foi reescrito, "com pequena revisão conceitual" (CBIC); a redução em pilares e fundações usa um multiplicador αn numa tabela citada como "tabela 19" (num projeto de revisão, "tabela 6.10"), com αn = 1,0 para 1 a 3 pisos, 0,8 para 4, 0,6 para 5 e 0,4 para 6 ou mais, isto é, os mesmos números da NBR 6120:1980 2.2.1.8 (0, 20, 40 e 60 % de redução). Confirmar na 2019: o número do item e da tabela, os valores, e se a redução se aplica à soma das cargas variáveis dos pisos acima (como na 1980).
- Pergunta 2 (exclusões): as mesmas fontes citam que a 2019 não permite a redução em garagens, reservatórios, coberturas, jardins, depósitos (inclusive de explosivos e inflamáveis) e áreas de reunião de pessoas, entre outras, e que, com usos diferentes, cada conjunto de pisos adjacentes de mesmo uso é tratado separadamente. Confirmar a lista completa e a regra dos conjuntos. O modelo ainda não tem o uso de cada piso, só o tipo de pavimento (Fundação, Térreo, Tipo, Cobertura, Outro).
- Pergunta 3 (redução por área de influência): a 2019 traz também redução em função da área de influência (vigas, lajes) além da regra por número de pisos? Se sim, entra em item próprio.
- Hipóteses adotadas (conservadoras), em `estructo/normas/reducao_6120.py`, `estructo/modelo/__init__.py` (`ReducaoSobrecarga`, `TIPOS_EXCLUIDOS_REDUCAO_PADRAO`, `_validar_reducao`) e `estructo/cargas/reducao_sobrecarga.py`:
  1. Redução DESATIVADA por padrão em todo edifício novo e em todo arquivo antigo (0 %). A tabela do edifício começa vazia.
  2. A tabela da NBR 6120:1980 2.2.1.8 (1, 2 e 3 pisos → 0 %; 4 → 20 %; 5 → 40 %; 6 ou mais → 60 %) existe só como modelo para conferência (`tabela_modelo_1980`, `ReducaoSobrecarga.carregar_modelo_1980`), com origem "NBR 6120:1980 2.2.1.8 — conferir na NBR 6120:2019 (DUVIDAS D-12)". Carregar o modelo não ativa a redução; ativar com linhas do modelo gera aviso de validação; alterar uma linha do modelo sem trocar a origem é erro.
  3. Tabela editável lida em degraus: a linha "n" vale de n pisos até a linha seguinte; a última vale para "n ou mais"; abaixo da primeira linha, 0 %. Cada linha exige origem.
  4. O elemento é o lance de pilar logo abaixo da ocorrência pedida (ou a fundação, para a ocorrência Fundação); atuam sobre ele a própria ocorrência e todas as de cima. Ocorrências de tipo Fundação não são pisos.
  5. Tipos excluídos por padrão: Térreo (garagem, salão de festas, área de reunião são comuns), Cobertura e Outro (uso desconhecido). O usuário pode mudar a lista e excluir pavimentos específicos (ex.: um "Tipo" usado como garagem).
  6. Contam só os pisos do primeiro conjunto contínuo de pisos não excluídos a partir do elemento para cima; um piso excluído encerra o conjunto e os pisos acima dele ficam sem redução. Pisos excluídos não reduzem e não entram em n.
- Resolve com: conferência do Eng. Rodrigo na NBR 6120:2019 (itens, tabela, exclusões, regra dos conjuntos de mesmo uso, área de influência) e decisão sobre os padrões 1, 5 e 6; conferir também como o TQS conta os pisos e aplica a redução, antes de qualquer comparação.
- Observações da revisão (05/11/2026): (a) pisos excluídos logo acima do elemento são pulados (não encerram o conjunto); o conjunto contínuo começa no primeiro piso não excluído — confirmar se essa leitura atende; (b) a NBR 6120:1980 conta o forro como piso, e o código exclui a Cobertura da contagem (mais conservador); a 2019 conta cobertura ou forro em n?

## D-13 — Formato do `LAYERST.DAT`: pontos que a 13.5 não define (aberta)
- Data: 05/11/2026. Item: D.2.1. Fonte do formato: PLANEJAMENTO 13.5 (observação dos dois arquivos do escritório; não há especificação do TQS no repositório). O arquivo real não foi visto por este agente e não entra no repositório.
- Hipóteses adotadas (leitura mais conservadora: recusar o que não se entende, com mensagem e número da linha), marcadas com "D-13" em `estructo/exportacao/camadas_tqs.py`:
  1. Linhas e comentários: fim de linha CRLF, LF ou CR. Linha vazia (ou só com espaços/tabulações) é ignorada. Comentários não são documentados: qualquer outra linha que não tenha exatamente 4 campos separados por vírgula é recusada (inclusive `#`, `;`, `//` ou cabeçalho). Pergunta: o TQS aceita comentários ou cabeçalho nesse arquivo? As duas linhas vazias do arquivo de formas são vazias mesmo, ou têm espaços?
  2. Espaços: espaço ou tabulação antes ou depois de qualquer campo (inclusive no fim da linha) recusa a linha. Números só com dígitos (sem sinal, sem decimal). Pergunta: o TQS tolera espaços?
  3. Faixas: `cor` de 1 a 255 (ACI; 0 = BYBLOCK e 256 = BYLAYER recusados); `nível_TQS` de 1 a 255 (o observado vai de 1 a 205; 0 recusado até confirmar); `campo3` inteiro >= 0 sem limite. `NOME` não vazio, até 255 caracteres, sem os caracteres que o AutoCAD recusa em nome de camada (`< > / \ " : ; ? * | = '` e o acento grave) e sem caracteres de controle. Pergunta: o TQS tem nível 0 ou acima de 255? Qual a faixa real dos níveis?
  4. Repetições: o mesmo `nível_TQS` duas vezes no mesmo arquivo deixaria a conversão ambígua; a segunda linha é recusada (mesmo se idêntica). A mesma camada CAD com `cor` ou `campo3` diferentes (ou grafia de maiúsculas diferente) entra na tabela, com aviso: não se sabe se a cor vale para a camada inteira (como um CTB por camada) ou para cada entidade. Pergunta: a cor é da camada no CAD ou da entidade? Os níveis 60 a 69 (`DESNIVEL`) têm todos a mesma cor?
  5. `campo3`: guardado como número cru, sem interpretação (hipótese da 13.5: tipo de linha, 0 contínua, 2 tracejada). Nada no Estructo usa esse campo até a confirmação.
  6. Codificação: com marca UTF-8 (BOM) → UTF-8; só ASCII → indiferente; UTF-8 válido → UTF-8, com aviso para conferir nomes acentuados; senão cp1252 (Windows). UTF-16, byte nulo ou byte indefinido em cp1252 → arquivo recusado. A codificação usada e o motivo vão no resultado da leitura, para a tela mostrar; o usuário pode forçar a codificação. Gravação padrão em cp1252 com CRLF; nome que não cabe na codificação dá erro (nunca troca caractere). Pergunta: o TQS grava esse arquivo em cp1252? Aceita UTF-8?
  7. O arquivo não diz se é de formas ou de armaduras: o tipo de desenho é escolhido pelo usuário ao importar, e a consulta exige o tipo (não há tabela global).
- Resolve com: o Eng. Rodrigo confirmar os pontos acima com os dois arquivos reais (teste no repositório privado `estructo-baselines`: 58 e 10 regras, destinos com vários níveis, duas linhas vazias no de formas, nenhum problema reportado) e, se possível, com a documentação do TQS sobre o `LAYERST.DAT`.

## D-14 — Configurações e recuperação automática: decisões adotadas como recomendação (aberta)
- Data: 05/11/2026. Item: D.1 (instrução do Eng. Rodrigo: registrar, adotar a recomendação e seguir).
- Decisões adotadas: (1) a preferência de unidades só sugere o perfil de projetos novos e o que a barra mostra sem projeto aberto; não muda o projeto aberto; (2) Ctrl+, abre Configurações; (3) recuperação ativada por padrão, a cada 10 min, em pasta local fora da nuvem; (4) cópia de recuperação com nome por sessão, nunca sobrescreve nem apaga cópia de outra sessão; cópia aberta e não salva é mantida e oferecida de novo; (5) ao salvar uma cópia sobre um original mais novo, aviso com "Salvar como…" padrão e "Gravar por cima" só por escolha explícita; (6) presença por sessão tocada a cada 60 s e válida por 180 s; (7) preferências fora do desfazer (não são dado do projeto); (8) tabelas de camadas CAD (D.2.2): só caminho e codificação nas preferências, arquivo relido ao abrir.
- Limitações registradas: duas instâncias não travam o mesmo arquivo de projeto (fica para o ADR de persistência, G01); instância travada por mais de 180 s tem as cópias oferecidas pela outra; relógios diferentes com pasta de recuperação em rede podem enganar a presença (a tela recomenda pasta local).
- Resolve com: revisão do Eng. Rodrigo.

## D-15 — Protocolo TQS e manifesto de caso: pontos que a seção 19 não define (aberta)
- Data: 05/11/2026. Item: E.5. Arquivos: `docs/validacao/PROTOCOLO-TQS.md` e `estructo/validacao/manifesto.py` (marcados "D-15").
- Hipóteses adotadas (conservadoras):
  1. Estados `rascunho` → `executado` → `conferido` → `aceito`, um passo por vez, sem volta e sem estado "reprovado": caso que diverge fica em `conferido` até correção (nova revisão) ou justificativa aceita; correção depois de `executado` é sempre nova revisão do caso (`r02`...), porque baselines são imutáveis (19.2). Pergunta: quer um estado explícito "reprovado" ou "substituído"?
  2. Papel por versão: V22 principal ou complementar; V23 só complementar (D-06 do PLANEJAMENTO); **V25 só complementar até a resposta da P13**. Só papel principal declara paridade.
  3. Modelo: além de `IV` e `VI`, o valor `outro`, com descrição obrigatória, para casos elementares (CT-01 a CT-04, CT-C) que não sejam um edifício processado em IV ou VI. Pergunta: como esses casos serão modelados no TQS (sempre dentro de um edifício IV/VI, ou num módulo de pórtico/grelha isolado)?
  4. Perfil do Estructo: perfil 2014 para qualquer nível; perfil 2026 só com grandezas VAL-01 a VAL-03 (leitura da 19.1A). VAL-00 fica fora do 2026 por prudência.
  5. Os **manifestos reais ficam no repositório privado** (trazem build, módulos e valores de critérios transcritos do TQS); no público só o esquema e manifestos fictícios de teste. Estrutura de pastas proposta na seção 6.4 do protocolo; nome `CT-01-r01.manifesto.json`. Texto livre limitado a 2000 caracteres para o manifesto não carregar conteúdo.
  6. Hash SHA-256 dos bytes de cada arquivo (igual ao `Get-FileHash` padrão do PowerShell), em minúsculas; `.gitattributes` com `* -text` no `estructo-baselines` (conversão de fim de linha muda o hash); `revisao_repositorio` é o hash completo do commit (40 ou 64 hexadecimais).
  7. Referência de tolerância no formato `TOL-XXX[-YYY]` (ex.: `TOL-REACOES-GLOBAIS`); os nomes e os valores são do E.7. `aceito` exige referência em toda grandeza e nenhuma limitação que afete a conclusão.
  8. Quem confere e aceita é o Eng. Rodrigo; o código só exige `por` preenchido e datas AAAA-MM-DD em ordem (executado ≤ conferido ≤ aceito).
  9. Valores de critérios e parâmetros de calibração são guardados como texto, como lidos no TQS, sem conversão; a interpretação e o equivalente no Estructo vêm do mapa do E.6.
- Resolve com: aprovação do protocolo pelo Eng. Rodrigo (pontos 1, 3 e 5 em especial) e resposta da P13.

## D-16 — Leitura de V0 entre isopletas da NBR 6123 (aberta)
- Data: 05/11/2026. Item: C.12.3a. (Número D-15 deixado livre para o item E.5, que corria em paralelo.)
- Pergunta 1 (regra entre isopletas): o agente não sabe o que a NBR 6123 (1988 ou 2023) diz sobre o valor de V0 num ponto entre duas isopletas (adotar a maior, interpolar, outro critério). Não foi inventada regra normativa.
- Hipótese adotada (conservadora), em `estructo/cargas/isopletas.py` (constante `DUVIDA`, origem gerada com "hipótese conservadora D-16"): V0 = maior valor entre as duas isopletas que cercam o ponto (a mais próxima e a primeira cruzada pelo raio que sai do ponto no sentido oposto a ela); sobre a linha (até 1 m), o valor dela. Mesmo valor dos dois lados (interior de anel fechado, ou faixa entre duas linhas distintas de mesmo valor): SEM valor, V0 = None com o motivo "região entre isopletas de mesmo valor X m/s: valor interno desconhecido — informe V0 manualmente" e as duas isopletas como candidatas, nas duas regras (pode haver máximo local acima da linha). Este último critério foi endurecido na revisão do C.12.3a (antes: valor da linha) e ainda não foi aprovado pelo Eng. Rodrigo. A interpolação linear pela distância existe como alternativa (`REGRA_INTERPOLACAO`), não é o padrão e a origem leva "NÃO conservadora".
- Pergunta 2 (fora da faixa das linhas): ponto além da isopleta extrema (sem isopleta do outro lado) ou além do fim das linhas digitalizadas: hoje a consulta não devolve valor (V0 = None com o motivo, e a isopleta mais próxima como candidata) e o usuário informa V0. Adotar o valor da isopleta extrema seria aceitável? (Pode ser contra a segurança do lado de valores maiores.)
- Pergunta 3 (regiões entre isopletas de mesmo valor): dentro de uma isopleta fechada (máximo ou mínimo local) ou na faixa entre duas linhas distintas de mesmo valor, a consulta hoje não dá valor (hipótese conservadora acima). A norma diz algo sobre o interior? Adotar o valor da linha seria aceitável quando a região for um mínimo local?
- Limitações registradas: distâncias na projeção equirretangular local centrada no ponto (erro da ordem de 1 % a centenas de km); o leitor não verifica cruzamento de isopletas de valores diferentes (arquivo inconsistente) nem se a sequência de valores é contínua.
- Formato do arquivo (fora do repositório, direito autoral): `docs/formatos/isopletas.md`.
- Resolve com: conferência do Eng. Rodrigo na NBR 6123 (edição adotada, D-10) e, se possível, de como o TQS lê V0 entre isopletas.

## D-17 — Mapa dos parâmetros de calibração do TQS: conferências na V22 (aberta)
- Data: 05/11/2026. Item: E.6. Arquivo: `docs/validacao/parametros-calibracao.md` (identificadores `PC-NN`).
- Contexto: o mapa foi feito só com documentação pública. Os domínios da TQS (docs.tqs.com.br, tqs.com.br, dl.tqs.com.br) não abriram no ambiente do agente; as páginas oficiais foram conhecidas pelo resumo do buscador (grau A do mapa). As fontes secundárias (grau B) também não foram abertas: só resumo do buscador (uma em dl.tqs.com.br, bloqueado; repositorio.ifg.edu.br respondeu 403). Nenhum nome, caminho ou valor padrão foi conferido na V22.
- Pergunta 1 (conferência geral): conferir na tela do TQS V22, para cada `PC-NN`, o nome exato, o caminho do menu e o valor padrão. Prioridade: PC-10, PC-11, PC-12, PC-13, PC-14, PC-22, PC-23, PC-24, PC-25, PC-50, PC-90 e PC-91. A V22 emite algum relatório textual dos critérios (que sirva de fonte documentada no manifesto, em vez de transcrição de tela)?
- Pergunta 2 (divisão por 1,4): na V22, os esforços das combinações ELU nas listagens da grelha e do pórtico saem com os ponderadores divididos por 1,4 (PC-91)? Isso decide se o extrator (E.9) lê valores característicos-equivalentes ou de cálculo.
- Pergunta 3 (módulo de elasticidade, PC-07): qual E a V22 usa no Pórtico ELU e no Pórtico ELS (fonte pública cita tangente inicial no ELU e secante no ELS)? O Estructo ainda não tem essa escolha.
- Pergunta 4 (base do pórtico, PC-50): sem SISEs, a base é sempre engastada? (suposição do mapa).
- Pergunta 5 (Modelo IV, PC-15 e PC-28): como a V22 representa o diafragma no Modelo IV e como transfere as cargas da grelha ao pórtico? Não foi achada fonte pública.
- Pergunta 6 (redutor de vigas, PC-14): a V22 usa 0,4 para todas as vigas ou distingue 0,5 (As' = As)? O Estructo usa 0,4 (CR5, D-04).
- Pergunta 7 (CT-17): o edifício-exemplo do TQS é processado em IV ou VI, com MULAXI ou efeito incremental, com SISEs ou base engastada? Define quais PC precisam de calibrador antes do CT-17.
- Pergunta 8 (estabilidade, PC-71): confirma que a comparação de estabilidade é γz do Estructo × γz do TQS (e não FAVt), e qual ponderação da carga vertical (PC-74) foi usada?
- Hipóteses adotadas (conservadoras): todo valor padrão citado vale só como "da fonte", não da V22; parâmetro sem nome público fica "nome a conferir no TQS V22"; o manifesto registra o nome como lido na tela e o `PC-NN` em `equivalente_estructo`; nenhuma leitura de arquivo de critérios do TQS fora do TQS.
- Resolve com: conferência do Eng. Rodrigo na V22 e, se possível, liberação dos domínios da TQS para o agente reabrir as fontes e confirmar ou rebaixar o grau de certeza.

## D-18 — Tolerâncias de comparação com o TQS: pontos que a 19.2 não define (aberta)
- Data: 05/11/2026. Item: E.7 (ponto de validação). Arquivo: `docs/validacao/TOLERANCIAS.md` (ids `TOL-...`, versão v1-proposta). Nenhum valor vale antes da aprovação.
- Contexto: a 19.2 fixa a forma |E − T| ≤ atol + rtol × escala e a ordem de exigência, mas nenhum número. Nenhuma fonte pública encontrada dá valores para comparar programas de análise de edifícios; todos os valores são proposta do agente. Domínios da TQS seguem bloqueados no ambiente do agente.
- Pergunta 1 (resolução das listagens, bloqueante): com quantas casas decimais (ou algarismos significativos) e em que unidade a V22 imprime, em cada listagem que será extraída (GREANA01.LST, esforços do pórtico, reações, deslocamentos, γz, armaduras), força, momento, deslocamento, γz, área de aço e comprimento de barra? Sem isso o piso de arredondamento (regra R4) não pode ser calculado.
- Pergunta 2 (ordem de exigência): a ordem da 19.2 foi lida como válida na cadeia completa (domínio EDIF) e nos casos elementares (ELEM), com o domínio ISOL (dimensionar/detalhar a partir da saída do TQS) mais rígido que o EDIF. Confirma essa leitura e a criação dos três domínios? **Dentro do ISOL a proposta inverte a ordem da 19.2**: TOL-COMP-ISOL (0,5 %) é mais rígida que TOL-AS-ISOL (2 %), porque o comprimento sai de fórmula fechada com a mesma armadura adotada e só o arredondamento difere, enquanto a área requerida passa por procedimentos iterativos (TOLERANCIAS.md, seção 7). Aceita a inversão, ou prefere a alternativa que respeita a ordem literal (TOL-COMP-ISOL com rtol 2 %)? No ELEM, os ids de ações (0,2 %) ficam mais folgados que o somatório de reações (0,1 %) no mesmo degrau; também precisa de confirmação.
- Pergunta 3 (flechas com fissuração): não estão na lista da 19.2. Proposta: TOL-FLECHA-ELS (5 % ELEM, 15 % EDIF), só quando os dois programas usam o mesmo método; métodos diferentes viram comparação de idealizações. Aceita? Também: a flecha com fissuração e fluência foi posta em VAL-04 (estabilidade) por falta de nível melhor; talvez pertença a VAL-05 (verificações de ELS do dimensionamento) ou a VAL-03 quando a análise não linear for do solver. Em que nível prefere?
- Pergunta 4 (comprimentos de barra): o TQS arredonda comprimentos de barra (passo de 1 cm, 5 cm, outro)? O passo entra no atol de TOL-COMP-ISOL e TOL-COMP-EDIF.
- Pergunta 5 (grandezas que faltam em `estructo.unidades.GRANDEZAS`): momento por largura (kN·m/m), área de aço por metro (cm²/m) e frequência (Hz) não existem; sem elas as grandezas TOL-LAJE-M, TOL-ASM e TOL-FREQ não podem ser declaradas no manifesto (que valida grandeza e unidade). Hoje kN·m/m teria de ser registrado como "forca" (kN), o que é dimensionalmente certo mas confunde. Proposta: acrescentar as três grandezas num item próprio (muda `estructo/`, fora do E.7).
- Pergunta 6 (onde guardar resolução e domínio): o manifesto não tem campo para a resolução impressa nem para o domínio (ELEM/EDIF/ISOL) da grandeza. Hipótese: o domínio vai no sufixo do id de tolerância e a resolução no arquivo de extração (E.9). Basta, ou o manifesto deve ganhar esses campos?
- Pergunta 7 (fronteira em decisões discretas): quando γz, flecha ou área de aço estão dentro da tolerância em torno de um limite normativo e os programas classificam diferente, a proposta é marcar "fronteira" e pedir decisão sua caso a caso, sem aprovação automática. Aceita?
- Pergunta 8 (escala por família): esforços e deslocamentos usam escala = maior |valor TQS| do mesmo elemento, componente e combinação, para não reprovar perto de momento nulo. Aceita, ou prefere escala local com atol maior?
- Hipóteses adotadas (conservadoras): sinais, convenções e decisões discretas sem tolerância; tolerância só em modelo compatibilizado; atol nunca abaixo de meia unidade da última casa impressa; γz comparado pelo acréscimo γz − 1; picos de laje junto a singularidades fora da tolerância até haver estudo de malha; VAL-07 sem proposta.
- Resolve com: aprovação do Eng. Rodrigo (por id ou em bloco) e resposta da P1 antes do primeiro caso comparativo.
