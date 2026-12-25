## 25/12/2026 — SE.4e: textos afastados na planta do radier com furos

- `radier_desenho._textos_livres`: na planta 1:50 com furos, a barra anda na faixa dela e a chamada, o comprimento, o texto das dobras e a largura da
  faixa procuram a posição que menos encosta nas linhas e nos outros textos, com 0,8 mm de folga. Texto cortado por linha pesa mais que texto perto dela.
  A busca roda em três ordens das barras e fica a que deixa menos encontros.
- Entre furo e borda, e no toco da borda, a chamada sai para fora do radier.
- `Ferro.textos_das_dobras`: posição do comprimento da dobra, quando a de sempre está ocupada.
- No exemplo de três furos: encontros entre textos (0,4 mm em volta de cada um) 9 → 0 na inferior e 7 → 0 na superior; textos cortados por linha 20 → 3
  e 14 → 3. Os três que sobram são pequenos, no vão de 24 cm entre F3 e a borda.
- Radier sem furos: nada muda. Cálculo, posições e quantidades não mudam.
- Teste: `test_planta_com_furos_sem_textos_encostados`. Captura `docs/capturas/SE.4d-radier-furos.png` refeita.

Pendências: nenhuma.
