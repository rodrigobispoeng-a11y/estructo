# Mapa dos parâmetros de calibração e critérios do TQS

Item E.6 do ROADMAP. Base: PLANEJAMENTO 6.1 (parágrafo [v0.5] dos parâmetros de calibração), 6.4,
6.5, 19.1, 19.4 e 20.1 (risco R2); protocolo `docs/validacao/PROTOCOLO-TQS.md` (seção 6.1, passo 2);
esquema `estructo/validacao/manifesto.py` (`ParametroTQS`). Dúvidas: `docs/DUVIDAS.md`, D-17.

Estado: **proposta** (05/11/2026), a conferir pelo Eng. Rodrigo na tela do TQS V22. Nada aqui é
paridade nem valor de aceite.

## 1. Para que serve e como ler

Antes de comparar qualquer edifício (CT-06 em diante) e antes de montar os calibradores CT-C
(19.4), é preciso saber **quais escolhas do TQS mudam os números** que vamos comparar. Este mapa
lista essas escolhas por subsistema, cada uma com um identificador permanente `PC-NN`, e diz:

- **Nome no TQS**: só o nome do parâmetro, da opção ou do menu, como citado na documentação
  pública. Quando a fonte pública não traz o nome, a linha diz **"nome a conferir no TQS V22"** e
  descreve só o efeito. Nenhum nome foi inventado.
- **Onde fica**: caminho de menu ou arquivo de critérios, só quando citado em fonte pública.
- **Efeito esperado** sobre as grandezas comparadas (níveis VAL do 19.1).
- **Equivalente no Estructo hoje**: critério `CRn` de `estructo/criterios.py`, campo do domínio
  (`estructo/modelo/`) ou **"não existe ainda"**.
- **Certeza** (seção 2).

O mapa não traz texto de manual do TQS nem de norma: só nomes, caminhos e o efeito descrito com
palavras próprias.

## 2. Graus de certeza

| Grau | Significado |
|---|---|
| **A** | Documentação oficial pública da TQS (docs.tqs.com.br, tqs.com.br, dl.tqs.com.br), página identificada pela URL. **Limitação desta sessão:** os domínios da TQS não puderam ser abertos (bloqueio de rede do ambiente do agente); o conteúdo foi conhecido só pelo resumo do mecanismo de busca. Mesmo grau A precisa ser conferido na tela da V22: a página pode ser de outra versão. |
| **B** | Fonte pública secundária: TCC, dissertação, artigo, boletim TQS News antigo. Nome ou valor pode ser de outra versão. **Nenhuma fonte B foi aberta nesta sessão:** todas ([8], [9], [10], [17], [20]) foram conhecidas só pelo resumo do buscador ([20] está em dl.tqs.com.br, bloqueado; repositorio.ifg.edu.br, do [10], respondeu 403). |
| **S** | **Suposição do agente**, sem fonte. Só orienta a conferência; não pode ser usada como fato. |

**Regra única de acesso:** nenhuma fonte deste mapa, de grau A ou B, foi aberta e lida na íntegra;
todas foram conhecidas só pelo resumo do buscador. Por isso as linhas não levam etiqueta
"(resumo)": a regra vale para todas igualmente. As afirmações de maior impacto levam, na própria
linha, "a conferir (D-17 Pn)".

Nenhuma linha está marcada como "conferida na V22". Todos os valores padrão citados são **da
fonte**, não da V22, até o Eng. Rodrigo conferir (D-17).

## 3. Como registrar no manifesto (`ParametroTQS`)

O manifesto tem duas listas do mesmo tipo `ParametroTQS(nome_tqs, valor, local,
equivalente_estructo)`:

- `parametros_calibracao`: os itens marcados **[cal]** neste mapa (a lista da 6.1: flexibilização
  viga–pilar, MULAXI, divisores de torção, redutores ELU/ELS, malha de grelha, apoio de laje sobre
  pilar, trechos rígidos, e os que agem do mesmo modo sobre a rigidez).
- `criterios`: os demais (normativos ou de procedimento: combinações, vento, γz, dimensionamento).

Regras de preenchimento (complementam a D-15, ponto 9):

| Campo | Como preencher |
|---|---|
| `nome_tqs` | O nome **exatamente como aparece na tela do TQS V22** na execução, transcrito pelo Eng. Rodrigo. Não usar o nome deste mapa se a tela mostrar outro. Único dentro da lista (o validador recusa repetido). |
| `valor` | Texto como lido na tela, sem conversão (ex.: `"3"`, `"6,67"`, `"Sim"`). Unidade, se a tela mostrar, entra no texto. |
| `local` | Caminho de menu como visto na V22 (ex.: `Pórtico-TQS > Editar > Critérios > Critérios gerais > Pilares`). |
| `equivalente_estructo` | `PC-NN` deste mapa, seguido do equivalente: `"PC-12; não existe ainda"`, `"PC-14; CR4"`, `"PC-01; Edificio.modelo_estrutural"`. |

O modelo IV/VI não vai como `ParametroTQS`: tem campo próprio (`modelo`). O PC-01 só documenta o
mapeamento.

Exemplo **fictício** (valores entre `<>` são marcadores; nenhum valor real do TQS):

```json
"parametros_calibracao": [
  {"nome_tqs": "MULAXI", "valor": "<como lido>",
   "local": "<caminho na V22>", "equivalente_estructo": "PC-12; não existe ainda"},
  {"nome_tqs": "<nome na tela: redutor de rigidez de pilares no ELU>", "valor": "<como lido>",
   "local": "<caminho na V22>", "equivalente_estructo": "PC-14; CR4"}
]
```

Nos calibradores CT-C, **um único** `PC-NN` difere entre as duas execuções do par (19.4); os demais
ficam iguais e registrados nos dois manifestos.

## 4. Mapa por subsistema

Legenda da coluna "Equiv.": `CRn` = critério do catálogo; campo = `estructo/modelo/__init__.py`;
"—" = não existe ainda.

### 4.1 Dados do edifício e escolha do modelo (IV × VI)

| ID | Nome no TQS | Onde fica | Efeito esperado | Equiv. no Estructo | Certeza |
|---|---|---|---|---|---|
| PC-01 | Modelo IV / Modelo VI | Dados do Edifício, aba Modelo [1] | IV: grelha por pavimento e pórtico de vigas e pilares, lajes fora do pórtico; VI: lajes no pórtico espacial, contribuindo na resposta lateral e vertical. Muda tudo de VAL-03 em diante | `Edificio.modelo_estrutural` (padrão IV, D-05); manifesto: campo `modelo` | A [1], B [17] |
| PC-02 **[cal]** | Pórtico ELU e Pórtico ELS (dois modelos) | Gerados no processamento do VI [2][3] | ELU (rigidez reduzida) dá esforços e estabilidade; ELS (rigidez integral) dá deslocamentos em serviço. Comparar deslocamento de serviço com o pórtico ELU, ou o contrário, é erro de extração | — (só os redutores ELU, CR4–CR6) | A [2][3] |
| PC-03 | Opção de análise com efeito incremental | Dados do Edifício, aba Modelo, janela do efeito incremental [4] | Exige Modelo VI; com ela o MULAXI é ignorado (PC-12). Muda normais de pilares e momentos de vigas sob carga vertical | — | A [4] |
| PC-04 | Botão de interação solo-estrutura | Dados do Edifício, aba Modelo [1] | Troca a vinculação da base (PC-50) | — | A [1] |
| PC-05 | Processo P-Delta (escolha do processo) | Dados do Edifício, aba Modelo [1] | Liga a análise de 2ª ordem por P-Delta (PC-73); esforços de VAL-03/VAL-04 | — | A [1] |
| PC-06 | Botão de análise dinâmica | Dados do Edifício, aba Modelo [1] | Vento dinâmico e modos. Fora do escopo dos primeiros casos; registrar desligado | — | A [1] |
| PC-07 **[cal]** | Módulo de elasticidade usado no Pórtico ELU e no Pórtico ELS — nome a conferir no TQS V22 | A conferir | Fonte cita módulo tangente inicial no ELU e secante no ELS [2]. Rigidez de todo o pórtico escala com E: deslocamentos e γz | Cálculo de Eci e Ecs existe (`estructo/normas/materiais_6118.py`, 8.2.8; `Material.modulo`, `Material.agregado`); **não existe** escolha de qual E vai para cada análise | A [2]; conferir |

### 4.2 Pórtico espacial

| ID | Nome no TQS | Onde fica | Efeito esperado | Equiv. no Estructo | Certeza |
|---|---|---|---|---|---|
| PC-10 **[cal]** | OFFRIG (offset rígido nas ligações viga–pilar) | Pórtico-TQS, critérios gerais, aba Pilares [5][6] | Trechos rígidos em cada cruzamento viga–pilar: definem o vão teórico, reduzem momentos e flechas das vigas e aumentam a rigidez lateral | — (PLANEJAMENTO 6.2 prevê offsets) | A [5][6] |
| PC-11 **[cal]** | Flexibilização das ligações viga–pilar (molas nas extremidades das barras); parâmetros LEPMOL e REDMOL citados para o pórtico em fonte secundária | Pórtico-TQS, critérios gerais (subcaminho a conferir) [5][7] | Mola rotacional na ligação: reduz o engastamento da viga no pilar, aumenta momento positivo de viga, reduz momento em pilar esbelto, aumenta deslocamento lateral e γz. Valores padrão não encontrados | — | A [5][7] (conceito); B [8][9] (nomes no pórtico); **nomes no pórtico a conferir** |
| PC-12 **[cal]** | MULAXI (multiplicador da rigidez axial dos pilares) e opção de eliminar o MULAXI em carregamentos (nome exato a conferir) | Pórtico-TQS, critérios gerais, pilares [10]; arquivo de critérios do pórtico [4] | Multiplica a área axial dos pilares só nas cargas verticais, imitando a sequência construtiva; reduz recalques diferenciais entre pilares e os momentos que eles provocam nas vigas. Padrão citado: 3,0 [4] — a conferir (D-17 P1). Não vale para vento [11] — a conferir (D-17 P1). Ignorado com efeito incremental (PC-03) | — (PLANEJAMENTO 6.5: política explícita no Estructo) | A [4][11]; B [10] (aba e opção de eliminar) |
| PC-13 **[cal]** | Divisor de inércia à torção (vigas) e atributos por viga "Inércia à torção" / "Trabalha predominantemente à torção" | Critérios de grelha e pórtico (valor geral); Modelador Estrutural (por viga) [12][13] | Divide a constante de torção das barras de viga. Padrão citado 6,67 (≈15 % de J) — a conferir (D-17 P1); até a V10 o padrão era desprezar a torção [12] — a conferir (D-17 P1). Muda momentos de torção nas vigas, momentos em lajes e vigas de borda, e a distribuição entre vigas que se cruzam | Constante J calculada (`estructo/geometria/secoes.py`); **divisor não existe** | A [12][13] |
| PC-14 **[cal]** | Redutores de rigidez (não linearidade física) por tipo de elemento no Pórtico ELU; rigidez integral no ELS — nome do campo a conferir no TQS V22 | Critérios do pórtico (caminho a conferir) [2][3] | Fontes citam ELU: lajes 0,3, vigas 0,4, pilares 0,8 de EcIc; ELS: 1,0 [2][3]. Deslocamentos e γz no ELU; esforços de 1ª ordem por redistribuição de rigidez | CR4 (pilares 0,8), CR5 (vigas 0,4), CR6 (lajes 0,3), NBR 6118:2014 15.7.3. ELS integral: — | A [2][3]; conferir se a V22 usa 0,4 ou 0,5 para vigas (S) |
| PC-15 **[cal]** | Diafragma rígido no Modelo IV — nome a conferir no TQS V22 | A conferir | No VI a malha da laje faz o papel do diafragma e a simplificação deixa de ser necessária [3]; no IV a fonte sugere uma hipótese simplificadora (S). Distribuição do vento entre pórticos, torção do edifício | — (PLANEJAMENTO 6.2) | A [3] (VI); **S** (IV) |
| PC-16 **[cal]** | Pilar-parede discretizado | Pórtico-TQS (caminho a conferir) [7] | Pilar-parede representado por várias barras; com ele a flexibilização da ligação não é usada. Rigidez lateral e esforços em paredes | — (paredes fora da R1, PLANEJAMENTO P7) | A [7] |
| PC-17 **[cal]** | Ligação de pilar que nasce em viga (offset rígido ortogonal; ligação forçada) | Gerada pelo pórtico; comando de ligação forçada [14] | Caminho de carga em transições (CT-08) | — | A [14] |
| PC-18 **[cal]** | Multiplicador da viga de transição na análise incremental — nome exato a conferir | Critérios do efeito incremental [15] | Rigidez da viga de transição nas etapas; esforços em transições | — | A [15] (título da página) |

### 4.3 Grelha e lajes (Modelo IV; malha de laje do VI)

| ID | Nome no TQS | Onde fica | Efeito esperado | Equiv. no Estructo | Certeza |
|---|---|---|---|---|---|
| PC-20 **[cal]** | Espaçamento entre barras e origem da malha de barras de laje | Critérios de grelha, item malha [16] | Discretização: picos de cortante e torção junto a apoios, momentos máximos. Padrão não encontrado (comunidade cita 40 cm e exemplo com 20 cm, sem valor oficial) | — (PLANEJAMENTO 6.3) | A [16] (conceito); padrão **a conferir** |
| PC-21 **[cal]** | Distância mínima das barras ao contorno — nome exato a conferir | Critérios de grelha [16] | Posição das barras de borda em relação às vigas | — | A [16] |
| PC-22 **[cal]** | Divisor de inércia à torção das barras de laje | Critérios de lajes planas / grelha [16][18] | Padrão citado 6 (lajes); 100 nas nervuras [18]. Muito influente nos momentos fletores das lajes | — | A [18] |
| PC-23 **[cal]** | Apoio elástico independente; LEPMOL e REDMOL | Grelha-TQS, critérios gerais > Apoios > Apoio elástico independente [19] | Mola rotacional da viga sobre o pilar na grelha: LEPMOL multiplica a largura da barra para formar a seção que dá a mola; REDMOL divide a mola. Momentos negativos de vigas e lajes nos pilares. Padrões não encontrados | — | A [19] |
| PC-24 **[cal]** | Apoio de laje sobre pilar: geração de apoio elástico independente (lajes planas e nervuradas) e limite de profundidade de apoio das barras — nomes exatos a conferir | Critérios de lajes planas; critérios de lajes nervuradas [16][19] | Rigidez do apoio da laje no pilar sem viga; momentos negativos sobre pilares, punção | — (PLANEJAMENTO 6.3: apoio calibrável, sem engaste implícito) | A [16][19] |
| PC-25 **[cal]** | Plastificação de apoios (barras curtas com inércia reduzida), separada para apoio em vigas, capitéis e pilares internos; engastamentos parciais do Modelador viram plastificação | Critérios de grelha / lajes [19] | Redistribui momentos negativo → positivo nas lajes. Plastificar só sobre pilares pode deslocar o momento para barras vizinhas [16] | — | A [16][19] |
| PC-26 **[cal]** | Grelha não linear (critério próprio, desde a V15) | Critérios de grelha (caminho a conferir) [20] | Flechas e esforços com fissuração. Para os casos lineares de comparação, registrar o estado da opção | — | B [20] |
| PC-27 **[cal]** | Divisor de inércia à flexão (viga-faixa, nervuras) | Editar > Critérios > Critérios gerais > Vigas > Viga-faixa [18] | Seção T equivalente em nervuradas e vigas-faixa. Fora da R1 (só maciças), registrar se o caso tiver | — | A [18] |
| PC-28 **[cal]** | Transferência das cargas da grelha para o pórtico no Modelo IV — nome a conferir no TQS V22 | A conferir | Como as reações das lajes chegam às vigas do pórtico (cargas distribuídas ou concentradas, momentos). PLANEJAMENTO ANA-02: sem dupla carga | — | **S** |
| PC-29 **[cal]** | Modelo de lajes planas com pavimentos adjacentes (grelha do pavimento combinada com as dos pavimentos de cima e de baixo) — nome a conferir | Padrão do sistema para lajes planas/nervuradas [21] | Rigidez dos pilares vista pela laje; momentos sobre pilares em lajes sem vigas. Não se aplica quando o adjacente é só grelha de vigas | — | A [21] |

### 4.4 Vigas (dimensionamento e esforços usados)

| ID | Nome no TQS | Onde fica | Efeito esperado | Equiv. no Estructo | Certeza |
|---|---|---|---|---|---|
| PC-30 | Modelo de cálculo da força cortante (I ou II) e ângulo das bielas no Modelo II | Arquivo de critérios de vigas; vale para todas as vigas do projeto [22] | Armadura transversal requerida e verificação da biela (VAL-05). Uma fonte diz que o padrão é o Modelo I [23] | — (NBR 6118:2014 17.4.2) | A [22][23] |
| PC-31 | Origem dos esforços das vigas (pórtico, grelha ou viga contínua com apoios rotuláveis) — nome a conferir no TQS V22 | Critérios de vigas (a conferir) [24] | Os momentos que chegam ao dimensionamento. Fonte antiga descreve viga contínua sobre pórtico plano indeslocável [24] | — | A [24] (versão antiga); **a conferir** |
| PC-32 | Redistribuição de momentos / plastificação em vigas — nome a conferir no TQS V22 | A conferir | Momentos negativos nos apoios das vigas | — | **S** (nenhuma fonte encontrada) |
| PC-33 | Limite de flecha de vigas (verificação ELS) — nome a conferir | A conferir | Só verificação, não muda esforço | CR9 (vão/250, tabela 13.3) | **S** |

### 4.5 Pilares

| ID | Nome no TQS | Onde fica | Efeito esperado | Equiv. no Estructo | Certeza |
|---|---|---|---|---|---|
| PC-40 | Método da 2ª ordem local (pilar-padrão com curvatura aproximada; pilar-padrão com rigidez κ aproximada; outros) | Critérios de pilares (caminho a conferir) [25][26] | Momento de 2ª ordem local e armadura (VAL-05); exemplo da TQS mostra armaduras muito diferentes entre os dois métodos [26] | — (NBR 6118:2014 15.8.3) | A [25][26] |
| PC-41 | Imperfeição geométrica local e forma de obter o comprimento equivalente — nomes a conferir | Critérios de pilares [25] | Momento mínimo / de 1ª ordem com imperfeição; esbeltez | — | A [25] |
| PC-42 | Transferência dos esforços de 2ª ordem global para os pilares — nome a conferir no TQS V22 | Critérios do pórtico ou de pilares (a conferir) [10] | Se os esforços globais que chegam aos pilares já incluem γz/FAVt ou P-Delta; risco de dupla consideração (PLANEJAMENTO 6.5) | — | B [10] |

Redutor de rigidez de pilares (PC-14, CR4) e MULAXI (PC-12) também afetam pilares.

### 4.6 Fundações

| ID | Nome no TQS | Onde fica | Efeito esperado | Equiv. no Estructo | Certeza |
|---|---|---|---|---|---|
| PC-50 **[cal]** | Vinculação da base do pórtico: engaste ou molas da interação solo-estrutura (SISEs: coeficientes CRV e CRH, dois pórticos com molas mínimas e máximas, multiplicador "Fator PE") | Dados do Edifício, aba Modelo (botão) [1]; critérios do SISEs [27][28] | Com molas: redistribuição das normais nos pilares, deslocamentos e γz maiores. Que a base é engastada quando o SISEs está desligado é **suposição** | — (CT-15) | A [27][28]; base engastada: **S** |
| PC-51 | Combinação e natureza (característica ou de cálculo) das cargas na planta de cargas da fundação — nome a conferir | Planta de cargas (reações) na fundação [29] | Reações na fundação comparadas (VAL-03) | — | A [29] (existência); conteúdo **a conferir** |
| PC-52 | Redução das cargas variáveis em pilares e fundações (NBR 6120) — nome a conferir no TQS V22 | A conferir | Normais nos pilares inferiores e reações | `ReducaoSobrecarga` (desativada por padrão, D-12) | **S** (não encontrado em fonte pública) |

### 4.7 Vento

| ID | Nome no TQS | Onde fica | Efeito esperado | Equiv. no Estructo | Certeza |
|---|---|---|---|---|---|
| PC-60 | Velocidade básica V0, fatores S1, S2 (categoria I–V e classe A–C), S3 e coeficiente de arrasto (C.A.) por sentido do vento; C.A. calculado automaticamente ou informado | Pórtico-TQS, critérios gerais, Vento [30][31] | Forças de vento por pavimento (VAL-02) e tudo que depende delas | `Vento` e `DirecaoVento` (`v0`, `caso_s1`/`s1`, `categoria`, `classe`, `grupo_s3`, `ca`, `largura`); `estructo/cargas/vento.py` | A [30][31] |
| PC-61 | Sentidos (ângulos) dos casos de vento e convenção de ângulo — nome a conferir | Critérios de vento [31] | Sinal e direção das forças; exemplos públicos usam 0°, 90°, 180°, 270° [32] | `DirecaoVento.angulo` (convenção a confirmar, D-11 item 5) | A [32] (exemplo); convenção **S** |
| PC-62 | Edição da NBR 6123 usada pela V22 | A conferir | PLANEJAMENTO 6.4 registra inconsistência na página do TQS (2023/2024) | `Vento` segue a 1988 (D-10) | **a conferir** (D-10) |
| PC-63 | Cota/altura da faixa de cada pavimento e ponto onde se calcula q — nome a conferir | A conferir | Diferença sistemática nas forças por andar (D-11 item 3: Estructo usa q no topo da faixa) | `estructo/cargas/vento.py` (hipótese D-11) | **S** |
| PC-64 | Casos de vento na planta de formas (forças manuais) | Modelador Estrutural [31] | Casos de vento impostos à mão substituem o cálculo | — | A [31] |
| PC-65 | Desaprumo global: quando o desaprumo supera o vento, o sistema ajusta um C.A. para igualar — nome exato a conferir | Ações / critérios de vento [30][33] | O "vento" da listagem pode ser na verdade desaprumo; comparar com o vento do Estructo daria diferença falsa | — (NBR 6118:2014 11.3.3.4.1) | A [30][33] |

### 4.8 Estabilidade global, γz e P-Δ

| ID | Nome no TQS | Onde fica | Efeito esperado | Equiv. no Estructo | Certeza |
|---|---|---|---|---|---|
| PC-70 | Limite do GamaZ para classificar nós fixos | Critérios gerais, Estabilidade global [34] | Classificação nós fixos/móveis; não muda o valor do γz | CR7 (1,1; NBR 6118:2014 15.5.3) | A [34] |
| PC-71 | FAVt (coeficiente da TQS que amplifica só o vento) e ponderação da carga vertical usada nele | Relatório de estabilidade; ponderação nos critérios (caminho a conferir) [35][36][37] | FAVt coincide com γz só em edifício simétrico [36] — a conferir (D-17 P8). **Proposta: comparar γz do Estructo com o γz do TQS, nunca com o FAVt** — a conferir (D-17 P8). Ponderação da carga vertical muda os dois (exemplo com 0,5 e 0,75) [35] | γz: — (PLANEJAMENTO 6.5); FAVt: — | A [35][36][37] |
| PC-72 | RM2M1 (indicador do P-Delta, análogo ao γz) | Relatório do P-Delta [35][37] | Indicador de 2ª ordem pelo P-Delta | — | A [35][37] |
| PC-73 | P-Delta: convergência (número máximo de iterações, tolerância relativa) e "Análise em dois passos" | Pórtico-TQS, critérios gerais, P-Delta [34] | Esforços de 2ª ordem e convergência; o dois passos aplica antes a carga vertical (com MULAXI) e depois a horizontal [11] | — | A [11][34] |
| PC-74 | Carregamento vertical considerado no momento de 2ª ordem — nome exato a conferir | Critérios de estabilidade [38] | Parcela das cargas verticais (permanente, variável) que entra em ΔM no γz/P-Delta | — | A [38] (título) |
| PC-75 | Pórtico NLFG (não linear físico e geométrico) | Pórtico-TQS [39] | Verificação final com armaduras; não disponível no Modelo VI [4]. Fora do escopo dos primeiros casos: registrar se foi usado | — | A [4][39] |

### 4.9 Efeito incremental e MULAXI

| ID | Nome no TQS | Onde fica | Efeito esperado | Equiv. no Estructo | Certeza |
|---|---|---|---|---|---|
| PC-12 | MULAXI | ver 4.2 | ver 4.2 | ver 4.2 | ver 4.2 |
| PC-03 | Opção de análise com efeito incremental | ver 4.1 | ver 4.1 | ver 4.1 | ver 4.1 |
| PC-80 | Critérios do efeito incremental (etapas, multiplicadores) | Pórtico-TQS > Editar > Critérios > Efeito incremental [4] | Esforços sob carga vertical por etapa; vigas de transição (PC-18) | — (PLANEJAMENTO 6.5) | A [4] |

A documentação pública compara três situações: sem MULAXI, MULAXI padrão (3,0, a conferir,
D-17 P1) e efeito incremental [4]. Os calibradores devem repetir essa tríade (seção 5).

### 4.10 Combinações e ponderadores

| ID | Nome no TQS | Onde fica | Efeito esperado | Equiv. no Estructo | Certeza |
|---|---|---|---|---|---|
| PC-90 | Casos e combinações de carregamentos (pórtico e grelha); valores de γf2 e gerador automático de combinações ELU/ELS | Pórtico-TQS > Critérios > Casos/Combinações; recomendado definir nos Dados do Edifício [40][41] | Quais combinações existem e com que fatores (VAL-02/03) | CR3 (γf 1,4); combinações: — (PLANEJAMENTO 6.4) | A [40][41] |
| PC-91 | Ponderadores das combinações ELU **divididos por 1,4** na grelha e no pórtico (existência e alcance da divisão: a conferir, D-17 P2) — nome do critério a conferir | Critérios de combinações [40] | **Crítico para a extração** (a conferir, D-17 P2): esforços de combinação ELU listados podem estar divididos por γf. O comparador precisa saber se o número lido é característico-equivalente ou de cálculo (PLANEJAMENTO 6.4: evitar dupla majoração) | — | A [40] |
| PC-92 | Edição das regras de combinações (combinações personalizadas) | Ferramenta de edição das regras de combinações [41] | Combinações fora da geração automática | — | A [41] |
| PC-93 | γc e γs usados no dimensionamento — nomes a conferir | Critérios de vigas, pilares e lajes (a conferir) | Armaduras (VAL-05) | CR1 (1,4), CR2 (1,15) | **S** (local) |

### 4.11 O que não afeta resultados (registrar só para rastreio)

- Manter arquivos para reanálise estrutural (critérios gerais, Modelo VI) [4]: só arquivos, não
  muda números (A).

## 5. Ordem sugerida para os calibradores CT-C (alimenta o E.8)

Proposta, a aprovar no E.8. Cada par varia um só PC; os valores "padrão" são os **lidos na V22**,
não os desta tabela.

| CT-C | Varia | Situações | Grandezas principais |
|---|---|---|---|
| CT-C1 | PC-10 e PC-11 (um de cada vez) | trecho rígido ligado × desligado; flexibilização ligada × desligada | momentos de viga na face e no eixo, momentos em pilar, deslocamento lateral |
| CT-C2 | PC-12 | MULAXI padrão × 1,0 (e, só no VI, × efeito incremental, PC-03) | normais de pilares, momentos de viga sob carga vertical |
| CT-C3 | PC-13 / PC-22 | divisor de torção padrão × sem redução × torção desprezada (valor alto) | torção em vigas, momentos em lajes |
| CT-C4 | PC-23 / PC-24 / PC-25 | opções de apoio de laje sobre pilar; plastificação ligada × desligada | momentos negativos sobre pilares, reações |
| CT-C5 | PC-14 / PC-02 / PC-07 | Pórtico ELU × ELS; redutores padrão × 1,0 | deslocamentos, γz |

Antes de qualquer CT-C: fixar e registrar PC-90/PC-91 (combinações e divisão por 1,4) e PC-50
(base), porque mudam a leitura de todos os números.

## 6. Pendências e limitações

- **Conferência na V22** de cada nome, caminho e valor padrão (D-17). Até lá, só o grau A/B/S vale.
- Domínios `docs.tqs.com.br`, `www.tqs.com.br` e `dl.tqs.com.br` bloqueados no ambiente do agente:
  as fontes A foram lidas só pelo resumo do buscador. As fontes B também: nenhuma foi aberta
  ([20] está em dl.tqs.com.br; repositorio.ifg.edu.br, do [10], respondeu 403; [8], [9] e [17] não
  foram baixadas). Se a rede for liberada, reabrir cada URL (A e B) e rebaixar ou confirmar o grau.
- Fonte dos valores na conferência: tela de critérios ou relatório textual que o TQS emitir. Não
  abrir arquivo de critérios do TQS fora do TQS (CLAUDE.md: não decifrar formato proprietário).
- Valores padrão não encontrados: LEPMOL, REDMOL, espaçamento da malha, plastificação, tolerâncias
  do P-Delta, ponderação do FAVt.
- Nenhum equivalente novo foi criado no código: os "—" viram itens do ROADMAP quando a análise
  própria (R3) chegar, cada um com teste e oráculo.

## 7. Fontes (públicas, consultadas em 05/11/2026)

Grau A (TQS; nenhuma página aberta, conteúdo visto só pelo resumo do buscador):

1. Análise Estrutural — https://docs.tqs.com.br/Docs/Details?id=707101606&language=pt-BR
2. Pórtico ELU X Pórtico ELS — https://docs.tqs.com.br/Docs/Details?id=1445468166&language=pt-br
3. Pórtico Espacial — https://docs.tqs.com.br/Docs/Details?id=3150&language=pt-BR
4. Efeito Incremental — https://docs.tqs.com.br/Docs/Details?id=3154&language=pt-BR
5. Pórtico Espacial (ligação viga–pilar, OFFRIG) — https://docs.tqs.com.br/Docs/PrintAllReport/3150?language=pt-BR
6. Análise Estrutural (offsets e ligações semirrígidas) — https://docs.tqs.com.br/Docs/PrintAllReport/707101606?language=pt-BR
7. Pilar-Parede Discretizado — https://docs.tqs.com.br/Docs/Details?id=3152&language=pt-br
11. Nova análise P-Delta (V13) — https://www.tqs.com.br/v13/p-delta.htm ; P-Delta com consideração de rigidez axial — https://www.tqs.com.br/v13/Pdf/PdeltaTQS.pdf
12. Divisor de Inércia à Torção — https://docs.tqs.com.br/Docs/Details?id=3688&language=pt-br
13. Torção em vigas — https://docs.tqs.com.br/Docs/Details?id=3693&language=pt-BR ; A torção nos modelos de grelha e pórtico espacial — https://docs.tqs.com.br/Docs/Details?id=3361&language=pt-BR
14. Pilares que nascem em cruzamento de vigas — https://docs.tqs.com.br/Docs/Details?id=3691&language=pt-BR
15. Multiplicador da Viga de Transição na Análise Incremental — https://docs.tqs.com.br/Docs/Details?id=814373237&language=PT-BR
16. Lajes — https://docs.tqs.com.br/Docs/Details?id=3779&language=pt-br
18. Vigas (divisores de inércia) — https://docs.tqs.com.br/Docs/Details?id=3778&language=pt-BR
19. Grelha — https://docs.tqs.com.br/Docs/Details?id=3149&language=pt-br
21. Modelo de grelha (pavimentos adjacentes) — https://docs.tqs.com.br/Docs/PrintAllReport/3802
22. Sistema TQS-Vigas e a NBR 6118:2003 (Parte II) — https://docs.tqs.com.br/Docs/Details?id=3587&language=pt-BR
23. Vigas (visão geral) — https://docs.tqs.com.br/Docs/Details?id=3741&language=pt-BR
24. Esforços Solicitantes - Vigas — https://docs.tqs.com.br/Docs/Details?id=3759&language=pt-br
25. Dimensionamento de pilares (Comunidade TQS) — https://docs.tqs.com.br/Docs/PrintAllReport/3559?language=pt-BR
26. NBR 6118:2003 - Mais sobre o dimensionamento de pilares — https://docs.tqs.com.br/Docs/PrintAllReport/3335?language=pt-BR
27. SISEs (critérios) — https://docs.tqs.com.br/Docs/PrintAllReport/3451
28. SISEs (critérios, parte 2) — https://docs.tqs.com.br/Docs/PrintAllReport/3459
29. Planta de Cargas (Reações) na Fundação — https://docs.tqs.com.br/Docs/Details?id=2105498237&language=pt-BR
30. Ações — https://docs.tqs.com.br/Docs/PrintAllReport/2144750538?language=pt-BR
31. Vento (critérios; casos de vento na planta de formas) — https://docs.tqs.com.br/Docs/Details?id=2144750538&language=pt-BR ; Vento ASCE 7-16 (caminho Critérios Gerais > Vento) — https://docs.tqs.com.br/Docs/Details?id=598334454&language=pt-BR
32. Residência Concreto AG (exemplo) — https://docs.tqs.com.br/Docs/Details?id=1484720467&language=pt-br
33. Desaprumo Global x Casos de Vento — https://docs.tqs.com.br/Docs/Details?id=3659&language=pt-BR
34. Estabilidade Global e 2ª Ordem — https://docs.tqs.com.br/Docs/Details?id=3155&language=pt-br
35. Comparação dos Coeficientes FAVt (GamaZ) e RM2M1 (P-Delta) — https://docs.tqs.com.br/Docs/Details?id=3367&language=pt-BR
36. Efeitos de 2ª ordem em edifícios de poucos pavimentos — https://docs.tqs.com.br/Docs/Details?id=3366&language=pt-BR
37. GamaZ - FAVT — https://docs.tqs.com.br/Docs/Details?id=3368&language=pt-br ; Em que casos não se deve aplicar o Gamaz? — https://docs.tqs.com.br/Docs/Details?id=3300&language=pt-br
38. Carregamento vertical para momento de 2a ordem — https://docs.tqs.com.br/Docs/Details?id=530550308&language=pt-BR
39. Pórtico NLFG — https://docs.tqs.com.br/Docs/Details?id=3746&language=pt-br
40. Combinações ELU — https://docs.tqs.com.br/Docs/Details?id=3148&language=pt-BR
41. Critérios (casos e combinações) — https://docs.tqs.com.br/Docs/Details?id=3226&language=pt-br

Grau B (secundárias; nenhuma aberta, conteúdo visto só pelo resumo do buscador; [20] em domínio bloqueado, [10] com resposta 403):

8. Estabilidade global de sistemas estruturais considerando ligações viga–parede (Rev. IBRACON de Estruturas e Materiais) — https://www.scielo.br/j/riem/a/zkJHP97znR4Hqf5wp4WQrWS/?lang=pt
9. Franco, G. TCC UFMG, flexibilização da ligação entre vigas e pilares-parede (TQS × SAP2000) — https://repositorio.ufmg.br/bitstream/1843/51809/1/TCC_Gabriel%20_Franco_2020674550.pdf
10. Bueno, I. K. S. TCC IFG, critérios de pórtico espacial do TQS (tabela de critérios de pilares com MULAXI; flexibilização; transferência de esforços de 2ª ordem) — https://repositorio.ifg.edu.br/bitstream/prefix/806/1/tcc_Isadora%20Karolyne%20Silva%20Bueno.pdf
17. TCC IFPI, Modelos IV e VI do CAD/TQS — https://bia.ifpi.edu.br/jspui/bitstream/123456789/5268/5/2026_TCC_epnfilho%20%283%29.pdf
20. TQS News nº 49 (V22; grelha não linear desde a V15) — https://dl.tqs.com.br/tqs-news/JornalTQS_49.pdf ; TQS News nº 32 (pórticos ELU/ELS) — https://dl.tqs.com.br/tqs-news/JornalTQS32_EspacoVirtual.pdf

Também consultados, sem uso direto: Corrêa, G. L. F., dissertação USP sobre encurtamento de
pilares (https://teses.usp.br/teses/disponiveis/3/3144/tde-12092019-132403/publico/GustavoLichtFortesCorr19.pdf);
SSBEP 2024, MULAXI 3 e 10 × análise global (https://lume.ufrgs.br/bitstream/handle/10183/283157/001216618.pdf).
Busca por artigos do CONTECC sobre o tema não trouxe resultado relevante.
