# Inventário: MuroCalc

**08/11/2026 • Item E.1f do ROADMAP • leitura do código, sem editar o projeto de origem**

## 1. Origem e versão

| | |
|---|---|
| Repositório | `rodrigobispoeng-a11y/murocalc` (GitHub), ramo `main` |
| Commit conferido | `c4b71cf` (05/11/2026), 50 commits |
| Versão | MuroCalc 1.2.0 (dossiês `VALIDACAO-1.0.0` a `1.2.0` em `docs/`) |
| Pilha | Streamlit 1.64, numpy, scipy, shapely, ifcopenshell, openpyxl, Python 3.13. Vista 3D com three.js 0.160.0 embutido, sem CDN e com sha256 conferido em teste |
| Cópia no PC | `D:\OneDrive\PROJETOS\.PROGRAMAÇÃO\MuroCalc`: **não comparada** (este inventário leu o GitHub; a pasta do PC pode ser lida só para leitura, como no BlocoCalc) |
| Cópia dentro do FundaCalc | `fundacalc/apps/murocalc/`: 152 arquivos iguais fora dos imports. Faltam 4 ferramentas de `tools/` |

É o maior app da família, com cerca de 45 mil linhas no pacote `murocalc/`. Tem 3.590 funções de teste e processo próprio: `CLAUDE.md`, `ROADMAP.md`, `PROGRESSO.md` e `DUVIDAS.md` com 224 dúvidas registradas. **É o modelo de processo mais próximo do Estructo.**

## 2. Módulos (pacote `murocalc/`, cálculo sem Streamlit)

| Grupo | Módulos | O que faz |
|---|---|---|
| Contrato | `project.py` (2398) | Contrato JSON v1 no padrão do `sapcalc/project.py`, em kN, m e kPa. Alinhamento em planta (polilinha) e um trecho por segmento |
| Empuxo e estabilidade | `empuxo.py` (624), `estabilidade.py` (1191), `secao.py`, `talude.py` (454), `talude_modelo.py`, `fases.py` | Empuxo de Rankine e de Coulomb com sobrecarga (Das, 7ª ed., cap. 7). Tombamento, deslizamento (com dente e passivo opcional), tensões na base e capacidade de carga. Estabilidade de talude por equilíbrio-limite em superfície circular |
| Muro em L | `esforcos.py` (650), `dimensionamento.py` (891), `predimensionamento.py`, `detalhamento.py` (2048), `armadura*.py` | Esforços, flexão, cortante sem armadura transversal, ELS-W e dente, por metro de muro. Armadura automática |
| Contrafortes | `contrafortes.py` (572), `armadura_contrafortes.py` | Muro com contrafortes |
| Fundação em estacas | `estacas.py` (750), `bloco_estacas.py` (1136) | Base sobre duas linhas de estacas (binário) e bloco corrido |
| Cortina de estacas | `cortina/` (24 módulos, ~15 mil linhas) | Cortina em balanço e com apoios. Detalhes abaixo da tabela |
| Solo | `correlacoes.py`, `referencia_solos.py`, `sondagem.py` (1306), `sondagem_planilha.py`, `sondagem_projeto.py`, `ancoragem.py` | Correlações, leitura de laudo (porte do FundaCalc) e de planilha |
| Geometria e saídas | `geometria3d.py` (814), `corte3d.py`, `solo3d.py`, `drenagem3d.py`, `armadura3d.py`, `ifc.py` (819), `dxf.py` (2368), `prancha.py`, `planta.py`, `referencia_planta.py`, `validacao_planta.py`, `anotacoes.py`, `editor_desenho.py`, `quantitativo.py`, `pdf_*.py`, `memoria*.py` | `geometria3d.py` é a **fonte única** da vista 3D, do IFC e do quantitativo. Também: IFC4 com IfcFacetedBrep e barras com IfcArcIndex nas dobras, DXF, pranchas, quantitativo XLSX e memória |
| Unidades | `unidades.py` (177) | Exibição em tf (padrão desde 04/11/2026) ou kN. O cálculo fica em kN, com 1 tf = 9,80665 kN |

O que a pasta `cortina/` cobre:
- ficha pelo método completo e por Blum;
- pressões dos dois lados;
- MEFP com molas e patamar;
- tirantes, viga de coroamento, vedação e secantes;
- seção circular, com flexão, cortante e fissuração;
- deslocamentos e etapas de escavação;
- IFC e DXF próprios.

## 3. Unidades e sinais

- **Cálculo:** kN, m, kPa e graus; fck e fyk em MPa; Ø em mm. **Tela:** tf por padrão, com 1 tf = **9,80665 kN**. É o mesmo fator do Estructo (`estructo/unidades.py`) e difere do 10 do VigaCalc e do CalcPunc (D-17).
- **Seção do muro:** x horizontal para o aterro, y para cima, origem na aresta inferior externa da base. V > 0 para baixo. M = V·x, positivo estabilizante.
- **3D e IFC:** X e Y são as coordenadas da planta e Z é a cota, em m.
  - O IFC usa coordenadas reais, sem origem deslocada nem IfcMapConversion.
  - Coordenadas UTM grandes perdem precisão em leitores float32 (D-27 do MuroCalc). É o ponto que o PLANEJAMENTO 9 manda revisar: origem global, precisão e identificação.
  - Os GlobalId são novos a cada exportação (`ifcopenshell.guid.new()`), **sem identificação estável entre revisões**.
- **Normas citadas no código:** NBR 6118:2026 (273 vezes), NBR 6122:2022, NBR 11682:2009, NBR 8681:2003 e NBR 5629:2018.
  - A memória de exemplo (`docs/auditorias/2026-10-27-T1`) ainda imprime "NBR 6122:2019" e "NBR 6118:2023". Esse texto de capa ficou para trás em relação ao código.
  - No Estructo vale a 6118:2023 com a Emenda 1 de 2026.

## 4. Testes rodados

**Resultado no Linux:** 5376 testes passaram, 6 falharam, 3 deram erro e 3 foram pulados, em 12 min. O CI do próprio MuroCalc roda em **Windows** (`tests.yml`, `windows-latest`). Ambiente: Python 3.13.18 e pytest 9.1.1, os do `requirements-dev.txt`. Com o pytest 9.2.0, `test_arranjo_877` quebra porque `pytest.approx` não aceita listas aninhadas: **fixar o pytest** ao trazer os testes.

Falhas, conferidas uma a uma depois:

| Teste | O que houve |
|---|---|
| `test_empacotamento::test_atalho_em_pasta_temporaria` | Chama `cmd /c`, que só existe no Windows. Não é defeito de cálculo |
| `test_unir_posicoes_869::test_dxf_uma_ficha_e_uma_linha_por_n` | Falha também isolado: 13 posições onde o teste espera 12. **Pode ser diferença real ou de plataforma.** Conferir no CI do Windows antes de trazer o detalhamento da cortina |
| `test_entradas_armadura_fundacao_criterios`, `test_interface_1_0` e os dois de `test_leitura_855` | **Passam isolados.** Dependem da ordem da suíte, porque um teste anterior deixa estado. Registrar como teste frágil |

Os 3 erros não ficaram no trecho guardado da saída e precisam ser vistos numa nova rodada com `-rE`. Pulados: 2 testes procuram o FundaCalc ao lado (sem efeito aqui) e 1 tem gabarito vazio.

Oráculos que já existem (detalhes em `docs/VALIDACAO-1.1.0.md` e `1.2.0.md`):
- exemplos de Das e de outros livros;
- solver próprio independente, em 8 casos com tolerância de 0,5 %;
- fórmulas fechadas;
- casos dos manuais do GEO5 (`docs/validacao-geo5/`, com a comparação por caso);
- Domingues (contrafortes);
- caso T1 com tabela de aceitação de ±2 %.

Os desvios acima da tolerância estão explicados no `VALIDACAO-1.2.0.md`. O próprio dossiê lista "o que NÃO está validado": as hipóteses de modelo são as mesmas no oráculo e no programa.

## 5. Dependências e licenças

| Pacote | Versão | Licença | Uso comercial fechado | Onde |
|---|---|---|---|---|
| streamlit | 1.64.0 | Apache-2.0 | Sim, mas não entra | telas |
| numpy, scipy | 2.2.4, 1.18.1 | BSD-3 | Sim | cálculo |
| pandas | 3.0.6 | BSD-3 | Sim | quantitativo |
| shapely | 2.2.0 | BSD-3 | Sim | geometria em planta |
| reportlab | 5.0.1 | BSD | Sim | memória e prancha em PDF |
| pdfplumber | 0.11.10 | MIT | Sim | laudos |
| ezdxf | 1.4.4 | MIT | Sim | DXF |
| ifcopenshell | 0.9.0.post1 | LGPL-3.0 | Sim, com ligação dinâmica | IFC |
| openpyxl | 3.1.5 | MIT | Sim | quantitativo XLSX, sondagem em planilha |
| three.js | 0.160.0 (embutido) | MIT | Sim | vista 3D (não entra: o renderer do Estructo é por ADR, G02) |
| itsdangerous | 2.2.0 | BSD-3 | Sim, mas não entra | conta do site |

Não há dependência GPL ou AGPL.

## 6. Cópias divergentes

- `fundacalc/apps/murocalc/` é derivada e igual fora dos imports (inventário do FundaCalc).
- `sondagem.py` é **o terceiro leitor de laudo SPT** da família, depois do FundaCalc e do SapataCalc. Unificar.
- `correlacoes.py` existe no SapataCalc e aqui. Comparar antes de trazer.

## 7. Segredos, ativos de terceiros e o que não entra no Estructo

- `acesso_estructocalc.py` lê as variáveis do site, sem valor gravado. **Não entra.**
- `murocalc/ativos/*.dxf` são carimbos e detalhes de drenagem do escritório. Os termos de terceiros foram removidos e há teste com hash (`test_ativos_sem_terceiros.py`). São ativos do escritório: **só com liberação**, como o `LAYERST.DAT`.
- `docs/auditorias/` e `output/pdf/` têm a memória do caso T1, que é exemplo ("muro em L de 3 trechos", sem obra real). Não há dados de cliente.
- `docs/validacao-geo5/` cita valores dos manuais públicos do GEO5 e tem scripts próprios. Pode servir de referência, sempre citando o manual.
- `docs/referencias/*.png|webp` são imagens de referência de tela. Não entram.

## 8. Veredito

| Componente | Veredito | Condição e gate |
|---|---|---|
| Processo (`CLAUDE.md`, `ROADMAP`, `PROGRESSO`, `DUVIDAS`, `VALIDACAO-*.md`) | **Referência de processo** | O formato do dossiê de validação (o que foi e o que não foi validado, desvios explicados) serve de modelo para o protocolo TQS (E.5) |
| `empuxo`, `estabilidade`, `talude` | **Reaproveitar** em contenções (fora do edifício: tipo de edifício "Muro de arrimo/contenções", TIP-01) | Já em kN, m e kPa, com oráculos. Trazer os testes |
| Muro em L e contrafortes (`esforcos`, `dimensionamento`, `detalhamento`, `armadura*`) | **Reaproveitar** no mesmo tipo de edifício | Flexão por metro: conferir contra o motor de seção do VigaCalc para não ter dois |
| `cortina/` | **Reaproveitar** em contenções (etapa Geotecnia) | Muito grande (cerca de 15 mil linhas). Trazer por subdomínio, com os oráculos de `VALIDACAO-1.1.0` e `1.2.0` |
| `estacas`, `bloco_estacas` | **Adaptar** (G08) | Conferir contra o FundaCalc e o Nokkentved (`blocos/`) para unificar o tratamento de estacas |
| `geometria3d`, `ifc` | **Referência** para o IFC do Estructo (G03) | A regra "fonte única da geometria" vale. Falta GlobalId estável e origem/precisão (PLANEJAMENTO 9) |
| `dxf`, `prancha`, `planta`, `anotacoes`, `editor_desenho`, `quantitativo`, `pdf_*`, `memoria*` | **Referência** | Cena vetorial, pranchas e memorial do Estructo são próprios |
| `sondagem*`, `correlacoes`, `referencia_solos` | **Adaptar**, unificados com o FundaCalc e o SapataCalc (G08) | Um leitor de laudo só. Correlações com aviso de anteprojeto |
| `unidades.py` | **Referência** | O fator e a documentação coincidem com o ADR-0001 |
| `app.py`, `interface/` (com three.js), `acesso_*`, `tools/empacotar.py` | **Não entra** | Streamlit, site e empacotamento. O three.js só entra no viewer web (G14V), por ADR |
