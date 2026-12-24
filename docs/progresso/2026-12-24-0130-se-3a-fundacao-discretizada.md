## 24/12/2026 — SE.3a: fundação discretizada de um bloco rígido

- `estructo/fundacoes/interacao/discretizada.py`: fustes com um nó por metro e as molas do solo, bloco rígido, condensação 6 × 6 no nó
  da base e volta dos deslocamentos em esforços por estaca; modelos de molas mínimas e máximas e envoltória. ADR-0021 (proposto).
- Testes: Hetényi (cabeça livre e engastada), solução fechada axial, equilíbrio com seis ações e a barra inteira no mesmo sistema.
- Pendência: SE.3b, a ligação com o pórtico. Nada do edifício usa este módulo ainda.
- Revisão independente: a detecção de fundação hipostática aceitava alinhamento a menos do arredondamento; corrigida e testada.
