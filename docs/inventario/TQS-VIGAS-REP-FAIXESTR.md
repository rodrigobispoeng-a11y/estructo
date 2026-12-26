# TQS: VIGAS.REP e FAIXESTR.DAT da pasta VIGAS (formato estudado em 22/12/2026, D-2454)

Lidos só para leitura no TQS V25 (EST-OP-CARGAS-16B, Tipo 1 e Tipo 3). Nada é gravado na pasta do TQS.

## VIGAS.REP

gzip de um XML «DynamicTreeDataRepository» (DataContract .NET, namespace `TQS.Data`). Cada nó `<data>` tem pares
`KeyValueOfstringanyType`; o valor é escalar (`b:double`, `b:int`, `b:string`) ou `TreeNode` com outro `<data>`.
Listas viram chaves `NOME[i]` (a partir de 1). Caminhos úteis:

- `BEAM[i]`: NAME, COBRIMENTO.
- `BEAM[i]/SPAN[j]`: D e VC (só os da ÚLTIMA faixa de cortante do vão), LENGTH, THICKNESS, HEIGHT,
  AS_LEFT/MIDDLE/RIGHT, N_ e FI_ de cada um, ASL_*, LN_*, YGVAOEST, YGVAOESTESQ, YGVAOESTDIR (CG à flexão), FIESTMXVAO.
- `SECTION[1..13]`: X, MOMENT_MIN/MAX, SHEAR_MIN/MAX, AXIAL_MIN/MAX, BEND_AREA, AXIAL_ASSUP e AXIAL_ASINF (As existente
  em cima e embaixo, m²). Só envoltórias, sem concomitância.
- `SHEAR_ZONE[k]`: XI, XF (m, da face), VSD, VSDREDUC, VRD2, VRD3, VSW, ASWC, ASWMIN, EXTERNAL_DIAMETER, ESP, NR, TSD,
  TRD2.
- `DIAG_ARM`, `DIAG_ANCPOS`, `DIAG_ANCNEG` (cm): X, Y = As existente, YAS = As necessário (e YAS_SMIN, YAS_COMP).
  Em `DIAG_ANCPOS` X está em m e Y e YAS em cm², com a ancoragem já descontada; o primeiro e o último ponto são as faces do vão (D-2704).

## FAIXESTR.DAT

Little-endian; um bloco de 14 868 bytes por viga (ordem do RELDTVeT), com 21 registros de 708 bytes, um por vão do TQS
(0 = balanço fictício). Registro: `+0 int32` nº de faixas; depois faixas de 44 bytes: `+0 f64` xi (cm, da face),
`+8 f64` xf, `+16 f64` bitola do estribo (mm), `+24 int32` 1 ou 2 (não é o nº de ramos), `+28 int32` 6/9/10/11
(constante por viga, não identificado), `+32 int32` 0, `+36 f64` espaçamento (cm). São as faixas finais de estribo
(as do desenho); não há yg, d, Vc nem armadura longitudinal. Registros em vãos que a viga não tem: sobra de rodada
anterior. FAIXESTR2.DAT (21 504 bytes) não decodificado.

## O yg do cortante (D-2454)

Não está gravado por faixa em nenhum arquivo da pasta VIGAS (procurados 4,88/4,58/5,93 e d = 45,12/45,42/44,07 como
float32, float64 e texto). Já entra no ESTRIB.LST, antes do detalhamento à flexão da rodada.
