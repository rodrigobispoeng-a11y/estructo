# Inventário: CalcPunc (PuncaoCalc)

**08/11/2026 • Item E.1b do ROADMAP • leitura do código, sem editar o projeto de origem**

## 1. Origem e versão

| | |
|---|---|
| Repositório | `rodrigobispoeng-a11y/calcpunc` (GitHub), ramo `main` |
| Commit conferido | `e3e22f7` (01/11/2026), 41 commits |
| Pilha | Streamlit 1.64, Python 3.11 ou mais novo (rodado em 3.13) |
| Cópia no PC | `D:\OneDrive\PROJETOS\.PROGRAMAÇÃO\CalcPunc`: **não comparada** (este inventário leu o GitHub; a pasta do PC pode ser lida só para leitura, como no BlocoCalc). Comparar o commit antes de trazer código |
| Cópia dentro do FundaCalc | `fundacalc/apps/calcpunc/` (seção 6) |
| Lado TQS | `MACICOS.PY`, os botões Python do PavPlus no editor de armação do TQS. **Não está neste repositório**: fica na instalação do TQS do escritório. Conferir no PC antes do E.9 |

Tamanho: 70 arquivos `.py` e 494 funções de teste.

## 2. Módulos

| Módulo | Linhas | O que faz | Depende de | Streamlit | Testes |
|---|---|---|---|---|---|
| `calculo.py` | 922 | Punção 19.5 e 20.4: τSd nos contornos C, C′ e C″ e em pilar interno, de borda e de canto, com momentos nas duas direções. Inclui τRd1, τRd2 e τRd3, armadura de punção, colapso progressivo e pilar em L (D29 a D37) | `geometria`, `parametros` | não | `test_calculo`, `test_bibliografia` (Melges 1995), `test_gabarito_memoriais` |
| `geometria.py` | 778 | Contornos críticos exatos (segmentos e arcos): perímetro, centroide e Wp = ∫\|e\| dℓ (19.5.2.2), sem discretizar. Cobre contornos reduzidos e aberturas | `parametros` | não | `test_geometria` |
| `detalhamento.py` | 3701 | Armadura de punção em planta em três estilos (pente, fechado e conector), quantitativo e modelo do desenho (SVG, DXF e memorial) | `calculo`, `geometria` | não | `test_detalhamento`, `test_detalhamento_l` |
| `parametros.py` | 282 | Critérios: `CRITERIOS_NBR` (padrão, D1 a D9) e `CRITERIOS_ALTERNATIVO` (o do programa de referência) | — | não | 27 arquivos o usam |
| `projeto.py` | 582 | Projeto (obra, critérios, pilares) em dicionários nas unidades da tela; `entrada_do_pilar` converte para o cálculo | `calculo`, `geometria` | não | 21 |
| `exportar_dxf.py` | 181 | DXF R2010 por `ezdxf`, com cotas DIMENSION e estilo "PUNC" | `detalhamento` | não | `test_dxf` |
| `exportar_tqs.py` | 79 | `.json` com o detalhamento por pilar, para o botão «Importar punção do CalcPunc» do `MACICOS.PY` | `detalhamento`, `projeto` | não | `test_exportar_tqs` |
| `importacao_tqs/forma.py` | 337 | Lê a planta de formas do TQS em DXF pelas camadas (NOMEPIL, DIMPIL, INSPIL, 237, BURACO, VAZIOS, NOMELAJE, DIMLAJE). A unidade sai dos textos DIMPIL | `ezdxf` | não | `test_importacao_tqs` |
| `importacao_tqs/greana.py` | 148 | Lê o `GREANA01.LST`: só as reações dos pilares no sistema global, por caso. Ignora o cabeçalho do cliente | — | não | 2 |
| `importacao_tqs/reconhecimento.py` | 606 | Reconhece pilares e lajes: rasteriza as linhas numa grade de 2 cm e rotula regiões (numpy, Pillow) | `numpy`, `PIL` | não | 1 |
| `importacao_tqs/montagem.py` | 539 | Monta os pilares do projeto: posição pelas faces livres, borda a menos de 2d, aberturas a menos de 8d, **conversão de sinais do GREANA (D47)** | `projeto` | não | 2 |
| `importacao_tqs/pavplus.py` | 106 | Lê as negativas reais exportadas pelo PavPlus (`.json`) e casa pelo nome do pilar | — | não | `test_pavplus` |
| `importacao_tqs/previa.py` | 152 | Prévia da planta reconhecida (imagem) | `numpy`, `PIL` | não | 1 |
| `memorial.py`, `relatorio_texto.py`, `desenho.py` | 2256, 121, 1469 | Memorial em PDF, relatório em texto no formato dos memoriais de referência e desenhos SVG | `reportlab` | não | 6, 2, 10 |
| `referencia/reproducao/*.py` | ~1,6 mil | Scripts que reproduzem os memoriais de referência (`numpy`), usados na revisão das decisões | `numpy` | não | — |
| `app.py`, `interface/*`, `estilo_*`, `acesso_*` | ~4,8 mil | Telas Streamlit e conta do site | `streamlit`, `pandas` | **sim** | `test_app_*` (AppTest) |

## 3. Unidades e sinais

- **Tela e projeto:** cm, mm (bitolas), tf, tf·m, MPa e %. **Cálculo:** cm, kN, kN·cm e MPa. A conversão é `Criterios.kn_por_tf` = 10, como no VigaCalc. O Estructo usa 9,80665: ver D-17.
- **Eixos do pilar:** origem no centro (no CG para pilar em L); x na direção de b, y na direção de h. My desloca a reação em x e usa C1 = b; Mx desloca a reação em y e usa C1 = h.
- **Sinais do GREANA (D47, aprovada em 18/10/2026):**
  - Mxk = s_y·(−Mx_TQS) e Myk = s_x·My_TQS, com s = −1 quando há borda livre à direita ou em cima.
  - Os valores são característicos, com o γf dos critérios.
  - Fk é o Fz total.
  - O momento é transportado ao CG quando o INSPIL não coincide com ele.
  - ΣFz é conferido com o total.
  - Fz ≤ 0 (tração) fica fora: o app só verifica compressão.
  - **Esta é a convenção que o extrator do E.9 precisa preservar.**
- **Rótulos K1/Wp1 e K2/Wp2** do relatório em texto seguem os memoriais de referência (1 = x, My), não a numeração da NBR para pilar de borda.
- **Norma:** o código cita "NBR 6118:2026" (`PRESET_NBR`). No Estructo vale a 2023 com a Emenda 1 de 2026. Ao trazer o código, trocar o rótulo e conferir os itens de 19.5 e 20.4 no delta E.4.

## 4. Testes rodados

**Resultado:** 1102 testes passaram, em 129 s (as 494 funções têm parâmetros). Nenhum falhou ou foi pulado. Ambiente: Python 3.13.18, Linux, pytest 9.2.0. Versões do `requirements.txt`, exceto o ezdxf: rodou com 1.4.5 no lugar de 1.4.4. Comando: `python -m pytest -q`.

Oráculos independentes que já existem:
- Melges (1995), dissertação EESC-USP, cap. 4. Foi escrita no texto-base da NB-1/94, com u, u*, e*, K, Wp e τRd3 iguais aos de 19.5. As diferenças esperadas estão no próprio teste.
- Quatro memoriais do programa de referência, valor por valor (ver seção 7).
- Contas à mão nos testes de geometria.

## 5. Dependências e licenças

| Pacote | Versão | Licença | Uso comercial fechado | Onde |
|---|---|---|---|---|
| streamlit | 1.64.0 | Apache-2.0 | Sim, mas não entra | telas |
| pandas | 3.0.6 | BSD-3 | Sim | telas |
| altair | 6.3.0 | BSD-3 | Sim | gráficos da tela |
| reportlab | 5.0.1 | BSD | Sim | memorial |
| ezdxf | **1.4.4** (no VigaCalc é 1.4.5) | MIT | Sim | DXF |
| itsdangerous | 2.2.0 | BSD-3 | Sim, mas não entra | conta do site |
| numpy, Pillow | vêm com o Streamlit | BSD-3, MIT-CMU (HPND) | Sim | reconhecimento |

Não há dependência GPL ou AGPL. **Pillow e numpy não estão no `requirements.txt`**: entram pelo Streamlit. Se o reconhecimento vier para o Estructo, as duas precisam entrar explícitas.

## 6. Cópias divergentes

`fundacalc/apps/calcpunc/` é uma cópia embutida no FundaCalc. A comparação está na seção 6 do inventário do FundaCalc (E.1e).

- `estilo_estructocalc.py` é idêntico nas cinco cópias da família.
- `acesso_estructocalc.py` tem uma versão diferente em cada app. É o controle de acesso do site e não entra no Estructo de qualquer forma.

## 7. Segredos, saídas de terceiros e o que não entra no Estructo

- `acesso_estructocalc.py` lê `SEGREDO_SESSAO`, `SUPABASE_URL`, `SUPABASE_CHAVE_SECRETA`, `CARENCIA_DIAS` e `URL_SITE` de `st.secrets` ou do ambiente. Não há valor gravado no código. **Não entra.**
- `tests/dados_tqs/FOR0014-TIPO.DXF` e `GREANA01-sem-cabecalho.LST` são **saídas do TQS** de uma obra, com o cabeçalho do cliente removido da listagem. **Não podem vir** para este repositório. Para os testes do extrator (E.9), usar listagem e DXF sintéticos no mesmo formato, ou o `estructo-baselines`.
- `tests/gabarito/*.txt` são quatro memoriais de um **programa de referência de terceiros** (os testes o chamam assim), usados valor por valor no `CRITERIOS_ALTERNATIVO`. Tratar como saída de terceiro: não copiar sem saber a origem e a licença. **Perguntar ao Eng. Rodrigo** antes de usar como baseline.
- `referencia/revisao_norma_bibliografia.txt` registra as decisões de interpretação de 19.5. Está em inglês, cita itens da NBR, EN 1992-1-1 e o programa de referência, e aponta um caminho de outra sessão (`/tmp/...`) que não existe mais. Serve de fonte para o `DUVIDAS.md` do Estructo quando a punção entrar (G06).
- O manual em PDF (`docs/manual/`) é material da família. Não entra.

## 8. Veredito

| Componente | Veredito | Condição e gate |
|---|---|---|
| `calculo.py`, `geometria.py` | **Reaproveitar** como motor de punção (G06, lajes lisas) | Namespace próprio. Os oráculos do Melges já existem: trazer os testes junto. As decisões de interpretação (u0 em C, momentos em C, eixo de Wp, sinal de MSd) **precisam virar critério do projeto**, com o padrão conservador registrado no `DUVIDAS.md` |
| `detalhamento.py` | **Adaptar** para o editor de armaduras (G11) | 3,7 mil linhas, com o desenho misturado ao cálculo das posições. Separar requisito, solução de barras e representação (PLANEJAMENTO 11.2) |
| `importacao_tqs/forma.py`, `greana.py`, `montagem.py` | **Base do R1 e do extrator do E.9 (G04T)** | Formatos textuais (DXF, `.LST`): leitura permitida. Generalizar para vigas e pilares (PLANEJAMENTO 9). Preservar a convenção de sinais D47 e o descarte do cabeçalho do cliente. Testes com dados sintéticos |
| `importacao_tqs/reconhecimento.py`, `previa.py` | **Referência** | O reconhecimento por raster de 2 cm serve à importação de formas do R1. No Estructo, a geometria vem do kernel do G03; avaliar se o raster continua necessário |
| `importacao_tqs/pavplus.py`, `exportar_tqs.py` | **Adaptar** para a integração com o editor de armação do TQS (R1) | Depende do `MACICOS.PY`, que está fora do repositório. Inventariar o script no PC antes de generalizar |
| `exportar_dxf.py`, `desenho.py`, `memorial.py`, `relatorio_texto.py` | **Referência** | Cena vetorial e memorial do Estructo são próprios. O `relatorio_texto` só existe para a comparação com o programa de referência |
| `projeto.py`, `parametros.py` | **Referência** | A ideia de dois conjuntos prontos de critérios (NBR e alternativo) cabe na Central de critérios |
| `app.py`, `interface/`, `estilo_*`, `acesso_*` | **Não entra** | Streamlit e controle de acesso do site |
