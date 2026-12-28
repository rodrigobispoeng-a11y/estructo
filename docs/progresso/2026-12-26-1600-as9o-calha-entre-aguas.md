## 26/12/2026 — AS.9o Calha entre duas águas

- A macro das terças põe uma de cada lado do ponto baixo entre duas águas, com uma escora embaixo no lugar da que saiu do eixo dos pilares (D-3902).
- A telha da cobertura ganhou «Calha entre águas»: calha, suportes presos nas duas terças, pingadeiras e condutores no 3D, no IFC, na lista e na folha de telhamento, com dois cortes novos.
- A vazão soma as duas águas. O peso da calha cheia se divide entre as duas terças e chega ao pórtico e à verificação.
- Corrigido: água com só duas terças era tomada por arco, e um arco em outra nave tirava as duas terças da cumeeira das naves retas.
- Testes: `tests/test_calha_entre_aguas_as9o.py`. Capturas e GIF: `tools/bench/capturar_as9o.py`.

Pendências: telha como trava ao giro (AS.9r); aberturas na cobertura (AS.9d); conferir a escora quando a terça subir para cima da tesoura (MET.9m).
