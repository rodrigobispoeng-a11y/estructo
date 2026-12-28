## 26/12/2026 — AS.6d: guarda-corpo por cima do piso metálico

Um clique num piso metálico cerca as bordas livres e as aberturas dele.

- Os montantes nascem nas vigas da borda e no requadro da abertura; a altura e o rodapé contam da face de cima do piso (D-3743 e D-3744).
- A volta fechada sai em esquadria e soldada nos quatro cantos. Fica aberto onde a escada chega e onde há piso, laje ou pilar (D-3745).
- O piso se recorta só em volta dos montantes. Antes o rodapé do guarda-corpo tomava a borda inteira.
- O guarda-corpo e o piso se refazem juntos quando um deles muda, com um só Ctrl+Z.
- «No piso metálico» escolhe só bordas, só aberturas ou as duas.
- Onde falta viga embaixo ele não é criado, e a macro diz quantos metros ficaram.
- Corrigido: piso com a abertura encostada na borda em 1,55, 1,70 ou 1,80 m era recusado pelo arredondamento.

Pendência: abertura poligonal e circular (AS.6e). Roteiro das capturas: `tools/bench/capturar_as6d.py`.
