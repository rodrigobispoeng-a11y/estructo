# Mapa dos parâmetros de calibração do TQS

**08/11/2026 • Item E.6 do ROADMAP • PLANEJAMENTO 6.1, 19.2 e 19.4**

O TQS tem parâmetros de modelagem que mudam os esforços sem mudar a estrutura: ligações
flexibilizadas, rigidez axial majorada, torção reduzida, malha da grelha e outros. Se o Estructo não
usar o mesmo valor que o TQS, a diferença parece erro de solver, mas vem da idealização. Este mapa
lista cada parâmetro com o que é preciso saber para compará-lo:

- a chave e o grupo dele no gerenciador de critérios do TQS (`NGERCRIT.DAT`);
- o arquivo de critério onde o TQS o guarda;
- o valor padrão da instalação V22 (a referência de paridade passou à V26.8.42 em 13/11/2026; conferir o padrão nela);
- o efeito que ele tem;
- o equivalente no Estructo;
- o caso calibrador (CT-C) que o isola.

Os casos CT-C estão na seção 19.4 do PLANEJAMENTO, e os roteiros deles saem no E.8.

## Fontes e limites

- **Onde os valores foram lidos (somente leitura, em 08/11/2026):**
  - `C:\TQSW\SUPORTE\FORMAS\CRITPOR.DAT` (pórtico), `CRITGRE.DAT` (grelha) e `LAJEPLAN.DAT` (lajes na grelha);
  - o perfil `SUPORTE\NORMAS\NBR-6118-2014.DAT`, que sobrescreve alguns desses valores ao salvar o edifício;
  - `SUPORTE\FORMAS\CASSIM.DAT` e `COMBPOR.DAT`, para casos e combinações;
  - `SUPORTE\FORMAS\PARFOR.DAT` (trechos rígidos);
  - as páginas de ajuda de cada critério em `SUPORTE\NGE\HTMLS`, de onde vêm as descrições de efeito
    (por exemplo, a mola de 4EI/L de P1 e G7), resumidas com palavras próprias.
- **Fora do repositório:** os arquivos do TQS não entram aqui. Cópias de consulta ficam na pasta
  privada do projeto (`docs/inventario/TQSW.md`). Este mapa traz só a chave, o valor e uma descrição
  própria.
- **Padrão da instalação não é o valor do caso.** O valor registrado aqui é o padrão de fábrica. O
  edifício pode ter outro, se o escritório mudou os critérios, se o perfil do edifício sobrescreveu
  o valor ou se ele foi editado elemento a elemento. Cada caso confirma o valor efetivo no TQS e, se
  ele não for o padrão do perfil, grava-o no campo `criterios` do manifesto (PROTOCOLO-TQS, seção 3,
  item 4).
- **Valores marcados "a conferir no CT-C"** vêm de arquivos de posição fixa, sem nome de chave por linha,
  em que a linha que vale não é certa. Ficam em aberto até o caso calibrador mostrar o valor efetivo (DUVIDAS D-18).
- **Estado do Estructo:** ainda não há solver; ele depende dos ADRs do G01 e do G02. A coluna
  "Equivalente no Estructo" diz onde o parâmetro já existe no modelo ou nos critérios (C.7) e onde
  ele terá de existir. Nada aqui afirma paridade (CLAUDE.md).

## 1. Pórtico espacial (`CRITPOR.DAT`)

| # | Parâmetro | Chave TQS (grupo) | Padrão V22 | Efeito | Equivalente no Estructo | CT-C |
|---|---|---|---|---|---|---|
| P1 | Flexibilização das ligações viga–pilar | `POR_IFLXPIL` (PORLIG) | 1, sim | Põe mola de rotação na ponta da viga que chega ao pilar, com rigidez aproximada de 4EI/L de um pilar equivalente (ajuda do V22; a confirmar no CT-C1). Muda momentos de viga e pilar, γz e deslocamentos | A criar: critério de edifício "flexibilizar ligação viga–pilar" e mola no gerador do pórtico (G02) | CT-C1 |
| P2 | Multiplicador da largura de apoio da mola (LEPMOL) | `POR_ALEPMO` (PORLIG) | 1,5 | Define a largura da seção equivalente do pilar usada na mola de P1 | A criar, junto com P1 | CT-C1 |
| P3 | Divisor da mola (REDMOL) | `POR_REDMOL` (PORLIG) | 1,0 | Divide a rigidez final da mola de P1 | A criar, junto com P1 | CT-C1 |
| P4 | Offset rígido nas ligações viga–pilar | `POR_IOFFRIG` (PORLIG) | 1, sim | Trecho rígido na barra entre o nó e a face do apoio, sem nó a mais | A criar no gerador do pórtico. O modelo já guarda se a viga apoia pelas faces do pilar (`Viga.apoia_pilar_pelas_faces`) | CT-C5 |
| P5 | Rigidez axial dos pilares majorada (MULAXI) | `POR_IRGAXI` e `POR_VALAXI` (PORPIL) | Liga = 1; multiplicador = 3,0 | Multiplica a área dos pilares nos casos verticais, para simular a construção por etapas. Vale nos casos marcados "afetado por MULAXI" em `CASSIM.DAT` (TODAS, peso próprio, permanentes, acidentais, forças de alívio de protensão e enchente), não no vento | A criar: critério de edifício e marca por caso de carga (G02, casos e combinações) | CT-C2 |
| P6 | Divisor da inércia à torção de vigas sem predomínio de torção | `POR_REDTORSEM` (PORVIG) | 100, ou seja, 1 % da rigidez | Torção de compatibilidade quase desprezada. A viga marcada com torção usa o divisor dela. O perfil 2014 do TQS traz o valor 6,67 comentado, sem efeito | Já existe por viga: `Viga.divisor_torcao` (vazio usa o dos critérios). Falta o critério de edifício | CT-C3 |
| P7 | Divisor da inércia à torção de pilares-parede | linha 106 do `CRITPOR.DAT` | 2,0 | Torção de lâminas de pilar-parede | A criar com o pilar-parede discretizado (G02) | CT-C3 |
| P8 | Não linearidade física, ELU | `POR_COENLFVIG`, `POR_COENLFPIL`, `POR_COENLFLAJ` (PORELU); paredes em `CRITPOR_COENLFPARNF` e `CRITPOR_COENLFPARCF` (chaves do perfil 2014) | 0,4 nas vigas, 0,8 nos pilares, 0,3 nas lajes e 0,8 nas paredes (perfil 2014) | Redutores de rigidez do pórtico ELU, usado nos esforços de dimensionamento e no γz | Já existem nos critérios: `inercia_vigas` 0,4, `inercia_pilares` 0,8 e `inercia_lajes` 0,3. Pilar-parede fissurado ou não está em `Pilar.nao_linearidade` | CT-C4 |
| P9 | Não linearidade física, ELS | `POR_COENLFLAJELS` (PORELS); vigas e pilares em `CRITPOR_COENLFVIGELS` e `CRITPOR_COENLFPILELS` (chaves do perfil 2014) | 1,0 em todos | Rigidez integral no pórtico ELS, usado em deslocamentos e conforto | A criar: redutores do ELS, separados dos do ELU | CT-C4 |
| P10 | Pórticos ELU e ELS separados | `POR_ISEPARARELUELS` | 1, sim | Gera dois pórticos, um com P8 e outro com P9 | A criar no gerador (G02) | CT-C4 |
| P11 | Inércia da seção T nas vigas | `POR_INERVG` (PORVIG) | 0, considera | A mesa colaborante entra na inércia da viga | Já existe por viga: `Viga.mesa` e `mesa_largura`. Falta a regra do pórtico | CT-C5 |
| P12 | Engastamento parcial das vigas | `POR_ENGVIG` (PORVIG) | 1,0, engaste pleno | Reduz a ligação viga–pilar no pórtico | Por viga: `Viga.engaste_inicio` e `engaste_fim`. Falta o fator | CT-C1 |
| P13 | Transferência de força normal para as vigas | `POR_ITRNAXIVIG` (PORTRN) | 1, sim | Leva o axial do pórtico ao dimensionamento das vigas | A criar no transporte de esforços (G02) | - |
| P14 | Transferência dos esforços de 2ª ordem por γz | `POR_IFGAMZ` (PORTRN) e multiplicador `CRITPOR_TRANSFGAMZ` (chave do perfil 2014; linha 49 do `CRITPOR.DAT`) | Aplica; 0,95 γz, com γz entre 1,1 e 1,3 | Majora os esforços horizontais por 0,95 γz na transferência | A criar (G03, estabilidade). O critério `gama_z_nos_fixos` = 1,1 já existe | - |
| P15 | P-Δ em dois passos | `POR_IPDELTAINC` (PDELTA) | 1, sim | Separa a resposta vertical, com MULAXI, da horizontal, sem MULAXI, no P-Δ | A criar (G03) | CT-C2 |
| P16 | Diafragma rígido | linhas 70 a 72 do `CRITPOR.DAT` | Inércia lateral fixa (opção 1) = 10 | Simula a laje como diafragma pelas vigas | A criar no gerador (G02) | - |
| P17 | Deformação por cortante | linha 66 do `CRITPOR.DAT` | 0, não considera | Barra de Euler–Bernoulli, não de Timoshenko (PLANEJAMENTO 6.2) | Catálogo de elementos (G01) | - |
| P18 | Molas padrão de apoio | linhas 41 a 46 do `CRITPOR.DAT` | RZ, TX e TY = 50 000, nas unidades internas do TQS; RX, RY e TZ = 0 | Vinculação elástica padrão na base | Por pilar: `Pilar.vinculo`, `mola_rotacao` e `mola_translacao`, em kN·m/rad e kN/m. A unidade do TQS fica a conferir no caso | CT-C5 |
| P19 | Excentricidade do vento | linha 131 do `CRITPOR.DAT` | 15 % | Torção acidental do vento | Aba Vento (D.2Q). O efeito no pórtico vem no G02 | - |
| P20 | Desaprumo | `CRITPOR_INORMADESAPRU` (chave do perfil 2014; linha 114) e linha 52 do `CRITPOR.DAT` | Regra da 6118:2014; θ = 1/300 | Imperfeição global | A criar (G03). No perfil 2014, segue a regra da 6118:2014, como o TQS | - |

## 2. Grelha (`CRITGRE.DAT` e `LAJEPLAN.DAT`)

| # | Parâmetro | Chave TQS (grupo) | Padrão V22 | Efeito | Equivalente no Estructo | CT-C |
|---|---|---|---|---|---|---|
| G1 | Divisor da inércia à torção das barras de laje | `GRE_DTRLJP` (GREPLA) | 6,0 | Torção das barras de laje plana. Sem redução aparecem torsores que exigem Wood–Armer | A criar: critério de laje na grelha (G02). Com cascas (Modelo VI), o equivalente é declarado no gerador (PLANEJAMENTO 6.1) | CT-C3 |
| G2 | Divisor da inércia à torção de vigas sem torção, na grelha | `GRE_REDTORSEM` (GREVIG) | 100 | Igual a P6, na grelha | `Viga.divisor_torcao`. Falta o critério de edifício | CT-C3 |
| G3 | Divisor da inércia à torção de vigas com torção | `GRE_redtor` | Fator global = 1,0 (linha 3 do `CRITGRE.DAT`; a ligação com a chave fica a conferir no CT-C) | Usado quando a viga é marcada com torção e não tem divisor próprio | `Viga.divisor_torcao`. Falta a marca de viga com torção e o fator global (G02) | CT-C3 |
| G4 | Espaçamento das barras de laje em X e em Y | `GRE_ESPACHORJP` e `GRE_ESPACVERJP` (GREPLA) | O arquivo tem dois pares: 0 e 35 cm. A conferir no CT-C | Malha da grelha das lajes planas. Muda momentos e flechas | A criar: malha da laje (G02) | CT-C3 |
| G5 | Origem e direção da malha | `LAJEPLAN.DAT` | Origem (0, 0), ângulo 0 | Põe as barras sobre alinhamentos de apoio | A criar, com G4 | - |
| G6 | Wood–Armer | `GRE_IWOOD` (GREPLA) | 1, sim | Converte flexão e torção em envoltórias para armar | Dimensionamento de lajes (G05) | - |
| G7 | Modelo do apoio das vigas nos pilares | `GRE_ITPAPO` (GREAPOVG) | 4, elástico independente | Cada viga apoia numa mola própria, com rigidez de um pilar fictício da largura da viga | A criar (G02) | CT-C1 |
| G8 | Divisor da mola das vigas na grelha (REDMOL) | `GRE_REDMOL` (GREAPOVG) | 4,0 | Divide a mola de G7 | A criar, com G7 | CT-C1 |
| G9 | Multiplicador da largura de apoio na grelha (LEPMOL) | `GRE_ALEPMO` (GREAPOVG) | 1,0 | Largura do pilar fictício de G7 | A criar, com G7 | CT-C1 |
| G10 | Engastamento parcial de vigas na grelha | `GRE_ENGVIG` (GREVIG) | 0,9 | Reduz o engaste das vigas na grelha | A criar | CT-C1 |
| G11 | Apoio da laje maciça no pilar | `GRE_IEILJP` (GREAPO) | 1, apoio elástico independente por barra; divisores de mola 4,0 na rotação e 4,0 em Z | A barra da laje que termina no pilar ganha mola própria, o que limita o negativo absorvido pela laje | A criar (G02) | CT-C4 |
| G12 | Plastificação das barras de laje sobre vigas | `GRE_IPSLJP` (GREPLA) | 1, plastifica; divisor 40 no trecho de ponta | Reduz o negativo das lajes nas vigas | A criar (G02) | CT-C4 |
| G13 | Pilar no meio da laje | `LAJEPLAN.DAT` | Plastifica; divisor 40 | Igual a G12, em pilar dentro da laje | A criar (G02) | CT-C4 |
| G14 | Barras rígidas dentro do pilar | `LAJEPLAN.DAT` | 1, cria | Trecho rígido da laje dentro do pilar | A criar (G02) | CT-C5 |
| G15 | Multiplicador de deformação lenta | `GRE_AMULDESLVDL` | 2,5 | Flecha diferida aproximada na grelha | Verificação de flechas (G05). O critério `flecha_denominador` já existe | - |

## 3. Trechos rígidos e extensão de apoio (`PARFOR.DAT`)

| # | Parâmetro | Chave TQS | Padrão V22 | Efeito | Equivalente no Estructo | CT-C |
|---|---|---|---|---|---|---|
| T1 | Método da extensão de apoio | `FOR_IEXTAP` | 2, pela altura da viga (perfil 2014) | Define até onde vai o trecho rígido na ligação viga–pilar | A criar, com P4 | CT-C5 |
| T2 | Fração da altura da viga como extensão | `FOR_EXTHVG` | 0,3 | Comprimento do trecho rígido no método 2 | A criar, com P4 | CT-C5 |

## 4. Casos e combinações (`CASSIM.DAT` e `COMBPOR.DAT`)

Não são parâmetros de rigidez, mas mudam todos os esforços combinados. Por isso entram na
configuração equivalente do caso:

- **Casos (`CASSIM.DAT`):** 19 casos padrão. Para cada um, o arquivo guarda:
  - a natureza;
  - γf desfavorável e favorável;
  - ψ0, ψ1 e ψ2;
  - se o caso é afetado por MULAXI (P5);
  - se ele vai para o pórtico, a grelha ou os dois.

  No padrão, o peso próprio e as permanentes usam γf = 1,4 sem γf favorável. O Estructo terá de
  gerar a mesma lista no perfil 2014. A paridade de combinações é um teste do G02, com oráculo nos
  próprios arquivos de regra lidos de forma documentada.
- **Combinações (`COMBPOR.DAT`):** 10 grupos (ELU1, ELU2, ELS, quase permanente, frequente e outros)
  e as combinações de cada grupo, com o multiplicador ψ de cada caso. O modelo de casos e
  combinações do Estructo (PLANEJAMENTO 6.4) segue esses grupos.

## 5. Casos calibradores propostos (para o E.8)

| Caso | Isola | Variação no TQS |
|---|---|---|
| CT-C1 | Ligação viga–pilar: P1 a P3, P12 e G7 a G10 | Flexibilização ligada e desligada; REDMOL 1 e 4; viga apoiada em pilar alongado |
| CT-C2 | MULAXI e P-Δ em dois passos: P5 e P15 | MULAXI 3 e 1,0, com e sem P-Δ |
| CT-C3 | Torção e malha: P6, P7, G1 a G4 | Divisor de torção 1, 6,67 e 100; malha de 25, 35 e 50 cm |
| CT-C4 | Redutores e apoio da laje: P8 a P10, G11 a G13 | ELU e ELS separados ou não; laje sobre pilar com e sem apoio elástico independente |
| CT-C5 | Trechos rígidos e vinculação: P4, P11, P18, T1, T2, G14 | Offset rígido ligado e desligado; extensão pelo eixo, pela face e pela altura |

A ordem e o conteúdo final dos roteiros são do E.8, que pede a validação do Eng. Rodrigo.
