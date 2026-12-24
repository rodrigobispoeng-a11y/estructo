## 23/12/2026 — V.6c4b2: furo em viga conferido nas barras reais e costela interrompida no furo

Frente «Detalhamento e pranchas pendentes». As peças do reforço (barras, estribos dos banzos e de suspensão) já existiam desde 18/11
(D-416); faltava conferir o furo contra a armação e tirar a costela de dentro dele.

O que mudou:
- A alínea d) de 13.2.5.1 é medida depois da armação, na barra real mais próxima (`armacao.folgas_dos_furos`, `furos.conferir`): folga ≥ c
  atende; menor que c vai aos dois banzos; negativa é o ERRO VIG-11, furo que corta a armadura longitudinal (D-2700). Vale também para a
  armação editada, a importada do TQS e a passiva da viga protendida.
- A pele que passaria pelo furo para a c das bordas, em posições próprias na tabela, na elevação, no corte e no 3D; as barras acima e abaixo
  do furo repõem a área cortada (D-2701).
- Roadmap: marcados como prontos os itens que já estavam no código (R.4, PS.5, P.4e3d2, P.4e3d2e e P.4e3d2e4). Falta mesmo: R.9, página de
  relatório das piscinas e das escadas.

- Revisão independente reprovou a 1ª versão e foi corrigida: o reforço é refeito depois das edições do editor, a armadura lateral editada
  também é reposta, a altura da pele vale na viga de altura variável, e o corte, a elevação e o 3D usam as mesmas alturas junto do furo.

Testes: `test_vigas_v6c4b2_furo_barras_reais.py` e `test_vigas_v6c4b2_pele_no_furo.py`, com oráculo à mão; 1.439 testes de vigas e relatórios passaram.
Captura: `docs/capturas/V.6c4b2-costela-no-furo.png`.

Limite conhecido: as barras dobradas de suspensão (opção desligada; o padrão são os grampos) não entram na medida da folga.

Pendências: ok visual do Eng. Rodrigo para a costela no furo.
