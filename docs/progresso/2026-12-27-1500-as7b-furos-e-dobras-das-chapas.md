## 27/12/2026 — AS.7b: furo escareado, furo livre, parafusos em círculo e dobras em mais de uma direção

- «Furar»: um furo redondo sem parafuso no ponto clicado, com as duas medidas na prévia; fecha também os que já foram abertos.
- «Escarear»: a boca em cone, com a medida da cabeça do parafuso (D-3533). O 3D, o peso, a marca, a ficha, a lista de parafusos e o arquivo NC acompanham
  (D-3534). Dividir, juntar, mover, copiar e espelhar levam a boca.
- Parafusos: arranjo circular, com quantidade, diâmetro do círculo e ângulo do primeiro. O programa recusa menos de 2,7 diâmetros entre eles
  (NBR 8800:2024, 6.3.9).
- Chapa com dobras não paralelas: a ficha ganha uma seção em cada direção (A-A, B-B). **Correção:** a bandeja com abas nos quatro lados fazia a ficha e a lista
  falharem; agora saem.
- Ficha da chapa: furos em círculo com o diâmetro e o passo no lugar das coordenadas; disco com o diâmetro no lugar das cotas de cada lado do polígono; nenhuma
  chamada em cima da linha de dobra; o furo fora do quadro de símbolos deixa de ter o diâmetro escrito duas vezes.
- Três ferramentas novas para a IA: `furar_chapa`, `tirar_furos_da_chapa` e `escarear_furos_da_chapa`.

Testes: `tests/test_furos_e_dobras_as7b.py` e `tests/test_furos_na_tela_as7b.py`, com contas à mão. Capturas: `tools/bench/capturar_as7b.py`.

Pendente: ok visual do Eng. Rodrigo; AS.7c (oblongo no perfil e na chapa de ligação).
