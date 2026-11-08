# Inventário: SapCalc (SapataCalc)

**08/11/2026 • Item E.1d do ROADMAP • leitura do código, sem editar o projeto de origem**

## 1. Origem e versão

| | |
|---|---|
| Repositório | `rodrigobispoeng-a11y/SapCalc` (GitHub), ramo `main` |
| Commit conferido | `f6ddaf0` (02/11/2026), 146 commits |
| Versão | SapataCalc 1.x (interface 1.0 da família). Dossiês de validação de 0.1.0 a 1.2 em `docs/` |
| Pilha | Streamlit 1.64, numpy 2.2.4, scipy 1.18.1, Python 3.13. Executável Windows em `executavel/` (PyInstaller) |
| Cópia no PC | `D:\OneDrive\PROJETOS\.PROGRAMAÇÃO\SapCalc_v1.0.1` (referência visual do MuroCalc): **não comparada** (este inventário leu o GitHub; a pasta do PC pode ser lida só para leitura, como no BlocoCalc) |
| Cópia dentro do FundaCalc | `fundacalc/apps/sapcalc/`, comparada no inventário do FundaCalc (E.1e) |

Tamanho: 90 arquivos `.py` e 478 testes em 41 arquivos. É o app mais maduro da família:
- cálculo isolado em um pacote (`sapcalc/`) com imports relativos;
- contrato JSON versionado em kN, m e kPa;
- auditoria independente dos resultados.

## 2. Módulos do pacote `sapcalc/`

| Módulo | Linhas | O que faz | Externo | Testes |
|---|---|---|---|---|
| `project.py` | 532 | **Contrato JSON v4** (kN, m, kPa; ações já combinadas), com `validate`, `migrate` explícito das versões 1 a 3 e `fingerprint` (SHA-256 do JSON canônico) | — | `test_project` e 33 arquivos que o usam |
| `analysis.py` | 961 | Estática espacial (transporte de esforços), contato e verificações com fonte explícita | numpy | 27 |
| `contact.py` | 80 | Contato afim unilateral com equilíbrio integrado exato (não é MEF) | numpy | `test_contact` |
| `plate.py` | 303 | Placa de Kirchhoff sobre molas de Winkler: elemento ACM de 12 GL, Gauss 3 × 3, espessura variável (sapata trapezoidal) | numpy, scipy | `test_placa_recalque` |
| `structure.py` | 1677 | Orquestra o dimensionamento por combinação. Escolhe o modelo rígido ou a placa sobre molas, pelo usuário ou pela classificação automática | numpy | 5 |
| `design.py` | 1347 | Dimensionamento estrutural: flexão, cortante, punção e bielas sobre o campo de pressões. Pilares girados, circulares e poligonais entram por retângulo equivalente | numpy | `test_dimensionamento`, `test_oraculos_ceb70_puncao_conjunta` |
| `bearing.py` | 178 | Capacidade de carga pela equação geral, com os fatores de Vesic na forma de Bowles e Das e a área efetiva de Meyerhof | — | `test_capacidade`, `test_oraculo_geo5` |
| `admissivel.py` | 235 | σadm = qult/FSg, com FSg = 3,00 (NBR 6122:2022, 6.2.1.1.1, Tabela 1) | — | 2 |
| `settlement.py` | 408 | Recalque imediato por Steinbrenner (forma de Bowles, eq. 5-16) em camadas, com superposição | numpy | `test_placa_recalque`, `test_adensamento` |
| `correlacoes.py` | 410 | γ, φ, c e E pelo NSPT (Godoy, Cintra, Aoki & Albiero e outros). São correlações **não normativas**, de anteprojeto | — | `test_correlacoes` |
| `combinacoes.py`, `coerencia.py` | 488, 221 | Gera as combinações a partir dos casos do PORLID, com a fórmula escrita em cada uma, e confere a coerência | — | `test_combinacoes`, `test_coerencia` |
| `porlid.py` | 413 | Lê o `PORLID.TXT` do TQS (o mesmo formato do Nokkentved) e converte para o contrato | — | `test_porlid` |
| `alavanca.py`, `desenho_alavanca.py`, `memorial_alavanca.py` | 837, 908, 714 | Sapata de divisa com viga alavanca (Bastos 2019, 1.10; Campos 2015, 8.4) | reportlab | `test_alavanca` e outros |
| `armacao.py`, `detalhamento.py`, `forma.py`, `geometry.py` | 1213, 149, 218, 120 | Armação no padrão das pranchas do escritório (TQS), forma retangular ou trapezoidal e geometria plana | numpy | 7, 1, 2, 1 |
| `cad.py` | 755 | Um modelo de desenho em cm com camadas `SAP-*` e três saídas: SVG, DXF R2010 e PDF | ezdxf, reportlab | 2 |
| `sondagem.py` | 1304 | Lê laudos SPT em PDF com texto (porte do leitor do FundaCalc) | pdfplumber | 1 |
| `lote.py` | 668 | Várias sapatas, cada uma ligada a elementos do PORLID | numpy | 4 |
| `rules.py` | 237 | Coeficientes e tabelas com a fonte de cada um (`FONTES`). Diz quais itens a Emenda 1:2026 não alterou | — | 6 |
| `auditoria.py` | 633 | Conferências independentes do resultado: equilíbrio por integração numérica, Vesic e As da seção retangular | — | `test_auditoria*` (4) |
| `memorial.py`, `presentation.py` | 1976, 323 | Memorial em PDF e textos de apresentação | reportlab | 10, 1 |

Fora do pacote ficam `app.py`, `interface/` (Streamlit, editor de pilares em JS, vista 3D) e `acesso_estructocalc.py`.

## 3. Unidades e sinais

- **Contrato:** kN, m e kPa (`project.py`); os coeficientes vêm em m (`rules.py`). Coincide com o núcleo do Estructo (ADR-0001), **o único da família que já está assim**.
- **Fator tf → kN na leitura do PORLID** (`porlid.py`):
  - 9,80665 é a gravidade padrão (`TF_KN`).
  - 10 é a prática usual de lançar as cargas no TQS em kN/10 (`TF_KN_TQS`, **padrão da tela**).
  - 1 é para arquivo já em kN.
  - O VigaCalc e o CalcPunc usam 10. O Estructo usa 9,80665. Divergência registrada no `DUVIDAS.md` (D-17).
- **Sinais TQS → SapataCalc:** a dedução está no docstring de `porlid.py`, conferida contra a convenção do Nokkentved e a planilha do bloco B21.
  - N = +Fz (compressão positiva).
  - My = +My_TQS (comprime +x) e Mx = +Mx_TQS (comprime −y).
  - Hx = +Fx e Hy = +Fy.
  - Mz = +Mz_TQS (mão direita, z para cima), **sem conferência independente**, porque o Nokkentved descarta o Mz.
  - Os esforços atuam no topo da sapata (z = h).
- **Eixos:** z para cima, M_O = M_P + r×F, ex = My/N e ey = −Mx/N. O teste do GEO5 documenta a troca de sinal de Mx e Hx para o GEO5, que usa z para baixo.
- **Norma:** `rules.py` escreve "NBR 6118:2026 (= NBR 6118:2023 + Emenda 1:2026)" e lista os itens que a emenda não alterou. É a mesma leitura do Estructo. NBR 6122:2022 nos critérios geotécnicos.

## 4. Testes rodados

**Resultado:** 653 testes passaram, em 93 s (as 478 funções têm parâmetros). Nenhum falhou ou foi pulado. Ambiente: Python 3.13.18, Linux. Versões do `requirements.txt`, com duas exceções: ezdxf 1.4.5 no lugar de 1.4.4 e pytest 9.2.0 no lugar do 9.1.1 fixado em `requirements-dev.txt`. Comando: `python -m pytest -q`.

Oráculos independentes que já existem:
- Manuais de engenharia GEO5 n.º 9 e 10 (Fine, 05/2020). É programa externo com EC7/EC2: serve para a capacidade de carga e o equilíbrio, não para os coeficientes da NBR.
- Bastos, "Sapatas de fundação" (2019), refeito à mão na auditoria 0.7.19.
- CEB-70.
- Bowles (1996) e Das (capacidade de carga e recalque).
- Contas à mão nos testes de auditoria.

O `Plano de validação.md` define um formato de benchmark com ID, fonte, edição, página, tolerância e revisor. **Serve de modelo para o manifesto de caso do E.5.**

## 5. Dependências e licenças

| Pacote | Versão | Licença | Uso comercial fechado | Onde |
|---|---|---|---|---|
| streamlit | 1.64.0 | Apache-2.0 | Sim, mas não entra | telas |
| numpy | 2.2.4 | BSD-3 | Sim | cálculo |
| scipy | 1.18.1 | BSD-3 | Sim | placa sobre molas (solver esparso) |
| pandas | 3.0.6 | BSD-3 | Sim | telas, lote |
| reportlab | 5.0.1 | BSD | Sim | memorial, PDF do desenho |
| pdfplumber | 0.11.10 | MIT | Sim | leitura de sondagem |
| ezdxf | 1.4.4 | MIT | Sim | DXF |
| itsdangerous | 2.2.0 | BSD-3 | Sim, mas não entra | conta do site |
| pytest | 9.1.1 | MIT | Sim | testes |

Não há dependência GPL ou AGPL, exceto o PyInstaller (GPL com exceção de bootloader). O PyInstaller, em `executavel/`, permite empacotar aplicação fechada pela exceção do bootloader.

## 6. Cópias divergentes

- `fundacalc/apps/sapcalc/`: comparação no inventário do FundaCalc (E.1e).
- `sondagem.py` é um porte do `sondagem_pdf.py` do FundaCalc: são **dois leitores de laudo SPT**. Unificar antes de trazer.
- `porlid.py` relê o formato do `nokkentved.ler_esforcos_texto`: são **dois leitores do PORLID**. O do SapataCalc é o mais completo (unidade no cabeçalho, separador `;`, Mz). Usar como base do extrator (E.9) e manter os testes dos dois.

## 7. Segredos e o que não entra no Estructo

- `acesso_estructocalc.py` lê as variáveis do site (`SEGREDO_SESSAO`, `SUPABASE_*`, `URL_SITE`) de `st.secrets` ou do ambiente, sem valor gravado. **Não entra.**
- Não há saída do TQS nem laudo de cliente no repositório. Os exemplos (`examples/*.json`) são casos de demonstração.
- O manual em PDF (`docs/manual/`) é material da família e não entra.

## 8. Veredito

| Componente | Veredito | Condição e gate |
|---|---|---|
| `project.py` (`validate`, `migrate`, `fingerprint`) | **Adaptar** para o formato de projeto e as revisões (G01) | O PLANEJAMENTO 9 já aponta: levar o fingerprint e a migração explícita para revisões de edifício |
| `bearing`, `admissivel`, `settlement`, `contact` | **Reaproveitar** nas fundações rasas (G08) | Já estão em kN, m e kPa, com fontes e oráculos. Trazer os testes juntos |
| `plate.py` (placa sobre molas) | **Reaproveitar** (G08) e servir de **referência para o solver** (G04) | Elemento ACM com scipy. Conferir contra o backend do G04 para não ter dois solvers de placa |
| `design.py`, `structure.py`, `alavanca.py` | **Adaptar** (G08) | Grandes e acoplados ao contrato. Separar o dimensionamento da orquestração da tela |
| `combinacoes.py`, `coerencia.py` | **Referência** para as combinações (G05) | O princípio "nunca majorar em silêncio, cada combinação com a fórmula escrita" vale para o Estructo inteiro. O motor de combinações do Estructo é próprio (NBR 8681) |
| `porlid.py` | **Base do extrator do PORLID** (E.9) | Fator tf → kN como parâmetro explícito (D-17) e sinais deduzidos no docstring |
| `correlacoes.py`, `sondagem.py` | **Adaptar** (G08), com a ressalva de que as correlações são de anteprojeto | Unificar com o leitor do FundaCalc. Correlação não normativa precisa de aviso na memória |
| `auditoria.py` | **Referência forte** | O padrão de "conferir por outro caminho" vale para todo motor do Estructo (robustez, PLANEJAMENTO 7) |
| `armacao`, `cad`, `forma`, `detalhamento` | **Referência** para o desenho (G11) | Cena vetorial própria do Estructo. As regras de armação e a ordem dos cortes servem de especificação |
| `memorial*`, `presentation`, `lote` | **Referência** | Conteúdo e formato |
| `app.py`, `interface/`, `executavel/`, `acesso_*` | **Não entra** | Streamlit, empacotamento e site |
