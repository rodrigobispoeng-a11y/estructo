# Protocolo de validação contra o TQS

Item E.5 do ROADMAP. Base: PLANEJAMENTO 6.1, 10 (licenças e repositório público), 19.1, 19.1A,
19.2, 19.3 e 19.4. Esquema do manifesto em código: `estructo/validacao/manifesto.py`.

Estado: **proposta** (05/11/2026). Pontos que o PLANEJAMENTO não define e foram resolvidos por
hipótese conservadora estão na `docs/DUVIDAS.md`, D-15, e marcados aqui com "(D-15)".

## 1. Objetivo

O TQS é a referência absoluta de análise e dimensionamento (19.1). Este protocolo diz como um caso
de comparação (CT-xx ou calibrador CT-Cx) nasce, é executado no TQS, extraído, guardado, conferido
e comparado, de modo que qualquer pessoa com acesso ao repositório privado consiga repetir a
comparação e chegar ao mesmo resultado. Paridade nunca é presumida: só existe quando declarada nos
termos da seção 7.

## 2. Quem faz e quem aprova

| Etapa | Quem faz | Quem aprova | Registro |
|---|---|---|---|
| Roteiro do caso (E.8) | Agente | Eng. Rodrigo (ponto de validação) | `docs/validacao/casos/<CT-xx>.md` (público) |
| Mapa de critérios e parâmetros de calibração (E.6) | Agente | Eng. Rodrigo | `docs/validacao/parametros-calibracao.md` |
| Tolerâncias por grandeza (E.7) | Agente propõe | **Eng. Rodrigo, antes do primeiro caso comparativo** | `docs/validacao/TOLERANCIAS.md` |
| Modelagem e execução no TQS | **Eng. Rodrigo** (ambiente licenciado) | — | manifesto: `executado` |
| Extração (extratores do E.9) | Agente, a partir dos arquivos entregues | — | arquivos de extração com hash |
| Conferência da baseline extraída | **Eng. Rodrigo** | Eng. Rodrigo | manifesto: `conferido` |
| Execução do Estructo e relatório de comparação | Agente | Revisor independente (agente `revisor`) | relatório |
| Aceite do caso | **Eng. Rodrigo** | Eng. Rodrigo | manifesto: `aceito` |
| Aceite do gate (G04, G07...) | **Eng. Rodrigo** | Eng. Rodrigo | ROADMAP / PROGRESSO |
| Qualquer mudança de oráculo, tolerância, baseline ou critério já aprovado | Agente propõe | Eng. Rodrigo | DUVIDAS / PROGRESSO, histórico preservado |

Os agentes **não** executam o TQS, **não** conferem baseline e **não** aceitam caso nem gate (CLAUDE.md,
pontos de validação humana). O código só confere que os campos `conferido.por` e `aceito.por` estão
preenchidos; quem pode preenchê-los é o Eng. Rodrigo (D-15).

## 3. Versão do TQS

| Versão | Papel | Observação |
|---|---|---|
| V22 (plena) | **principal** ou complementar | Baseline principal de aceite (PLANEJAMENTO 20.2, D-06) |
| V23 (estudante) | só complementar | Conferência cruzada e diferenças entre versões; nunca única evidência de um gate |
| V25 (com Python) | só complementar, **até a P13** (D-15) | Se for de uso contínuo, passa a candidata a principal (D-06 em revisão). Mudar exige aprovação do Eng. Rodrigo e alteração de `PAPEIS_POR_VERSAO` |

- Todo manifesto registra a **versão e o build** exatos do TQS (como o TQS os informa na tela "sobre"
  ou equivalente) e os **módulos** usados na execução.
- Versão ou build novo **não substitui** baseline: cria nova família, comparada com a anterior (19.2).
- As três versões implementam a **NBR 6118:2014** (P13). O campo `norma_tqs` só aceita esse valor;
  se um dia houver versão do TQS com outra edição, o esquema muda por decisão aprovada.

## 4. Perfil de norma

Regra da 19.1A, aplicada pelo esquema:

- A **paridade com o TQS é provada no perfil "NBR 6118:2014 (só validação)"** do Estructo. O perfil
  2014 implementa só os dispositivos que mudaram entre as edições (lista do E.4).
- Com o Estructo no perfil 2026, o manifesto só aceita grandezas dos níveis **VAL-01 a VAL-03**
  (geometria, ações, solver), que são independentes da edição. VAL-00 e VAL-04 em diante no perfil
  2026 são recusados pela validação.
- O perfil 2026 é validado por oráculos independentes (cálculo manual, exemplos resolvidos) e pelos
  casos "delta 2014→2026", que não são casos TQS e não usam este manifesto.

## 5. Repositório público e repositório privado

| Vai para o **público** (`estructo`) | Fica no **privado** (`estructo-baselines`) |
|---|---|
| Este protocolo, roteiros dos casos (descrição do que modelar), mapa de parâmetros, tolerâncias aprovadas | Modelos do TQS (pastas do edifício), listagens, DXF, saídas do Python da V25, capturas de tela |
| Código: esquema do manifesto, extratores, comparador | Arquivos de extração (valores) e a transcrição conferida |
| Testes com manifestos e listagens **fictícios/sintéticos** no mesmo formato | **Os manifestos reais** (D-15): trazem build, módulos e valores de critérios transcritos do TQS |
| Relatórios de comparação **sem as listagens brutas** e sem valores em massa do TQS, depois da revisão do EULA (PLANEJAMENTO 10) | Entrada e resultado do Estructo de cada execução, relatórios completos |
| — | Edifício-exemplo do CT-17, projetos do escritório (CT-17b anonimizado), `LAYERST.DAT` |

Antes de qualquer commit no público: nenhum arquivo do TQS, nenhum caminho de máquina do usuário,
nenhum nome de cliente. Publicar comparação nominal com o TQS depende da revisão do EULA.

## 6. Ciclo de um caso

Estados do manifesto: `rascunho` → `executado` → `conferido` → `aceito`, **um passo por vez, sem
volta** (D-15). Correção depois de `executado` é **nova revisão** do caso (`r02`, `r03`...), porque
baselines são imutáveis (19.2); a revisão anterior fica no histórico.

### 6.1 Preparação (manifesto `rascunho`)
1. O roteiro público do caso (E.8) diz o que modelar: geometria, materiais, ações, combinações,
   modelo IV/VI, e quais grandezas comparar, em que nível VAL e em que posição.
2. Os critérios do TQS que afetam as grandezas e os **parâmetros de calibração** (6.1: flexibilização
   viga–pilar, MULAXI, divisor de torção, redutores ELU/ELS, largura e espaçamento das barras de
   grelha, apoio de laje sobre pilar, trechos rígidos) vêm do mapa do E.6. Cada um é registrado com
   nome no TQS, valor **como lido no TQS** (texto, sem conversão), onde é editado e o equivalente no
   Estructo. Nos calibradores CT-C, só um parâmetro varia por caso (19.4).
3. O manifesto declara se o modelo é **compatibilizado** com o do Estructo ou se é **comparação de
   idealizações** (19.1). Parâmetro TQS indisponível vira **limitação**, com a marca "afeta a
   conclusão" quando for o caso.
4. Cada grandeza recebe nível VAL, grandeza física e unidade (validadas contra `estructo.unidades`),
   e, quando o E.7 estiver aprovado, a **referência** da tolerância (`TOL-...`). O manifesto não tem
   campo para valor de tolerância nem para valor de baseline.
5. As tolerâncias do E.7 precisam estar aprovadas **antes do primeiro caso comparativo** (19.2).

### 6.2 Execução no TQS (manifesto `executado`)
1. O Eng. Rodrigo modela e processa o caso no ambiente licenciado, na versão e no papel declarados.
2. Saídas só por **formatos documentados**: listagens texto, DXF, Python oficial da V25 e
   relatórios. Nada de decifrar arquivo proprietário. Capturas de tela apoiam a inspeção mas não
   são fonte de valores (o esquema recusa `captura` como fonte de grandeza).
3. Anotar versão e build, módulos usados e qualquer opção que não esteja no roteiro.
4. Entregar a pasta do modelo e as saídas como saíram do TQS, sem editar.

### 6.3 Extração
1. Os extratores do Estructo (E.9, `estructo/tqs/`) leem as listagens e gravam os valores num
   arquivo de extração (tipo `extração`). Os extratores são testados no público com listagens
   sintéticas no mesmo formato e, no privado, com listagens reais anonimizadas (19.1).
2. Valor que não sai por extrator vem por **transcrição conferida** (tipo próprio), nunca de captura.
3. A extração registra a unidade em que o TQS imprime cada valor; a conversão para as unidades
   internas (ADR-0001) acontece no comparador, na borda, com teste dimensional.

### 6.4 Guarda no `estructo-baselines`
Estrutura proposta (D-15):

```
estructo-baselines/
  .gitattributes                  # "* -text": git não converte fim de linha (o hash é dos bytes)
  casos/
    CT-01/
      CT-01-r01.manifesto.json
      r01/
        tqs/                      # modelo e saídas, como entregues
        extracao/                 # valores extraídos ou transcritos
        estructo/                 # entrada e resultado do Estructo, build
        relatorio/
```

- Cada arquivo entra no manifesto com **caminho relativo** à raiz do repositório privado (separador
  `/`) e **SHA-256 dos bytes**. No Windows, o mesmo valor sai de
  `Get-FileHash -Algorithm SHA256 <arquivo>` (PowerShell 5.1 e 7; em maiúsculas, o manifesto usa
  minúsculas). O `.gitattributes` com `* -text` é obrigatório: conversão CRLF/LF muda o hash.
- O manifesto registra o **commit completo** do repositório privado em que os arquivos foram
  gravados (`revisao_repositorio`).
- Arquivo de baseline nunca é editado nem sobrescrito. Mudou: nova revisão.
- Conferência automática dos hashes num clone local:
  `python -m estructo.validacao.manifesto <manifesto.json> --baselines <pasta do clone>`.

### 6.5 Conferência (manifesto `conferido`)
O Eng. Rodrigo confere a baseline extraída contra o TQS (ponto de validação do CLAUDE.md):
1. versão, build, módulos, modelo IV/VI, critérios e parâmetros do manifesto conferem com o
   processamento (VAL-00);
2. os valores extraídos de cada grandeza, por amostragem que inclua os maiores valores e as
   posições do roteiro, conferem com a listagem/tela do TQS, inclusive sinal, eixo e unidade;
3. os hashes conferem (comando da 6.4).
Registra `conferido.por` e `conferido.em`.

### 6.6 Comparação
1. O Estructo roda o mesmo caso com a entrada guardada em `r01/estructo/`; build do Estructo e
   perfil de norma registrados.
2. O comparador normaliza unidades, eixos, sinais e posições (19.2) e aplica, para cada grandeza,
   a tolerância **referenciada** no manifesto: |E − T| ≤ atol + rtol × escala, com os valores do
   E.7.
3. O relatório mostra, por grandeza: valores Estructo e TQS, diferenças absoluta e relativa,
   posição, combinação/etapa, critério e origem. Divergência é classificada (entrada,
   transformação, geração, carga, solver, extração, dimensionamento, detalhamento, versão/regras,
   referência incompleta) com caso mínimo, diagnóstico, responsável e estado.
4. Diferença acima da tolerância **bloqueia** o caso até correção ou justificativa aceita pelo
   Eng. Rodrigo. Mudar tolerância depois de ver a falha exige justificativa registrada e não apaga
   o histórico (19.2). Oráculo, tolerância e baseline nunca são ajustados para o código passar.

### 6.7 Aceite (manifesto `aceito`)
O Eng. Rodrigo aceita o caso depois do relatório revisado. O esquema exige, em `aceito`: todas as
grandezas com referência de tolerância e nenhuma limitação marcada como "afeta a conclusão" (19.1:
a limitação mantém o gate pendente).

## 7. Paridade declarada

"Paridade declarada" é uma afirmação **restrita**: para as grandezas listadas num manifesto, naquela
revisão do caso, naquela versão e build do TQS, naquele modelo (IV ou VI) e naquele perfil de norma
do Estructo, as diferenças ficaram dentro das tolerâncias aprovadas. Ela existe só quando
**todas** as condições valem (`paridade_declarada` / `motivos_sem_paridade` no código):

1. manifesto válido e no estado `aceito` (executado, conferido e aceito pelo Eng. Rodrigo);
2. papel `principal` (hoje só a V22; V23 e V25 complementares não declaram paridade sozinhas);
3. modelo `compatibilizado` (comparação de idealizações nunca é paridade);
4. nenhuma limitação que afete a conclusão;
5. perfil 2014, ou perfil 2026 só para VAL-01 a VAL-03 (19.1A).

Não é paridade: caso não executado, caso executado e não conferido, comparação só com V23,
comparação de idealizações, paridade "por analogia" com outro caso, nem extrapolação para
grandezas ou versões não listadas. Paridade de um **gate** exige todos os casos do gate aceitos e o
aceite do gate pelo Eng. Rodrigo.

## 8. Manifesto (resumo do esquema)

JSON UTF-8, `{"formato": "estructo-manifesto-caso", "versao_formato": 1, "caso": {...}}`. Leitura
estrita: todos os campos presentes (vazio é `null`, `""` ou `[]`), campo desconhecido, chave
repetida, NaN e tipo errado são erro; todos os erros saem juntos com o caminho do campo
(ex.: `caso.grandezas[2].unidade`). Gravação canônica (indentação 2, LF) e atômica, só de manifesto
válido. Aceita BOM na leitura (PowerShell 5.1); grava sem BOM.

| Campo | Conteúdo |
|---|---|
| `id_caso`, `revisao` | `CT-NN`, `CT-NNx` ou `CT-CN`; revisão a partir de 1. Nome do arquivo: `CT-01-r01.manifesto.json` |
| `titulo`, `roteiro`, `observacoes` | Texto curto; `roteiro` é caminho relativo do roteiro público |
| `versao_tqs`, `build_tqs`, `modulos_tqs`, `papel` | Seção 3 |
| `norma_tqs`, `perfil_norma_estructo` | Seção 4 |
| `modelo`, `modelo_descricao` | `IV`, `VI` ou `outro` (casos elementares; exige descrição; D-15) |
| `compatibilizacao` | `compatibilizado` ou `comparação de idealizações` |
| `criterios`, `parametros_calibracao` | Nome no TQS, valor como texto lido no TQS, onde se edita, equivalente no Estructo |
| `arquivos` | id, caminho relativo no privado, SHA-256, tipo, descrição. Nunca conteúdo |
| `revisao_repositorio` | Commit completo do privado |
| `grandezas` | id, descrição, nível VAL, grandeza física, unidade da fonte, arquivo-fonte, referência de tolerância, posição, combinação |
| `limitacoes` | Descrição e se afeta a conclusão |
| `estado`, `executado`, `conferido`, `aceito` | Estado e registros (quem, data AAAA-MM-DD) |

Textos livres têm no máximo 2000 caracteres: o manifesto referencia arquivos, não os carrega.

## 9. Pendências

- Aprovação deste protocolo e das hipóteses da D-15 pelo Eng. Rodrigo.
- E.6 (mapa de parâmetros), E.7 (tolerâncias, ponto de validação), E.8 (roteiros), E.9 (extratores).
- Criação do repositório privado `estructo-baselines` com o `.gitattributes` da 6.4.
- P13 (tipo de acesso à V25) e revisão do EULA antes de publicar comparações nominais.
