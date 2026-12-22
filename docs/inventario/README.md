# Inventário da família: matriz de reaproveitamento

**08/11/2026 • Item E.2 do ROADMAP**

Este arquivo consolida os vereditos dos inventários do E.1. O detalhe de cada módulo, os testes rodados e as licenças estão no arquivo de cada projeto:

| Projeto | Arquivo | Commit conferido | Suíte (Linux) |
|---|---|---|---|
| FNSvigas (VigaCalc) | [FNSvigas.md](FNSvigas.md) | `b46b3ca` | 408 passaram |
| CalcPunc | [CalcPunc.md](CalcPunc.md) | `e3e22f7` | 1102 passaram |
| SapCalc (SapataCalc) | [SapCalc.md](SapCalc.md) | `f6ddaf0` | 653 passaram |
| FundaCalc | [FundaCalc.md](FundaCalc.md) | `3652c66` | 349 passaram, 20 pulados |
| MuroCalc | [MuroCalc.md](MuroCalc.md) | `c4b71cf` | 5376 passaram, 6 falharam, 3 erros, 3 pulados |

BlocoCalc e ProCalc ficam fora, por decisão do Eng. Rodrigo em 08/11/2026. O Nokkentved está dentro do FundaCalc, em `blocos/`, e é tratado no inventário dele.

As outras referências do inventário são a instalação do TQS ([TQSW.md](TQSW.md)), as versões V25 e V26 ([TQS-V25-V26.md](TQS-V25-V26.md)), a norma ([NBR6118-2023-EMENDA1.md](NBR6118-2023-EMENDA1.md)), as licenças ([LICENCAS.md](LICENCAS.md)) e a pasta VIGAS do TQS ([TQS-VIGAS-REP-FAIXESTR.md](TQS-VIGAS-REP-FAIXESTR.md)).

## 1. Regras que valem para todo código trazido

1. **Nenhuma tela entra.** Todos os apps usam Streamlit, e a interface do Estructo é própria (PLANEJAMENTO 9).
2. **Nenhum controle de acesso entra.** Isso inclui `acesso_estructocalc.py`, `PUBLICACAO.md` e as variáveis do site.
3. **O código entra em namespace próprio, com os testes e os oráculos.** Um módulo sem teste não entra.
4. **As unidades são convertidas na borda** (ADR-0001). Ficam no núcleo kN, m e kPa. O fator tf → kN está na D-17.
5. **A norma é revista.** Os apps citam "NBR 6118:2026". No Estructo vale a 2023 com a Emenda 1 de 2026, e cada item é conferido no delta do E.4.
6. **Antes de trazer código, faz-se uma varredura** de chaves, URLs privadas e dados de clientes. Também se compara a pasta do PC com o commit acima.
7. **Saídas do TQS, laudos reais, memoriais de terceiros e material do escritório não entram.** Eles vão para o `estructo-baselines` ou ficam onde estão. Os testes usam dados sintéticos.

## 2. Matriz por gate do Estructo

Gates conforme a tabela do PLANEJAMENTO (seção 16). "Reaproveitar" traz o módulo quase como está; "Adaptar" traz com reestruturação; "Referência" serve só de especificação ou de oráculo.

| Gate | Tema | Origem | Veredito | Condição principal |
|---|---|---|---|---|
| G01 | Formato de projeto, migração e revisões | SapCalc `project.py` (`validate`, `migrate`, `fingerprint`) | Adaptar | Fingerprint e migração explícita viram revisões do edifício |
| G01 | Validação campo a campo com aviso | FNSvigas `projeto.py` | Referência | Padrão para a migração de formato |
| G03 | IFC e geometria única | MuroCalc `geometria3d`, `ifc` | Referência | Falta GlobalId estável, origem e precisão |
| G03, G11A, G13 | Desenho e IFC da protensão | FNSvigas `protensao_detalhe`, `_dxf`, `_editor`, `_prancha`, `_3d`, `_ifc` | Referência | Motor vetorial e perfil IFC por ADR |
| G03A | Colisão de armaduras | FNSvigas `montagem3d.py` | Adaptar | Ponto de partida da montagem 3D |
| G04 | Solver | FNSvigas `esforcos.py` | Referência e oráculo | Viga contínua com EI constante: **não vira pórtico** |
| G04, G10 | Placa sobre molas | SapCalc `plate.py` | Reaproveitar (G10) e referência para o solver (G04) | Não ter dois solvers de placa |
| G04T, E.9 | Formas do TQS em DXF | CalcPunc `importacao_tqs/forma.py` | Base | Camadas do TQS. Testes com DXF sintético |
| G04T, R1 | Reconhecimento de formas por raster | CalcPunc `reconhecimento.py`, `previa.py` | Referência | Avaliar se continua necessário com a geometria do G03 |
| G04T, E.9 | Reações (`GREANA01.LST`) | CalcPunc `greana.py`, `montagem.py` | Base | **Preservar a convenção D47** e o descarte do cabeçalho do cliente |
| G04T, E.9 | Esforços (`ESFORCOS-ATUANTES.TXT`) | FundaCalc `blocos/nokkentved.py` | Reaproveitar | Preservar `Convencao` e a simultaneidade por caso |
| G04T, E.9 | `PORLID.TXT` | SapCalc `porlid.py` | Base | Fator tf → kN como parâmetro (D-17) |
| G04T, E.9 | DXF de protensão do TQS | FNSvigas `protensao_tqs.py` | Adaptar | DXF sintético nos testes |
| G06 | Combinações | SapCalc `combinacoes.py`, `coerencia.py` | Referência | "Nunca majorar em silêncio": cada combinação com a fórmula escrita |
| G10 | Seção de viga (flexão, cortante, torção, ELS) | FNSvigas `flexao`, `cortante`, `torcao`, `els`, `detalhamento`, `furos` | Reaproveitar | Oráculos do Bastos. Rever no perfil 2023 e no 2014 |
| G10 | Punção | CalcPunc `calculo.py`, `geometria.py` | Reaproveitar | Oráculos do Melges. As interpretações de 19.5 viram critério do projeto |
| G10 | Sapatas | SapCalc `bearing`, `admissivel`, `settlement`, `contact` | Reaproveitar | Já em kN, m e kPa |
| G10 | Sapatas (dimensionamento) | SapCalc `design`, `structure`, `alavanca` | Adaptar | Separar o cálculo da orquestração |
| G10 | Estacas: capacidade de carga | FundaCalc `calculo.py` | Reaproveitar | **Falta oráculo de livro** (Teixeira, grupo) |
| G10, G10A | Estacas: armadura do topo e desenho | FundaCalc `armadura.py`, `dxf_armadura.py` | Adaptar | Não duplicar a flexão composta de pilares |
| G10 | Estacas e bloco corrido do muro | MuroCalc `estacas`, `bloco_estacas` | Adaptar | Unificar com o FundaCalc e o `blocos/` |
| G10 | Reações em blocos de estacas | FundaCalc `blocos/nokkentved.py`, `blocos/arranjos.py` | Reaproveitar | **Falta oráculo de livro** para 3 ou mais estacas |
| G10 | Leitor de laudo de sondagem | FundaCalc `sondagem_pdf.py` | Reaproveitar | Base do leitor único, unificado com o porte do SapataCalc. Testes com laudos sintéticos |
| G10 | Sondagens e correlações | SapCalc `sondagem`, `correlacoes`; MuroCalc `sondagem*`, `correlacoes`, `referencia_solos` | Adaptar | Unificar no leitor do FundaCalc. Correlações com aviso de anteprojeto |
| G10 | Memorial | FundaCalc `PADRAO-MEMORIAL-PDF.md`, memoriais de todos | Referência | Cada expressão com o item da norma |
| G10, G13 | Viga sobre molas, interação solo-estrutura | FundaCalc `analise.py` | Adaptar | Contato com o solver do G04. **Falta oráculo de livro** para o recalque (Aoki & Lopes) |
| G10A, G11 | Detalhamento e editor de armaduras | FNSvigas `armacao`, `detalhe_tqs`; CalcPunc `detalhamento.py` | Adaptar | Separar requisito, solução de barras e representação (PLANEJAMENTO 11.2) |
| G10A, G11A | Desenho e pranchas | SapCalc `armacao`, `cad`, `forma`; MuroCalc `dxf`, `prancha`; CalcPunc `exportar_dxf`, `desenho`; FNSvigas `dxf`, `desenho` | Referência | A cena vetorial do Estructo é própria |
| G13 | Protensão de vigas isoladas | FNSvigas `protensao_calculo`, `protensao_passiva` | Adaptar | Só monocordoalha engraxada. Hipóteses abertas para o `DUVIDAS.md` |
| G13 | Contenções (etapa Geotecnia, TIP-02) | MuroCalc `empuxo`, `estabilidade`, `talude`, muro em L, `cortina/` | Reaproveitar | Trazer por subdomínio, com os oráculos de `VALIDACAO-*` |
| R1 | Integração com o editor de armação do TQS | CalcPunc `pavplus.py`, `exportar_tqs.py` | Adaptar | Depende do `MACICOS.PY`, fora do repositório |
| — | Central de critérios: conjuntos prontos | CalcPunc `projeto.py`, `parametros.py` | Referência | Ideia de dois conjuntos (NBR e alternativo) |
| Todos | Auditoria por outro caminho | SapCalc e FundaCalc `auditoria.py` | Referência forte | Vale para todo motor (PLANEJAMENTO 7) |
| E.5 | Dossiê de validação | MuroCalc `VALIDACAO-*.md` | Referência | Modelo do protocolo TQS |

## 3. Duplicações a resolver antes de trazer

| Tema | Onde aparece | Decisão a tomar |
|---|---|---|
| Fator tf → kN | 10 no VigaCalc e no CalcPunc; 9,80665, 10 ou 1 no SapCalc; tf puro no `blocos/` do FundaCalc; 9,80665 no MuroCalc e no Estructo | D-17 |
| Leitor de sondagem | FundaCalc, SapCalc e MuroCalc | Unificar em um leitor no G10 |
| Tratamento de estacas | FundaCalc `calculo.py`, `blocos/` e MuroCalc `estacas`, `bloco_estacas` | Um motor de estacas no G10 |
| Flexão de seção | VigaCalc, armadura do topo da estaca (FundaCalc) e muro por metro (MuroCalc) | Um motor de seção (G10) |
| Solver de placa | SapCalc `plate.py` e o backend do G04 | Um solver (ADR do G04) |
| Cópias embutidas | `fundacalc/apps/*` | Não usar: as fontes são os repositórios de cada app |

## 4. Lacunas que bloqueiam o reaproveitamento

- **Oráculo de livro** para as reações de blocos com 3 ou mais estacas (`blocos/`) e para a capacidade de carga, o efeito de grupo e o recalque (FundaCalc). Esses dois motores não entram sem ele.
- **D-17**, o fator tf → kN. Bloqueia os extratores do E.9.
- **`MACICOS.PY`**, fora do repositório. Bloqueia a integração com o editor de armação do TQS.
- **Suíte do MuroCalc:** 6 falhas e 3 erros no Linux. É preciso identificar os erros e conferir no CI do Windows antes de trazer código.
- **Comparação da pasta do PC** com o commit do GitHub, para cada projeto.
