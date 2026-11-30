## 30/11/2026 — T.4h encontros de vigas como o TQS (edifícios EST-ENC)

**O que mudou**

- `estructo/planta.py`:
  - `_alcance_faces`: no canto em L e no T, o alcance passa a ser medido pelas faces longas paralelas ao outro trecho, e não pelos quatro cantos da faixa (estes passavam da face quando a viga fica fora de esquadro).
  - `_sem_fendas`: a fenda que o Clipper deixa quando o pilar fica dentro da viga vira anel e furo, sem o traço atravessado.
  - `_sem_lascas`: depois do recorte, uma abertura de 1 mm some as lascas da face fora de esquadro.
  - `TOL_COLINEAR`: 0,5 mm em `arestas_visiveis`.
- `estructo/tqs/formas_dxf.py`:
  - `_trechos_descobertos`: a linha cobre quando o desvio é de até 1 mm nas duas pontas do trecho comum, até seno 0,02.
- Os oráculos vêm das medidas da camada VIGAS do FOR0003.DWG de cada edifício (TQS V26.8.42, sem edição à mão), escritas à mão nos testes.

**Diferenças na conferência da fôrma (antes → depois)**

| Edifício | Antes | Depois | Com o #840 (mais alta inteira) |
|---|---|---|---|
| EST-ENC-CIRCULAR | 16 | 0 | 0 |
| EST-ENC-CANTOS | 18 | 10 | 6 |
| EST-ENC-T | 15 | 15 | 0 |
| Guilherme-Anna FOR0004 | 62 | 32 | 7 |

**Pendências**

- CANTOS célula C: o TQS não estica o canto em L da V8 quando a V9 (12/80) chega no mesmo nó (as pernas param no nó e fica um vazio de 9 × 15 cm). DECIDIDO pelo Eng. Rodrigo (30/11 00h24 UTC): não copiar; o Estructo mantém o canto cheio e as 6 diferenças da célula C ficam aceitas.
- FOR0004:
  - V209: desnível, no #826.
  - V904: fictícia, espera o EST-ENC-FICTICIA-MAO.
  - V208, PAR3 e V212: 3 trechos de 2 a 19 cm.
