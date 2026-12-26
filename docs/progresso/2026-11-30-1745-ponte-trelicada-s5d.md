## 30/11/2026 — Ponte TQS: laje treliçada pela API e esforços da grelha nas vigas (S.5d, T.12b2)

Item: ponte Estructo → TQS V26 (ramo v26c), achados das rodadas de 30/11/2026 no notebook.

O que mudou:
- `estructo/tqs/ida.py` (`_trelicada`, `_blocos_trelicada`): a laje treliçada vai ao TQS como treliçada (antes: maciça).
  Vigota LNX = intereixo − largura do bloco, DNX = largura, LSX 0, direção Y zerada; enchimento do ENCHTRE.DAT escolhido
  pela altura e pela largura do bloco (`ENCHIMENTOS_TRELICADA_TQS`, só o conferido na rodada: EPS LEV «H12/33/120»);
  um bloco por fôrma, em fileiras com a sobra nas duas bordas, no vão entre as faces das vigas, recortado no pilar.
  Fora do conferido (vigota fora de 0°/90°, contorno não retangular, bloco sem enchimento no catálogo): maciça, com aviso.
- `tools/tqs_ponte/montar_no_tqs.py`: `SLABTYPE_TRELIC` com o enchimento gravado direto (LoadManufacturer só lê o
  FABNER.DAT), campos `lattice*` da treliçada lançada à mão; fôrma a fôrma com `averageSizeX/Y` gravado na própria fôrma
  (CreateSlabMould ignora o tamanho do floorSlabData); nunca DistributeSlabMould (entrou em laço). `vigas_grelha`
  agora também liga `gridBeamsTrnsf=1` (só `frameBeamsTrnsf=0` deixava as vigas sem esforço).
- Mescla da main: D-991 com a nota da ponte; edifício de teste da main (parte 3). `test_tqs_ida`: ações horizontais
  ligadas no padrão, pela decisão D-368 de 29/11/2026.
- Testes: `test_trelicada_vai_ao_tqs_com_enchimento_e_blocos` (oráculo à mão: 11 fileiras, borda 16 cm, 44 blocos, 2
  recortados no P6 com 117,5 cm, como o TQS processou) e `test_trelicada_sem_enchimento_conferido_sai_como_macica`.

Pendências: outros enchimentos do ENCHTRE.DAT conforme as rodadas; a diferença do Estructo na treliçada (PP de maciça na
grelha, I÷200 nas pontas da vigota, alma LNX) fica com a frente de estabilidade (S.5d3).
