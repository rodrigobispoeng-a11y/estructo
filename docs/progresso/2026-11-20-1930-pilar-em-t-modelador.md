## 20/11/2026 — Pilar «Em T» no modelador e o tirante no lançamento

Pedido do Eng. Rodrigo (20/11/2026, depois de concluir a fatia 7): «incluir no modelador o lançamento de pilar de seção
T e a opção de marcar o pilar como (tirante)». Pilar inclinado fica para depois.

O que mudou:
- `modelo.elementos`: forma «Em T» com duas abas, como o L: aba 1 = mesa (comprimento ao longo do x local, espessura),
  aba 2 = alma (altura total ao longo do y local, espessura). A mesa fica em cima e a alma centrada (mesma convenção do T
  da calculadora, `secao_avulsa.contorno_poligonal`). Padrão ao escolher: mesa b × 20 cm, alma 20 cm (≤ b/3).
  Validação: a mesa mais fina que a altura total e a alma mais fina que a mesa. `definir_forma` monta as abas pela
  caixa b × h de cada lance.
- Contorno (`solidos.poligono_abas`), título na planta (T60/50), pórtico e grelha (seção pelo contorno), lâminas (mesa e
  alma, pilar-parede), dimensionamento (`geometria_do_lance` → T da calculadora, sem giro) e armação do modelo.
- Espelhar: o T espelhado é o mesmo T girado de π (a mesa continua em cima).
- Barra de lançamento do comando Pilar (e a janela de inserção, que usa os mesmos campos): «Forma» (Retangular, Em L,
  Em U, Em T, Circular) e «Trabalha em» (com «Só tração (tirante)»). A prévia na planta e no 3D já mostra a forma.
  O tirante também segue marcável nas Propriedades («Trabalha em»).
- Rótulos das abas nas Propriedades com o T (mesa e alma).

Testes: `tests/test_pilar_em_t.py` (oráculo à mão: A = 0,18 m², centroide, inércias 0,003350 e 0,0038 m⁴, lâminas,
contorno igual ao do T da calculadora, espelhar pela fórmula da reflexão, gravar e abrir, lançar pela barra).

Capturas: `/mnt/project-files/estructo/pilar-em-t/` (lançando, com a prévia em T; e o P13 «T60/50» nas Propriedades).

Pendências: espessuras da mesa e da alma só nas Propriedades (no lançamento entram as padrão de 20 cm).
