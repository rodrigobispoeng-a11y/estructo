## 02/01/2027 — V.8g: As mínima de cima no apoio com o negativo escalonado

- Erro corrigido, contra a segurança: a troca da barra de cima por outra mais fina podia deixar uma face de apoio com menos que a mínima (2,01 contra 3,60 cm² no
  pior caso). Agora a troca só vale se todos os apoios e negativos do vão mantiverem a As deles (D-4555).
- Medida em 1718 vigas sorteadas: 4 com falta antes, nenhuma depois; só as 4 mudam; +18 kg em 273 t.
- Capa de pré-moldado de vãos de 3, 3 e 6 m (D-3708): o P2 passa de 4 ø10 para 4 ø12,5. Dois testes da D-3708 fixavam o detalhe com menos que a mínima e foram refeitos:
  o P2 confere agora a mínima à mão, e a regra das finas sozinhas passou a um caso em que elas bastam.
- Prancha da capa: a seta do corte desce 3,5 mm no papel, para o valor da cota da ponta solta não encostar nela.
- `sortear_vigas_conferencia.py` conta também os lados de apoio sem a As de cima.

Pendências (V.8h): degrau do topo que corta a barra depois da conferência (com aviso), lados de apoio da viga protendida sem conferência, pico do positivo no eixo do apoio, furo perto do apoio e apoio extremo com armadura dupla. As obras reais não foram medidas de novo.

Detalhe de viga já gravado só muda ao ser refeito. Capturas: `docs/capturas/V.8g-viga.png` e `docs/capturas/V.8g-capa.png`.
