# TQS — catálogos da instalação usados pelo Estructo (CT.1, 22/12/2026)

Estudados na V25 (`…\TQSW\SUPORTE`). Os arquivos ficam fora do repositório; só leitura. Leitores em
`estructo/tqs/catalogos.py` e `estructo/tqs/catalogo_lajes.py`; testes com arquivos sintéticos em
`tests/test_catalogos_tqs_ct1.py`, que também confere os arquivos reais item a item quando a variável
`ESTRUCTO_CATALOGOS_TQS_TESTE` aponta a pasta `FORMAS`.

| Catálogo | Arquivo | Na V25 |
|---|---|---|
| Fôrmas de nervurada | `FORMAS\FABNER.DAT` (texto) | 391 |
| Enchimentos de treliçada e mista | `FORMAS\ENCHTRE.DAT` (texto) | 197 |
| Treliças | `FORMAS\ARMTRE.DAT` (texto) | 20 |
| Vigotas metálicas de laje mista | `FORMAS\SECOES\PERFIS_LAJES\TUPER\Vigota_*.DWG` | 5 |
| Seções de laje alveolar (PRE.8a) | `FORMAS\SECOES\LAJES\<fabricante>\*.DWG` | uma por arquivo |
| Cargas por código | `FORMAS\TABCAR.DAT` (binário, ver TQS-TABCAR.md) | 21 |
| Tabelas de cargas de norma | `NORMAS\CARGAS\NBR-6120-2018.DAT` e `ASCE-07-2016.DAT` (texto) | 534 e 443 |

- **ARMTRE.DAT**: `[Fabricante]aço` e linhas com nome, altura, base (cm), ø superior, ø diagonal, ø inferior (mm), kg/m e
  passo (cm).
- **TABCAR.DAT da instalação**: o primeiro registro traz quantas cargas há de cada tipo e o segundo, o registro onde cada
  tipo começa (contado de 1). Os registros fora desses trechos são cargas apagadas.
- **DWG das vigotas metálicas**: DWG R10; as propriedades estão em textos `CHAVE= valor` (HP altura, BNER largura, BFOL
  bw, ESPN e ESPC espessuras, em cm; AX em cm²; IX e IY em cm⁴; PPM em kg/m; VPRD sem unidade declarada).
- **FABNER.DAT**: uma fôrma (Atex 875, capa 5, H 20) tem uma coluna a mais no arquivo e as medidas em y saem trocadas; o
  Estructo a mostra e não deixa distribuir.
- **ENCHTRE.DAT, coluna 5**: «Calha transversal (cm)» em cada ponta do bloco, 4,5 nos bidirecionais (D-2541).
- **DWG das seções alveolares**: DWG R10; a seção é uma poligonal só, em cm, no nível 0 (vértices, entidade tipo 20). O alvéolo é
  ligado à borda por uma fresta de 1 mm, que `estructo/tqs/secoes_lajes.py` fecha. Seção sem alvéolo não é alveolar e fica de fora.
