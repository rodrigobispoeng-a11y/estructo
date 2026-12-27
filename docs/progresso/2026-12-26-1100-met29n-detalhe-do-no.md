## 26/12/2026 — MET.29n: o detalhe do nó de treliça pelas convenções do manual do SENAI

- O Eng. Rodrigo indicou o manual «Desenho de Estruturas Metálicas» (SENAI, 1979) como guia dos detalhamentos, junto com o projeto de exemplo. Ele serve só para a forma do desenho: dimensões e cálculo não mudaram.
- O manual não traz tubo rasgado na chapa nem viga U com chapa simples. O nó mais parecido é o de cantoneiras (parte 1, p. 105, 175 a 180 e 298 a 301), e dele vieram as convenções.
- Em todo nó de treliça, a inclinação da barra sai pelo triângulo de catetos, com 1000 no maior, no lugar do ângulo.
- No nó com tubos, a chapa solta mostra o ponto de trabalho (PT), os eixos e o contorno tracejado de cada tubo, com a distância do PT ao começo do tubo e o comprimento soldado.
- Detalhe novo «PONTA», com o rasgo do tubo cotado. No corte, o tubo sai com a seção real, o rasgo com a folga de 3 mm e as cotas do tubo e da chapa.
- Testes em `test_detalhe_do_no_met29n.py`. Capturas: `docs/capturas/met29n-*.png`.
- Revisão independente: medidas certas e cálculo sem mudança. Números encostados no apoio pela alma e em barras íngremes foram corrigidos, com testes.
- Pendências: na elevação, com a chapa na alma e uma barra só a −15°, um número ainda encosta em outro (já era assim); PT e eixos também na chapa parafusada; medidas da chapa arredondadas a 5 mm, que mudam a conta e esperam o ok do Eng. Rodrigo; a viga U com chapa simples segue como estava.
