## 10/12/2026 — OBRA-3 R02: planta de fôrmas da Cobertura em 1:50 e títulos de lajes fora dos pilares

- Folha 023 (= entrega 021) saía em 1:75. Causa: o rótulo da tabela de consumo, «PAVIMENTO COBERTURA», é escrito na
  altura do cabeçalho (2,8 mm), mas a primeira coluna era medida na altura dos valores (2,5 mm); o texto passava da
  coluna e da tabela para a esquerda, ficava na planta ao separar a tabela e a planta crescia 3,4 m para a direita.
  `quantitativos_planta.tracos_da_tabela` mede o rótulo na altura em que ele é escrito. A folha volta a 1:50.
- L314 (contorno em «U») tinha o centróide fora da laje, junto do P18: `planta.ponto_do_titulo_da_laje` usa o ponto
  mais longe das bordas quando o centróide cai fora ou a menos de 15 cm da borda (só a L314 muda na OBRA-3).
- L306 (faixa de 46 cm) tinha o título sobre o P9: na plotagem `planta.afastar_titulos_de_lajes` escorrega ao longo
  da laje o título que encosta na seção de um pilar até o lugar livre mais perto (sem pilar nem título de pilar).
  Encostar só no título do pilar não move (nas lajes pequenas do Superior o lugar «livre» caía sobre vigas e cotas);
  a folha 014 do Superior, aprovada, sai igual pixel a pixel.
- Testes: `tests/test_quantitativos_planta.py` (rótulo longo), `tests/test_titulos_lajes_10_12.py` (polo de
  inacessibilidade com oráculo à mão; título escorregando na faixa).
- Pendências: colisões de títulos de vigas com pilares e níveis (V320 × P12, V319 × nível da L308, V304 × P101),
  ordem dos típicos (a entrega põe os dois «Corte das lajes» no alto).
