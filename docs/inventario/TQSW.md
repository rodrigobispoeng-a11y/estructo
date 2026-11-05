# Inventário da instalação do TQS V22 (`C:\TQSW`)

**05/11/2026 • Leitura só de arquivos de texto, sem alterar nada e sem decifrar formato binário**

O Eng. Rodrigo pediu para explorar a instalação do TQS em busca do que serve ao Estructo. Este
arquivo diz **o que existe, onde está e como aproveitar**. Os arquivos do TQS não entram neste
repositório (são do fornecedor); cópias dos arquivos de texto lidos ficam em
`/mnt/project-files/estructo/privado/TQSW-SUPORTE/`, para consulta dos agentes.

Regra seguida (CLAUDE.md): só arquivos de texto com formato descrito no próprio cabeçalho, DXF e
documentação. Arquivos `.DWG`, `.BIN`, `.TQS`, `.FDB` e os `.DAT` binários não foram abertos.

## 1. Estrutura

| Pasta | Conteúdo | Interesse |
|---|---|---|
| `EXEC` | ~950 executáveis e DLLs | Nenhum (binários) |
| `SUPORTE` | Arquivos de configuração por sistema (NGE, FORMAS, LAJES, VIGAS, PILAR, FUNDAC, ESCADAS, DP, NORMAS, SISE, PREFAB, ALVEST...), ~2.000 arquivos | **Alto**: critérios padrão, normas, unidades, desenho |
| `SUPORTE\NGE\HTMLS` | ~760 páginas de ajuda dos critérios | Médio: explicação de cada critério |
| `SUPORTE\NGE\DWGSAMPLES` | Os DWGs de que vieram os DXFs de exemplo já estudados | Já usado (`docs/desenho/`) |
| `USUARIO\TESTE` | Edifícios de exemplo do TQS (`.TQS`) e arquivos de arquitetura | **Alto**: casos de validação prontos |

## 2. O que aproveitar, por tema

### 2.1 Perfis de norma (`SUPORTE\NORMAS`)

Há um arquivo por norma (NBR-6118-2003, **NBR-6118-2014**, **NBR-6118-2023**, ACI-318, CIRSOC, NB1-78,
NBR-15421 sismo, Portugal, Peru). Cada um é um conjunto de **valores padrão de critérios** agrupados
por sistema (pórtico, combinações, formas, lajes, pilares, vigas, blocos, sapatas, armação,
protensão), no formato `[PREFIXO_GRUPO,Nome]` + `PREFIXO_CHAVE,Descrição=valor`. Quando o edifício é
salvo, os valores vão para os arquivos de critério do sistema.

Isso é exatamente o **perfil normativo** do PLANEJAMENTO 19.1A e da tela C.7. Comparando os
arquivos 2014 e 2023 do TQS, o que muda é: norma de vento, punção, ancoragem em lajes, norma de
pilares, armadura de suspensão em vigas, dimensões mínimas de sapata (60→80 cm e 20→40 cm) e os
ponderadores da protensão (0,9/1,1 → 0,9/1,2). Esses itens entram como candidatos no E.4 (delta
6118 2014 → 2023 com a emenda de 2026), a conferir no texto da norma.

Observação: a instalação traz NBR 6118:**2023**, que é a edição vigente; a 2026 é emenda
(DUVIDAS D-10, resolvida).

### 2.2 Árvore de critérios (`SUPORTE\NGE\NGERCRIT.DAT`)

Define a árvore do gerenciador de critérios do TQS: 193 nós em quatro ramos (Critérios gerais;
Ações; Análise estrutural; Dimensionamento, detalhamento e desenho), cada nó apontando para o
arquivo de critério que o guarda. Serve de **lista de conferência** para a Central de critérios do
ADR-0003 (nenhum grupo do TQS fica sem lugar) e para o mapa de parâmetros do E.6.

### 2.3 Unidades (`SUPORTE\NGE\UNIDADESX.DAT`, `UNIDPROJX-*.DAT`)

`UNIDADESX` define categorias de grandeza (comprimento, área, força, momento, tensão...) e o fator
de cada unidade. `UNIDPROJX` diz, para cada dado do programa, unidade de apresentação e casas
decimais mínimas e máximas, com perfis prontos (`TQS`, `SIU` internacional, `IMP` imperial).
O padrão TQS mostra geometria em cm, força em tf, momento em tf·m, peso específico em tf/m³.
É a referência direta para o perfil "TQS" das unidades de apresentação (ADR-0001, D.1) e para o
arquivo de cargas, cujas unidades citam o `UNIDADESX`.

### 2.4 Desenho de armação (`SUPORTE\NGE\DESARM.DAT`, `DESCOT.DAT`, `PILAR\DESPIL.DAT`, `DP\PARTELAS.DAT`)

Confirmam e completam `docs/desenho/PADRAO-DESENHO-ARMACAO.md`:
- Níveis do desenho de armação: 220 linhas de ferro, 221 cotagem, 222 título, 202 multiplicador,
  223 tabela de ferros variáveis, 224 ferros em corte, 226 corte A-A, 217 círculo da posição,
  219 tabela de quantitativos. Pilares: 222 título, 206 escala e pé-direito, 213 piso, 221
  identificação de ferros. Telas: 226, 227, 232, 200.
- Alturas: texto de ferros 0,20 cm de papel, título 0,80 cm (vigas) e 0,40 cm (pilares),
  multiplicador 0,40 cm.
- Caractere de posição `N`, prefixo `C=` do comprimento, barra da usina 1.200 cm.
- Tabela de bitolas com massa linear (kg/km) e tipo de aço por bitola; aços 25, 50A, 50B, 60B.
- **Perda de 7,5% no peso da tabela** como padrão de instalação (responde em parte a D-06: o
  exemplo estudado usava outra configuração).
- Opção de exportar comprimentos de corte e dobra em **BVBS** (formato de máquinas de corte e
  dobra): vale entrar como formato de saída no PLANEJAMENTO 13.6.
- Raios de dobra e ganchos por bitola, critérios de pata de estribo (45° ou 90°), alternância de
  barras positivas e negativas, formato da chamada de faixa de distribuição (quais campos aparecem,
  quebra de linha, seta ou círculo).

### 2.5 Cores e penas (`*.COR`, `NGE\PLOTDES.DAT`, `NGE\PLANTAS.DAT`, `NGE\TABPLT.rar`)

Os `.COR` são tabelas `nível,cor,...` por tipo de desenho (armação, vigas, pilares, lajes, formas,
cargas). `PLOTDES.DAT` define os estilos de linha (os quatro tracejados já vistos) e as fontes.
`PLANTAS.DAT` define formatos de folha (A1 = 84,1 × 59,4 com tabela e moldura; formatos
estendidos A0) e espaçamentos por tipo de desenho. É daqui que sai a conversão nível → pena da
prancha (DUVIDAS D-05): o remapeamento 2xx → 1..14 deve estar nas tabelas de plotagem
(`TABPLT.rar`, ainda não aberto).

### 2.6 Formas (`SUPORTE\FORMAS\DESFOR.DAT`, `PARFOR.DAT`)

Níveis e alturas de texto da planta de formas (contornos de viga, pilar que nasce/continua/morre,
hachuras, títulos, dimensões, eixos, cortes) e preferências de cotagem. Referência para a planta
de formas (PLANEJAMENTO 13.4) e para a tabela `LAYERST-formas`.

### 2.7 Ações e combinações (`SUPORTE\FORMAS\CASSIM.DAT`, `COMB*.DAT`, `NGE\CONHECAO`)

`CASSIM.DAT` lista os casos de carregamento padrão (19), cada um com natureza (permanente,
acidental, vento, temperatura, sismo, retração...), γf desfavorável e favorável, ψ0, ψ1, ψ2 e a que
modelo se aplica. `COMBPOR.DAT` e `COMBGRE.DAT` definem os grupos de combinação (ELU1, ELU2, ELS,
quase permanente, frequente...) e as regras de cada combinação. Há versões ACI. São a melhor
referência para o modelo de casos e combinações do Estructo (PLANEJAMENTO 6.4) e para o oráculo de
paridade de combinações com o TQS (E.5/E.6).

### 2.8 Outros catálogos úteis

| Arquivo | Conteúdo | Uso no Estructo |
|---|---|---|
| `NGE\CONCRETO.DAT` | Classes C15 a C90 e coeficientes padrão | Conferir a biblioteca de materiais (C.4) |
| `FORMAS\MATERIAIS\MATERIAIS.DAT` | Materiais não padrão do modelador | Formato de material genérico |
| `FORMAS\SECOES\*.DAT` | Perfis metálicos CS, CVS, VS, Arcelor, Gerdau | Fora do escopo inicial |
| `FORMAS\TABSFIRE.DAT` | Dimensões mínimas para TRRF (lajes, vigas, pilares) | Verificação de incêndio (C.6, ENT-10) |
| `FORMAS\SISMO\ESPECTRO.DAT` | Espectros de resposta | Sismo, futuro |
| `FORMAS\TREMTIPO\NBR-7188-2024.DAT` | Trens-tipo | Fora do escopo |
| `LAJES\VPROCRT.DAT` | Cordoalhas CP190/CP210 com área e tensões | Protensão (R4) |
| `NGE\CLASSEDIF.DAT` | Classificação de edifícios por uso | Cadastro do edifício (ENT-02) e índices de consumo |
| `NGE\NMCARQ.DAT` | Máscaras de nome de desenho (código do projeto, pavimento...) | Padrão de nome das pranchas |
| `NGE\PDFPAR.DAT` | Ajustes de fontes na saída PDF | Referência para o PDF vetorial |
| `NGE\HELPEAG.TXT` | Atalhos do editor gráfico (F1 a F12) | Mapa de atalhos para quem vem do TQS (B.4) |
| `NGE\HTMLS\*.HTM` | Ajuda de cada critério | Texto de apoio do "Por quê?" (7.3), sem copiar |

### 2.9 Edifícios de exemplo (`USUARIO\TESTE`)

Cerca de 30 edifícios de exemplo do TQS em `.TQS` (arquivo de transporte do TQS): por exemplo
`Pratico_Pronto`, `MODPLA`, `MODEPP`, `ModTela`, `INSERT_VIGAS`, `PROJ-EPP`, pré-moldado,
protendido e alvenaria, mais exemplos de fundação (`.IEF`) e modelos Revit (`.rvt`, `.rte`).
Não foram abertos. São candidatos a **casos de validação**: o Eng. Rodrigo restaura no TQS V22,
processa e exporta as listagens; o resultado vai para o repositório privado `estructo-baselines`
(E.8, E.9). Por serem exemplos públicos do fornecedor, evitam usar projeto de cliente.

## 3. Decisões e próximos passos

- Nada da instalação entra no repositório público; o Estructo traz importadores e testes com
  arquivos sintéticos (mesma regra do `LAYERST` e da tabela de cargas).
- Entram no ROADMAP: perfil de norma do TQS como referência da tela C.7 e do E.4; perfil de unidades
  "TQS"; casos e combinações padrão; BVBS como formato de saída; edifícios de exemplo como casos.
- Abrir `NGE\TABPLT.rar` para fechar a D-05 quando for preciso (é um arquivo compactado, não um
  formato proprietário).
