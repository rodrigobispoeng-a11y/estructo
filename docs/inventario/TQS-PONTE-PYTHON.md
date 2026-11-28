# Ponte Python do TQS: estudo da ida Estructo → TQS (T.11a)

**27/11/2026 • Só leitura dos arquivos de texto da ponte (`C:\TQSW\EXEC\_ponte_v22`). Nada foi gravado na
pasta do TQS. Os arquivos do TQS não entram neste repositório.**

Pedido do Eng. Rodrigo (27/11, retoma o T.11 pausado em 24/11): «gerar um edifício no Estructo, rodar nele,
depois exportar para o TQS pela ponte, montar no TQS e processar por ele, e então comparar os resultados».
A volta (resultados TQS → Estructo) já está nas fatias T.12a–e. Este estudo responde se a ida é viável e como.

## 1. O que é a ponte

| Peça | O que faz |
|---|---|
| `EXEC\EAGPPY.DLL` | DLL do escritório, 32 bits. O EAGW da V22 já chama `_EAGPPY_EXEC@12` ao acionar um comando de menu `.PYMEN`; a V22 só não trazia a DLL nem o Python |
| `EXEC\Python\py32\` | Python 3.12 «embeddable» de **32 bits**, baixado pelo instalador |
| `EXEC\Python\EAGPPY_V22.py` | Adapta o pacote `TQS` (feito para a V26, 64 bits) à V22: DLLs em `EXEC`, nomes stdcall `_nome@N`, funções que não existem viram aviso em vez de erro (`AdaptarTQS()`) |
| `EXEC\Python\TQS\` | Pacote oficial `TQS` 3.0.23, sem alterações |

O `LEIAME.md` da ponte diz que as 442 chamadas do pacote que existem na V22 têm a mesma assinatura, e que
faltam na V22 só: chamada automática de ferro, ponto de inserção de poligonal de ferro, alinhamento de texto,
salvar PDF e **«leitura do Modelador»**. Este último item precisa ser conferido (seção 5).

## 2. O que o pacote cria (o que interessa à ida)

### 2.1 Edifício (`TQSBuild`, DLL `NEDILIB.DLL`, 166 funções)

- `Building(nomodelo="")`: edifício novo, opcionalmente a partir de um **modelo de edifício cadastrado**
  (template do escritório), o que traz de uma vez todos os critérios que o Estructo não exporta.
- `Building.RootFolder(nome)`: entra na pasta do edifício **sob a raiz da árvore de edifícios**
  (`BuildingRoot()`), criando a pasta se não existir.
- `File.SaveAs(nome)` grava o `EDIFICIO.BDE`; `File.SuppressMessages(1)` para rodar sem janelas.
- `FloorsPlan`: `Create`, `CreateAbove(nome, pé-direito, classe)`, `SetFloorHeight`, `SetRepetition`,
  `SetName`, `SetTitle`, `SetClass`, caminhos por planta.
- `Materials`: fck de vigas/lajes, de pilares (com variação por pavimento), por planta; classe de agressividade.
- `Covers`/`FloorPlanCovers`: cobrimentos por elemento e por planta.
- `Loads`: casos de carga (`CreateLoad`, `SetLoad`), redução de sobrecarga, desaprumo; `WindLoads`: vento.
- `Model`: modelo IV/VI, segunda ordem (γz ou P-Δ), viga de transição.

### 2.2 Modelo estrutural (`TQSModel`, DLL `FINTME.DLL` sem janela, 1.186 funções)

- `Model()` sem janela usa `FINTME.DLL` (fora do editor); `File.OpenNewModel()` cria o modelo e apaga o
  anterior; `File.Save()`, `File.Close()`.
- `floors.GetFloor(nome)` → `Floor`; `floor.create` (`SMOCreate`) cria, em **cm**:
  - `CreateColumn(x, y)`, `CreateFoundation(x, y)`, `CreateShortColumn(x, y)`: a seção sai dos «dados
    globais atuais» (`model.current.globalColumnData.columnData.columnGeometry`: `sectionType`, `sectionB1`,
    `sectionH1`, `sectionAngle`), que se ajustam antes de cada criação; `columnStarts` (nasce no solo, em viga,
    em pilar/fundação, em laje), `columnModel` (compressão, tirante, escora…).
  - `CreateBeam(((x1, y1), (x2, y2), …))`: viga por poligonal; seção em
    `floor.current.floorBeamData.beamGeometry` (`width`, `depth`, `eccentricity`, `recess`).
  - `CreateSlab(x, y, ângulo)`: laje pelo **ponto interno** do contorno fechado por vigas, pilares ou contorno
    auxiliar (`CreateSlabContour`); espessura e rebaixo em `slabGeometry`, carga em `floorLoadData`.
  - Cargas: `CreateConcentratedLoad`, `CreateLinearyDistributedLoad`, `CreateAreaDistributedLoad`,
    `CreateAdditionalLoad`, `CreateSoilPressureLoad` (empuxo), com valor permanente e acidental por caso
    (`Load.SetMainLoad`, `SetLiveLoad`, ou carga alfanumérica da tabela de cargas).
  - Também furos em viga, capitéis, formas de nervurada, aberturas.

Cobre tudo o que o edifício-modelo do Estructo tem hoje nas fatias de comparação: pavimentos, pilares
retangulares, vigas, lajes maciças, cargas e fundação. Pilar em L/U/T e circular entram pelo `sectionType`.

### 2.3 Processamento em lote (`TQSExec`)

`Job` junta tarefas, grava `GERENCIADOR.DAT` na pasta atual e chama `TQS.EXE -RLST -CMD:GERENCIADOR.DAT`.
Tarefas úteis: `TaskFolder(edifício, ESPACIAL/PILAR/FUNDAC/pavimento)`, `TaskGlobalProc(...)` (extrair
plantas, esforços de lajes e vigas, pilares, grelha, pórtico, fundações; cada etapa liga/desliga),
`TaskLoadsReport()` (planta de cargas `PORLID`). Depois do processamento, as listagens que o T.12 já lê
(`VGESFS`, `RELGER`, `TEV`, `SELEC`, `LISPIL`, `CARPIL`, `BLOCO.LST`, `PORLID.TXT`, `FORnnnn.Lst`) ficam na
pasta do edifício e o «TQS › Comparar resultados» fecha o ciclo.

## 3. Restrições que mudam o desenho da solução

1. **32 bits.** As DLLs da V22 são de 32 bits; o Estructo roda em Python 3.13 de 64 bits. Não dá para chamar
   a ponte dentro do processo do Estructo. A ida é feita em **dois processos**: o Estructo grava um pacote neutro
   e um script do Estructo roda no `py32` da ponte.
2. **Licença do pacote `TQS`.** O cabeçalho permite uso «exclusivamente em conjunto com o software TQS». O
   pacote **não** entra no repositório nem no instalador do Estructo; o script de montagem o importa em tempo
   de execução de `TQSW\EXEC\Python`, na máquina que tem o TQS. Registrado em `LICENCAS.md` como dependência
   externa, não distribuída.
3. **Unidades.** O Modelador trabalha em cm e tf; o Estructo em m e kN. A conversão fica na borda, no pacote de
   ida, com `KN_POR_TF = 9,80665` (D-17) e teste dimensional.
4. **Critérios não exportados** (vento, segunda ordem, modelo IV/VI, combinações, critérios de vigas e pilares)
   vêm do modelo de edifício (template) escolhido; o quadro de hipóteses do T.12 já mostra o que ficou diferente.
5. **Gravação no TQS.** `RootFolder` cria a pasta do edifício sob a raiz da árvore do TQS, `SaveAs` grava o
   `EDIFICIO.BDE`, o `Job` grava `GERENCIADOR.DAT` e o processamento grava as listagens. Tudo isso é gravar na
   árvore do TQS: **só com a liberação explícita do Eng. Rodrigo** (CLAUDE.md), só em pasta **nova**, e o script
   recusa se o nome já existir.

## 4. Solução proposta (fatias)

| Fatia | Conteúdo | Grava no TQS? |
|---|---|---|
| T.11a (esta) | Estudo + sonda só de leitura (`tools/tqs_ponte/sondar_v22.py`) | Não |
| T.11b | Pacote de ida no Estructo (`estructo/tqs/ida.py`): JSON com pavimentos, materiais, cobrimentos, pilares, vigas, lajes, cargas, casos, em cm/tf; testes com o edifício da fatia de pilares (oráculo: coordenadas e cargas convertidas à mão) | Não |
| T.11c | Script de montagem (`tools/tqs_ponte/montar_no_tqs.py`, roda no `py32`): lê o JSON, cria o edifício em pasta nova, lança os elementos, salva; modo «ensaio» que só lista o que faria | Sim, com ok |
| T.11d | Processar em lote (`TQSExec.Job`) e voltar com «TQS › Comparar resultados» + conferência de geometria pela importação já existente (LDF/DXF, «Conferir com o Estructo») | Sim, com ok |

Ordem de um ciclo completo, na máquina do Eng. Rodrigo: Estructo › processar → «TQS › Enviar ao TQS» (grava o
JSON) → script no `py32` monta e processa → «TQS › Comparar resultados» na pasta nova.

## 5. Resultado da sonda na V22 do Eng. Rodrigo (27/11/2026, leitura liberada por ele)

Sonda rodada sobre cópias de `FINTME.DLL`, `EAGME.DLL`, `ACESSOL.DLL` e `TQS.EXE` da `C:\TQSW\EXEC` (só leitura):

| Peça | Resultado |
|---|---|
| `NEDILIB.DLL` (TQSBuild: edifício, plantas, materiais, cargas) | **Não existe na V22** |
| `FINTME.DLL` (TQSModel sem janela) | 44 exportações, todas de **leitura** (`INTME_ABRIRMODELOESP`, `INTME_LERPILGEO`, `INTME_LERVIGATRE`, `INTME_LERLAJEGEO`…); das 1.186 funções que o pacote chama, só 2 existem. Nenhuma de criação (`BASME_*_CRIAR`, `INTME_SALVARMODELO`, `INTME_ABRIRMODELONOVOESP`) |
| `EAGME.DLL` (TQSModel dentro do editor) | 281 exportações, nenhuma das que o pacote usa |
| `ACESSOL.DLL` | As 2 usadas existem |
| `TQS.EXE` | Tem a opção `-CMD:` (mensagens «-CMD: Comando indefinido», «-CMD: Erro lendo»): o **processamento em lote existe**; `-RLST` não aparece no texto |

Conclusão: **na V22 a ponte não consegue criar o edifício nem lançar elementos** (o «leitura do Modelador» do LEIAME
está invertido: a V22 tem só a leitura do modelo, e o que falta é a criação). O que funciona na V22: ler o modelo
(conferência de geometria) e processar em lote um edifício já montado. A montagem pelo pacote `TQS` exige a V25/V26
(64 bits), onde ele é nativo. Caminhos, para decisão do Eng. Rodrigo (D-657):

1. V26 (referência de paridade desde 13/11): montar pelo pacote `TQS` nativo, sem a ponte. Recomendado, se estiver
   instalada na máquina.
2. V22: o Estructo gera o que o TQS importa (DWG/DXF de fôrmas para o Modelador) e o lançamento é conferido à mão.
3. V22: gravar direto os arquivos do modelo do TQS. Descartado: formato binário não documentado, risco de corromper.

O pacote de ida (T.11b, JSON em cm/tf) serve aos caminhos 1 e 2.

## 6. Conferência da montagem (T.11d1, 27/11/2026)

«TQS › Conferir a montagem» lê a pasta do edifício montado no TQS (LDF de cada planta, pelo importador do K.7b), gera o
pacote de ida dele e o do edifício de trabalho e compara os dois (`estructo/tqs/conferir_ida.py`): plantas (pé-direito,
repetições), pilares (nasce, morre, seção e centro por lance), vigas (b, h, DFS, eixo, carga linear) e lajes
(espessura, rebaixo, contorno, cargas por área), com 1 mm. A translação comum de uma planta (DXF inserido fora da
origem) é informada e descontada. Hipóteses em D-680. Só lê a pasta do TQS.

## 7. Montagem automática na V26 (T.11e, 27/11/2026)

Decisão do Eng. Rodrigo (27/11): montar pela V26, onde o pacote `TQS` é nativo, «o mais fácil possível, utilizando um
modelo padrão». `tools/tqs_ponte/montar_no_tqs.py` lê o `ida.json`, mostra o plano (ensaio, padrão) e, com `--gravar`,
abre o edifício modelo padrão (`MODELO-PADRÃO-ESTRUCTO`, ou um modelo de edifício cadastrado com o mesmo nome),
salva com o nome novo `EST-<edifício>` (recusa se já existir), refaz as plantas (`FloorsPlan.Clear`/`CreateAbove`,
repetições, fck) e lança no modelo novo (`Model.file.OpenNewModel`):

| Elemento | Chamada | Dados atuais ajustados antes |
|---|---|---|
| Pilar (por trecho de mesma seção) | `CreateColumn(x, y)` | `columnGeometry` (tipo R/C, B1, H1, ângulo), inserção pelo centro, nasce no solo, compressão/tirante, número/título, lista de plantas do trecho |
| Viga | `CreateBeam(pontos)` | `beamGeometry` (largura, altura, excentricidade 0, rebaixo), alinhamento pelo eixo, número/título, carga `TPLOAD_CARVIG` |
| Laje maciça | `CreateSlab(x, y, 0)` | `slabGeometry` (maciça, espessura, rebaixo), número/título, carga `TPLOAD_CARLAJ` |
| Carga concentrada e linear | `CreateConcentratedLoad`, `CreateLinearyDistributedLoad` | `TPLOAD_FORCFZ`, `TPLOAD_CARLIN` |

Cargas no caso 1 do TQS, permanente e variável, somadas pela natureza dos casos do Estructo. Ficam à mão, com aviso:
pilar poligonal, carga em trecho de viga e carga por área numa região. Hipóteses a confirmar na primeira rodada em
D-681. O fecho é a «TQS › Conferir a montagem» (seção 6).

## 8. Ciclo com o mínimo esforço (T.11f, 27/11/2026)

| Passo | Onde | O que o Eng. Rodrigo faz |
|---|---|---|
| 1 | Estructo | «TQS › Enviar ao TQS» (pasta nova `EST-…` com `ida.json`, roteiro, DXF, `montar_no_tqs.py` e `MONTAR-NO-TQS.bat`) |
| 2 | Windows | Dois cliques no `MONTAR-NO-TQS.bat`: ensaio, pergunta S/N, cria o edifício a partir do modelo padrão, lança e processa em lote (`TQSExec.Job`: `TaskFolder` + `TaskGlobalProc` com plantas, grelha, pórtico, vigas dimensionadas, pilares e fundações) |
| 3 | Estructo | «TQS › Trazer do TQS»: lê o `tqs_edificio.json` da última ida, confere a montagem (1 mm), roda o global do Estructo se faltar e abre a comparação de vigas, pilares, fundações e equilíbrio na pasta do montado |

O Python do TQS é procurado nas instalações usuais; a variável `TQS_PYTHON` manda (D-682).
