## 09/12/2026 — OBRA-3 R02: pé da folha das vigas protendidas como a entrega 016

- O pé da 016 (atenções, convenção dos cabos, notas de protensão, DET.01/DET.02 e detalhes das ancoragens) virou o
  detalhe típico `VIG-PROT-PE-DA-FOLHA` da biblioteca padrão do escritório (particular, fora do repositório).
- `gerar_folhas._tipicos_das_protendidas`: a folha «Armação de vigas protendidas» recebe os típicos nomeados no critério
  `tipicos_vigas_protendidas` (padrão `["VIG-PROT-PE-DA-FOLHA"]`), no pé da folha; o típico que falta na biblioteca do
  usuário (cópia antiga da padrão) vem da padrão. Teste em `tests/test_vigas_protendidas_tqs_09_12.py`.
- Pendente: coluna de notas da 016 (escoramentos, concreto, protensão); molduras dos quadros saem tracejadas.
